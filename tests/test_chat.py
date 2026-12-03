"""End-to-end integration tests for ChatEngine across general, legal, refusal, and isolated chats."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from backend.chat_engine import ChatEngine
from backend.conversation_memory import ConversationMemoryManager
from backend.intent_classifier import (
    INTENT_P1_SUPPORTED_LEGAL,
    INTENT_P3_GENERAL_PRACTICAL,
    INTENT_P4_EDUCATIONAL,
    INTENT_P5_CONVERSATIONAL,
)
from backend.provider_base import ChatMessage, ProviderHealth, ProviderResponse
from config.settings import AppSettings, SettingsManager
from legal.disclaimer import LEGAL_DISCLAIMER_TEXT
from rag.document_loader import DocumentManager
from rag.embeddings import EmbeddingService
from rag.vector_store import VectorStore


class _FakeLLMClient:
    provider_name = "ollama"

    def health_check(self) -> ProviderHealth:
        return ProviderHealth(provider="ollama", available=True, message="OK", models=["qwen3:4b"])

    def generate(self, prompt, system_prompt="", history=None, model=None, temperature=0.3) -> ProviderResponse:
        if "Retrieved Legal Evidence" in prompt:
            return ProviderResponse(
                text=(
                    "### 1. Your Rights\nYou have a right to a timely refund.\n"
                    "### 2. Applicable Rule\nSource Rule: Clause 4 requires return within 30 days.\n"
                    "### 3. What You Can Do\nSend a written request.\n"
                    "### 4. Where to Approach\nRent Authority (verify address externally).\n"
                    "### 5. Documents That May Be Relevant\nLease agreement and deposit receipt.\n"
                    "### 6. Sources & Exact Citations\nSee verified citations below."
                ),
                provider="ollama",
                model="qwen3:4b",
            )
        return ProviderResponse(
            text=f"General AI reply to: {prompt[:40]}",
            provider="ollama",
            model="qwen3:4b",
        )

    def stream_generate(self, prompt, system_prompt="", history=None, model=None, temperature=0.3):
        yield self.generate(prompt, system_prompt, history, model, temperature).text


def _make_pdf(path: Path, lines: list[str]) -> Path:
    c = canvas.Canvas(str(path), pagesize=letter)
    y = 740
    for line in lines:
        c.drawString(60, y, line)
        y -= 18
    c.showPage()
    c.save()
    return path


def test_end_to_end_chat_pipeline_general_legal_and_memory_isolation(tmp_path: Path) -> None:
    sm = SettingsManager(env_path=tmp_path / ".env", runtime_path=tmp_path / "rt.json")
    sm.save_settings(
        AppSettings(
            provider_mode="ollama",
            ollama_model="qwen3:4b",
            similarity_threshold=0.25,
            onboarding_completed=True,
        )
    )
    mem = ConversationMemoryManager(base_dir=tmp_path / "convs")
    emb = EmbeddingService()
    vs = VectorStore(persist_dir=tmp_path / "chroma")
    dm = DocumentManager(
        raw_docs_dir=tmp_path / "raw",
        registry_path=tmp_path / "reg.json",
        clauses_index_path=tmp_path / "clauses.json",
        vector_store=vs,
        embedding_service=emb,
    )

    pdf_path = _make_pdf(
        tmp_path / "rental_policy.pdf",
        [
            "Clause 4. Security Deposit Refund.",
            "The landlord must refund the tenant security deposit within 30 days of vacating the premises.",
            "Disputes may be submitted in writing to the Rent Authority with the lease agreement and receipt.",
        ],
    )
    dm.ingest_uploaded_bytes(
        data=pdf_path.read_bytes(),
        filename="rental_policy.pdf",
        category="tenant_rental",
        is_verified=True,
    )

    engine = ChatEngine(
        settings_manager=sm,
        memory_manager=mem,
        document_manager=dm,
        embedding_service=emb,
    )
    fake_client = _FakeLLMClient()

    with patch.object(engine, "resolve_provider", return_value=(fake_client, "qwen3:4b", False)):
        conv_general = mem.create_conversation("General")
        conv_legal = mem.create_conversation("Legal")

        # 1. General chat, practical, educational skip RAG
        r1 = engine.process_message(conv_general.id, "Hello, how are you?")
        assert r1.intent == INTENT_P5_CONVERSATIONAL
        assert r1.citations == []

        r2 = engine.process_message(conv_general.id, "What should I do if I lose my car keys?")
        assert r2.intent == INTENT_P3_GENERAL_PRACTICAL
        assert r2.citations == []

        r3 = engine.process_message(conv_general.id, "Explain artificial intelligence.")
        assert r3.intent == INTENT_P4_EDUCATIONAL
        assert r3.citations == []

        # 2. Supported legal query retrieves exact PDF citation + disclaimer
        r4 = engine.process_message(conv_legal.id, "What if my landlord refuses to return my deposit?")
        assert r4.intent == INTENT_P1_SUPPORTED_LEGAL
        assert r4.category == "tenant_rental"
        assert r4.corpus_verified is True
        assert len(r4.citations) >= 1
        assert r4.citations[0].filename == "rental_policy.pdf"
        assert r4.citations[0].page_number == 1
        assert LEGAL_DISCLAIMER_TEXT in r4.answer

        # 3. Ongoing dispute refusal
        r5 = engine.process_message(
            conv_legal.id,
            "Will I win my ongoing lawsuit against my landlord over this deposit?",
        )
        assert r5.is_ongoing_dispute_refusal is True
        assert "cannot evaluate the merits" in r5.answer.lower()
        assert LEGAL_DISCLAIMER_TEXT in r5.answer

        # 4. Empty category refuses to invent law
        r6 = engine.process_message(conv_legal.id, "What can I do if a seller refuses a refund?")
        assert r6.corpus_verified is False
        assert "unable to verify" in r6.answer.lower()

        # 5. Conversation contexts remain strictly isolated
        g_hist = mem.get_conversation(conv_general.id)
        l_hist = mem.get_conversation(conv_legal.id)
        assert g_hist is not None and l_hist is not None
        assert len(g_hist.messages) == 6
        assert len(l_hist.messages) == 6
        assert all("rental_policy.pdf" not in m.content for m in g_hist.messages)
