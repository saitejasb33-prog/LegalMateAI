"""Unified chat pipeline shared by Gemini and Ollama providers."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable, Dict, Iterator, List, Optional, Tuple

from backend.conversation_memory import ConversationMemoryManager
from backend.gemini_client import GeminiClient, GeminiClientError
from backend.grok_client import GrokClient, GrokClientError
from backend.intent_classifier import IntentClassifier, IntentResult
from backend.ollama_client import OllamaClient, OllamaClientError
from backend.provider_base import BaseLLMClient, ChatMessage, ProviderHealth
from backend.query_router import QueryRouter, RoutingPlan
from backend.response_formatter import ResponseFormatter
from config.settings import LEGAL_CATEGORIES, SettingsManager
from legal.authority_router import route_authorities
from legal.disclaimer import LEGAL_DISCLAIMER_TEXT, get_disclaimer_markdown
from legal.legal_guardrails import assess_case_specific_request, wrap_untrusted_source_context
from legal.procedure_engine import extract_procedural_guidance
from rag.citation_engine import CitationEngine, VerifiedCitation
from rag.document_loader import DocumentManager
from rag.embeddings import EmbeddingService
from rag.retriever import LegalRetriever


class ProviderUnavailableError(RuntimeError):
    """Raised when no configured AI provider can serve the request."""


@dataclass
class ChatTurnResult:
    """Complete result of running a single user prompt through LegalMateAI."""

    answer: str
    provider: str
    model: str
    intent: str
    routing_path: str
    category: Optional[str]
    language_hint: str
    citations: List[VerifiedCitation] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    latency_ms: float = 0.0
    fallback_used: bool = False
    is_ongoing_dispute_refusal: bool = False
    corpus_verified: bool = False


class ChatEngine:
    """Orchestrates provider resolution, intent routing, RAG, guardrails, citations, and memory."""

    def __init__(
        self,
        settings_manager: Optional[SettingsManager] = None,
        memory_manager: Optional[ConversationMemoryManager] = None,
        document_manager: Optional[DocumentManager] = None,
        embedding_service: Optional[EmbeddingService] = None,
    ) -> None:
        self.settings_manager = settings_manager or SettingsManager()
        self.memory_manager = memory_manager or ConversationMemoryManager()
        self.embedding_service = embedding_service or EmbeddingService(
            model_name=self.settings_manager.load_settings().embedding_model,
            ollama_base_url=self.settings_manager.load_settings().ollama_base_url,
        )
        self.document_manager = document_manager or DocumentManager(
            embedding_service=self.embedding_service
        )
        self.intent_classifier = IntentClassifier(embedding_service=self.embedding_service)
        self.query_router = QueryRouter()
        self.citation_engine = CitationEngine()

    def build_gemini_client(self) -> GeminiClient:
        settings = self.settings_manager.load_settings()
        api_key = self.settings_manager.get_gemini_api_key()
        return GeminiClient(api_key=api_key, default_model=settings.gemini_model)

    def build_ollama_client(self) -> OllamaClient:
        settings = self.settings_manager.load_settings()
        return OllamaClient(
            base_url=settings.ollama_base_url,
            default_model=settings.ollama_model,
        )

    def build_grok_client(self) -> Optional[GrokClient]:
        cfg = self.settings_manager.get_default_grok_config()
        if not cfg["api_key"]:
            return None
        return GrokClient(
            api_key=cfg["api_key"],
            base_url=cfg["base_url"],
            default_model=cfg["model"],
        )

    def get_provider_statuses(self) -> Dict[str, ProviderHealth]:
        """Inspect live health of Gemini (without mutating settings) and Ollama."""
        gemini_key = self.settings_manager.get_gemini_api_key()
        if gemini_key:
            gemini_health = self.build_gemini_client().health_check()
        else:
            gemini_health = ProviderHealth(
                provider="gemini",
                available=False,
                message="Gemini API key not configured.",
                error_code="MISSING_KEY",
            )
        ollama_health = self.build_ollama_client().health_check()
        return {"gemini": gemini_health, "ollama": ollama_health}

    def resolve_provider(
        self,
        override_mode: Optional[str] = None,
    ) -> Tuple[BaseLLMClient, str, bool]:
        """Resolve active LLM provider honoring Automatic mode policy and explicit selection.

        Returns (client, chosen_model, fallback_used).
        Never silently switches providers unless mode == 'automatic'.
        """
        settings = self.settings_manager.load_settings()
        mode = (override_mode or settings.provider_mode or "automatic").lower()

        if mode == "gemini":
            key = self.settings_manager.get_gemini_api_key()
            if not key:
                raise ProviderUnavailableError(
                    "Gemini mode is selected, but no Gemini API key is configured. "
                    "Please add your key in Settings or switch to Ollama/Automatic mode."
                )
            return (self.build_gemini_client(), settings.gemini_model, False)

        if mode == "ollama":
            ollama_client = self.build_ollama_client()
            health = ollama_client.health_check()
            if not health.available:
                raise ProviderUnavailableError(
                    f"Ollama mode is selected, but Ollama is unavailable: {health.message}"
                )
            chosen = settings.ollama_model if settings.ollama_model in health.models else health.models[0]
            return (ollama_client, chosen, False)

        # Automatic mode policy:
        # 1. Prefer user's Gemini when configured and healthy
        # 2. Fall back to backend default Grok engine (if configured)
        # 3. Fall back to discovered local Ollama model
        key = self.settings_manager.get_gemini_api_key()
        if key:
            gemini_client = self.build_gemini_client()
            if settings.gemini_key_validated:
                return (gemini_client, settings.gemini_model, False)
            g_health = gemini_client.health_check()
            if g_health.available:
                return (gemini_client, settings.gemini_model, False)

        grok_client = self.build_grok_client()
        if grok_client is not None:
            return (grok_client, grok_client.default_model, bool(key))

        ollama_client = self.build_ollama_client()
        o_health = ollama_client.health_check()
        if o_health.available:
            chosen = settings.ollama_model if settings.ollama_model in o_health.models else o_health.models[0]
            return (ollama_client, chosen, bool(key))

        raise ProviderUnavailableError(
            "No AI provider is currently available. Configure a valid Gemini API key "
            "or start local Ollama with a chat model installed."
        )

    def _prepare_rag_context(
        self,
        user_query: str,
        category: str,
        language_hint: str,
        is_ongoing_dispute: bool,
        refusal_prefix: str,
    ) -> Tuple[bool, str, str, List[VerifiedCitation], Optional[str]]:
        """Run retrieval, guardrails, procedure/authority extraction, and prompt assembly.

        Returns (can_generate, system_prompt, user_prompt, verified_citations, direct_answer_if_insufficient).
        """
        settings = self.settings_manager.load_settings()
        retriever = LegalRetriever(
            vector_store=self.document_manager.vector_store,
            embedding_service=self.embedding_service,
            similarity_threshold=settings.similarity_threshold,
            top_k=settings.top_k,
        )
        owner_filter = (
            self.document_manager.owner_id
            if self.document_manager.owner_id and self.document_manager.owner_id != "system"
            else None
        )
        retrieval = retriever.retrieve(query=user_query, category=category, owner_id=owner_filter)
        cat_label = LEGAL_CATEGORIES[category]["label"]

        if not retrieval.sufficient_evidence:
            direct_msg = ResponseFormatter.format_insufficient_evidence_response(
                category_label=cat_label,
                status_message=retrieval.status_message,
                corpus_empty=retrieval.corpus_empty,
                language_hint=language_hint,
                refusal_prefix=refusal_prefix if is_ongoing_dispute else None,
            )
            return (False, "", "", [], direct_msg)

        verified_citations = self.citation_engine.build_verified_citations(retrieval.clauses)
        proc_guidance = extract_procedural_guidance(retrieval.clauses)
        auth_routing = route_authorities(retrieval.clauses)

        # Build untrusted source evidence block with explicit metadata
        evidence_blocks: List[str] = []
        for cit in verified_citations:
            evidence_blocks.append(
                f"[{cit.citation_id}] Document: {cit.filename} | "
                f"Section/Clause: {cit.section_clause} | "
                f"Page: {cit.page_range or cit.page_number} | "
                f"Status: {cit.source_status}\n"
                f"Heading: {cit.heading or 'N/A'}\n"
                f"Text:\n{cit.full_text}"
            )
        wrapped_corpus = wrap_untrusted_source_context("\n\n---\n\n".join(evidence_blocks))

        system_prompt = ResponseFormatter.build_rag_system_prompt(
            category_label=cat_label,
            language_hint=language_hint,
            authority_result=auth_routing,
            procedure_result=proc_guidance,
            is_ongoing_dispute=is_ongoing_dispute,
        )
        user_prompt = (
            f"User Question: {user_query}\n\n"
            f"Retrieved Legal Evidence:\n{wrapped_corpus}\n\n"
            "Provide a clear, accurate response grounded strictly in the retrieved evidence above."
        )
        return (True, system_prompt, user_prompt, verified_citations, None)

    @staticmethod
    def _clarification_message(language_hint: str) -> str:
        if language_hint == "Hinglish":
            return (
                "Aapka sawaal thoda adhoora hai. Kripya batayein ki aap kis baare mein madad chahte hain — "
                "Consumer Rights, Tenant/Rental rules, Student Grievance, Workplace Leave, ya koi general sawaal?"
            )
        return (
            "Could you clarify what you need help with? You can ask a general/educational question, "
            "or ask about Consumer Rights, Tenant/Rental rules, Student Grievances, or Workplace Leave policies."
        )

    def _automatic_fallbacks(self, failed_provider: str) -> List[Tuple[BaseLLMClient, str]]:
        """Build ordered backup providers when Automatic mode primary inference fails."""
        backups: List[Tuple[BaseLLMClient, str]] = []
        if failed_provider != "grok":
            grok_client = self.build_grok_client()
            if grok_client is not None:
                backups.append((grok_client, grok_client.default_model))
        if failed_provider != "ollama":
            ollama_client = self.build_ollama_client()
            o_health = ollama_client.health_check()
            if o_health.available:
                settings = self.settings_manager.load_settings()
                o_model = (
                    settings.ollama_model
                    if settings.ollama_model in o_health.models
                    else o_health.models[0]
                )
                backups.append((ollama_client, o_model))
        return backups

    def _call_with_automatic_fallback(
        self,
        client: BaseLLMClient,
        model: str,
        prompt: str,
        system_prompt: str,
        history: List[ChatMessage],
        provider_mode: str,
        temperature: float = 0.3,
    ) -> Tuple[str, str, str, bool]:
        """Execute generation; fall back cleanly ONLY when mode is 'automatic'."""
        try:
            resp = client.generate(
                prompt=prompt,
                system_prompt=system_prompt,
                history=history,
                model=model,
                temperature=temperature,
            )
            return (resp.text, resp.provider, resp.model, False)
        except (GeminiClientError, GrokClientError, Exception) as exc:
            last_err = exc
            if provider_mode == "automatic":
                for backup_client, backup_model in self._automatic_fallbacks(client.provider_name):
                    try:
                        resp = backup_client.generate(
                            prompt=prompt,
                            system_prompt=system_prompt,
                            history=history,
                            model=backup_model,
                            temperature=temperature,
                        )
                        return (resp.text, resp.provider, resp.model, True)
                    except Exception as backup_exc:
                        last_err = backup_exc
                        continue
            raise ProviderUnavailableError(str(last_err)) from exc

    def process_message(
        self,
        conversation_id: str,
        user_query: str,
        category_override: Optional[str] = None,
        persist_user_message: bool = True,
        stream_callback: Optional[Callable[[str], None]] = None,
        provider_mode_override: Optional[str] = None,
    ) -> ChatTurnResult:
        """Process a user prompt end-to-end through the shared LegalMateAI pipeline."""
        start = time.perf_counter()
        settings = self.settings_manager.load_settings()
        eff_mode = provider_mode_override or settings.provider_mode

        # Load isolated history BEFORE appending the current turn
        history = self.memory_manager.get_short_term_history(conversation_id, max_turns=6)
        if persist_user_message:
            self.memory_manager.append_message(conversation_id, "user", user_query)

        # Resolve provider early so multilingual classification & generation share the same provider
        client, chosen_model, fallback_used = self.resolve_provider(override_mode=eff_mode)

        # Intent classification & routing
        intent_res: IntentResult = self.intent_classifier.classify(
            query=user_query,
            history=history,
            category_override=category_override,
            llm_client=client,
        )
        plan: RoutingPlan = self.query_router.route(intent_res)

        # Guardrail check for ongoing case / live dispute refusal
        guardrail = assess_case_specific_request(user_query)

        # Handle P6 Ambiguous
        if plan.path == "clarify" and not guardrail.is_ongoing_case_request:
            answer = self._clarification_message(plan.language_hint)
            if stream_callback:
                stream_callback(answer)
            elapsed = (time.perf_counter() - start) * 1000.0
            self.memory_manager.append_message(
                conversation_id,
                "assistant",
                answer,
                metadata={
                    "provider": client.provider_name,
                    "model": chosen_model,
                    "intent": plan.intent,
                    "routing_path": plan.path,
                    "language_hint": plan.language_hint,
                    "latency_ms": round(elapsed, 1),
                },
            )
            return ChatTurnResult(
                answer=answer,
                provider=client.provider_name,
                model=chosen_model,
                intent=plan.intent,
                routing_path=plan.path,
                category=None,
                language_hint=plan.language_hint,
                latency_ms=elapsed,
                fallback_used=fallback_used,
            )

        # Handle P1 Supported Legal Domain (RAG path)
        if plan.path == "rag_legal" and plan.category:
            can_gen, sys_prompt, rag_prompt, citations, direct_msg = self._prepare_rag_context(
                user_query=user_query,
                category=plan.category,
                language_hint=plan.language_hint,
                is_ongoing_dispute=guardrail.is_ongoing_case_request,
                refusal_prefix=guardrail.refusal_prefix,
            )
            if not can_gen and direct_msg is not None:
                if stream_callback:
                    stream_callback(direct_msg)
                elapsed = (time.perf_counter() - start) * 1000.0
                self.memory_manager.append_message(
                    conversation_id,
                    "assistant",
                    direct_msg,
                    metadata={
                        "provider": client.provider_name,
                        "model": chosen_model,
                        "intent": plan.intent,
                        "routing_path": plan.path,
                        "category": plan.category,
                        "language_hint": plan.language_hint,
                        "corpus_verified": False,
                        "is_ongoing_dispute_refusal": guardrail.is_ongoing_case_request,
                        "latency_ms": round(elapsed, 1),
                    },
                )
                return ChatTurnResult(
                    answer=direct_msg,
                    provider=client.provider_name,
                    model=chosen_model,
                    intent=plan.intent,
                    routing_path=plan.path,
                    category=plan.category,
                    language_hint=plan.language_hint,
                    latency_ms=elapsed,
                    fallback_used=fallback_used,
                    is_ongoing_dispute_refusal=guardrail.is_ongoing_case_request,
                    corpus_verified=False,
                )

            # Check cloud disclosure setting when sending local document excerpts to Gemini
            if client.provider_name == "gemini" and not settings.allow_cloud_doc_context:
                raise ProviderUnavailableError(
                    "Sending local document excerpts to cloud Gemini is disabled in Settings. "
                    "Enable cloud context sharing or switch to local Ollama."
                )

            # Generate grounded answer (streaming if callback supplied)
            raw_text, used_provider, used_model, fb = self._generate_maybe_stream(
                client=client,
                model=chosen_model,
                prompt=rag_prompt,
                system_prompt=sys_prompt,
                history=history,
                provider_mode=eff_mode,
                temperature=0.15,
                stream_callback=stream_callback,
            )
            fallback_used = fallback_used or fb

            cleaned_text, warnings = self.citation_engine.validate_model_output(raw_text, citations)
            if used_provider == "gemini":
                warnings.append("Cloud disclosure: Retrieved excerpts from your selected corpus were processed via Gemini.")

            final_answer = ResponseFormatter.format_final_legal_response(
                body_text=cleaned_text,
                verified_citations=citations,
                citation_warnings=warnings,
                is_ongoing_dispute=guardrail.is_ongoing_case_request,
                refusal_prefix=guardrail.refusal_prefix,
                include_disclaimer=True,
            )
            elapsed = (time.perf_counter() - start) * 1000.0
            self.memory_manager.append_message(
                conversation_id,
                "assistant",
                final_answer,
                metadata={
                    "provider": used_provider,
                    "model": used_model,
                    "intent": plan.intent,
                    "routing_path": plan.path,
                    "category": plan.category,
                    "language_hint": plan.language_hint,
                    "corpus_verified": True,
                    "is_ongoing_dispute_refusal": guardrail.is_ongoing_case_request,
                    "citations": [
                        {
                            "citation_id": c.citation_id,
                            "doc_id": c.doc_id,
                            "filename": c.filename,
                            "section_clause": c.section_clause,
                            "page_number": c.page_number,
                            "page_range": c.page_range,
                            "heading": c.heading,
                            "excerpt": c.excerpt,
                            "full_text": c.full_text,
                            "source_status": c.source_status,
                            "metadata_complete": c.metadata_complete,
                            "similarity": round(c.similarity, 3),
                        }
                        for c in citations
                    ],
                    "warnings": warnings,
                    "latency_ms": round(elapsed, 1),
                },
            )
            return ChatTurnResult(
                answer=final_answer,
                provider=used_provider,
                model=used_model,
                intent=plan.intent,
                routing_path=plan.path,
                category=plan.category,
                language_hint=plan.language_hint,
                citations=citations,
                warnings=warnings,
                latency_ms=elapsed,
                fallback_used=fallback_used,
                is_ongoing_dispute_refusal=guardrail.is_ongoing_case_request,
                corpus_verified=True,
            )

        # Handle P2 Other Legal OR an ongoing-dispute query outside the 4 domains
        if plan.path == "other_legal" or guardrail.is_ongoing_case_request:
            sys_prompt = ResponseFormatter.build_other_legal_system_prompt(plan.language_hint)
            if guardrail.is_ongoing_case_request:
                sys_prompt += (
                    "\nCRITICAL: Refuse to evaluate merits or predict outcomes for the user's specific live dispute. "
                    "Offer only general awareness and recommend consulting a qualified lawyer."
                )
            raw_text, used_provider, used_model, fb = self._generate_maybe_stream(
                client=client,
                model=chosen_model,
                prompt=user_query,
                system_prompt=sys_prompt,
                history=history,
                provider_mode=eff_mode,
                temperature=0.25,
                stream_callback=stream_callback,
            )
            fallback_used = fallback_used or fb
            final_answer = ResponseFormatter.format_final_legal_response(
                body_text=raw_text,
                verified_citations=[],
                citation_warnings=[],
                is_ongoing_dispute=guardrail.is_ongoing_case_request,
                refusal_prefix=guardrail.refusal_prefix,
                include_disclaimer=True,
            )
            elapsed = (time.perf_counter() - start) * 1000.0
            self.memory_manager.append_message(
                conversation_id,
                "assistant",
                final_answer,
                metadata={
                    "provider": used_provider,
                    "model": used_model,
                    "intent": plan.intent,
                    "routing_path": "other_legal",
                    "language_hint": plan.language_hint,
                    "is_ongoing_dispute_refusal": guardrail.is_ongoing_case_request,
                    "latency_ms": round(elapsed, 1),
                },
            )
            return ChatTurnResult(
                answer=final_answer,
                provider=used_provider,
                model=used_model,
                intent=plan.intent,
                routing_path="other_legal",
                category=None,
                language_hint=plan.language_hint,
                latency_ms=elapsed,
                fallback_used=fallback_used,
                is_ongoing_dispute_refusal=guardrail.is_ongoing_case_request,
                corpus_verified=False,
            )

        # Handle P3 General Practical / P4 Educational / P5 Conversational (NO forced legal RAG!)
        sys_prompt = ResponseFormatter.build_general_system_prompt(plan.path, plan.language_hint)
        raw_text, used_provider, used_model, fb = self._generate_maybe_stream(
            client=client,
            model=chosen_model,
            prompt=user_query,
            system_prompt=sys_prompt,
            history=history,
            provider_mode=eff_mode,
            temperature=0.5,
            stream_callback=stream_callback,
        )
        fallback_used = fallback_used or fb
        elapsed = (time.perf_counter() - start) * 1000.0
        self.memory_manager.append_message(
            conversation_id,
            "assistant",
            raw_text,
            metadata={
                "provider": used_provider,
                "model": used_model,
                "intent": plan.intent,
                "routing_path": plan.path,
                "language_hint": plan.language_hint,
                "latency_ms": round(elapsed, 1),
            },
        )
        return ChatTurnResult(
            answer=raw_text,
            provider=used_provider,
            model=used_model,
            intent=plan.intent,
            routing_path=plan.path,
            category=None,
            language_hint=plan.language_hint,
            latency_ms=elapsed,
            fallback_used=fallback_used,
        )

    def _generate_maybe_stream(
        self,
        client: BaseLLMClient,
        model: str,
        prompt: str,
        system_prompt: str,
        history: List[ChatMessage],
        provider_mode: str,
        temperature: float,
        stream_callback: Optional[Callable[[str], None]] = None,
    ) -> Tuple[str, str, str, bool]:
        """Stream chunks to callback if supplied, with Automatic-mode fallback on failure."""
        if stream_callback is None:
            return self._call_with_automatic_fallback(
                client=client,
                model=model,
                prompt=prompt,
                system_prompt=system_prompt,
                history=history,
                provider_mode=provider_mode,
                temperature=temperature,
            )

        accumulated: List[str] = []
        try:
            for chunk in client.stream_generate(
                prompt=prompt,
                system_prompt=system_prompt,
                history=history,
                model=model,
                temperature=temperature,
            ):
                accumulated.append(chunk)
                stream_callback("".join(accumulated))
            full_text = "".join(accumulated).strip()
            if not full_text:
                raise RuntimeError("Empty streamed response.")
            return (full_text, client.provider_name, model, False)
        except Exception as exc:
            last_err = exc
            if provider_mode == "automatic":
                for backup_client, backup_model in self._automatic_fallbacks(client.provider_name):
                    try:
                        accumulated = []
                        for chunk in backup_client.stream_generate(
                            prompt=prompt,
                            system_prompt=system_prompt,
                            history=history,
                            model=backup_model,
                            temperature=temperature,
                        ):
                            accumulated.append(chunk)
                            stream_callback("".join(accumulated))
                        full_text = "".join(accumulated).strip()
                        if full_text:
                            return (full_text, backup_client.provider_name, backup_model, True)
                    except Exception as backup_exc:
                        last_err = backup_exc
                        continue
            raise ProviderUnavailableError(str(last_err)) from exc
