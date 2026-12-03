"""Hybrid semantic + linguistic intent classifier with P1-P6 priority and multilingual support."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from backend.provider_base import BaseLLMClient, ChatMessage
from config.settings import LEGAL_CATEGORIES
from rag.embeddings import EmbeddingService

# Priority intent labels matching PRD Section 9
INTENT_P1_SUPPORTED_LEGAL = "P1_SUPPORTED_LEGAL"
INTENT_P2_OTHER_LEGAL = "P2_OTHER_LEGAL"
INTENT_P3_GENERAL_PRACTICAL = "P3_GENERAL_PRACTICAL"
INTENT_P4_EDUCATIONAL = "P4_EDUCATIONAL"
INTENT_P5_CONVERSATIONAL = "P5_CONVERSATIONAL"
INTENT_P6_AMBIGUOUS = "P6_AMBIGUOUS"

_GREETING_RE = re.compile(
    r"^\s*(hi+|hello+|hey+|hii+|namaste|namaskara|vanakkam|sat sri akal|good\s*(morning|afternoon|evening|night)|"
    r"how are you(\s*doing)?|thanks|thank you|thx|bye|goodbye|ok|okay|cool|nice|who are you|what can you do)\s*[!?.]*\s*$",
    re.I,
)

# Hinglish & common multilingual tokens for language hint detection
_HINGLISH_MARKERS = re.compile(
    r"\b(mera|meri|mere|kya|kaise|karu|karun|nahi|nhi|wapas|paise|paisa|dukaan|samaan|"
    r"makaan|kiraya|malik|chutti|naukri|college|fees|dastavez|madad|batao|bataiye|samjhao|"
    r"bhai|yaar|theek|ha|haan|kyu|kyun|kahan|kab|kaun)\b",
    re.I,
)

_FOLLOWUP_RE = re.compile(
    r"^\s*(what about|how about|and what|what if they|what documents|where do i|which authority|"
    r"can you explain more|elaborate|tell me more|next steps|and for|in that case|uske baad|phir kya)\b",
    re.I,
)

# Curated semantic prototypes for embedding-based classification
_PROTOTYPES: Dict[str, Tuple[str, Optional[str], List[str]]] = {
    "consumer_protection": (
        INTENT_P1_SUPPORTED_LEGAL,
        "consumer_protection",
        [
            "seller refuses refund for defective product or online order",
            "consumer rights warranty replacement unfair trade practice complaint",
            "damaged item delivered e-commerce customer support refuses return",
            "overcharging billing fraud consumer court redressal",
        ],
    ),
    "tenant_rental": (
        INTENT_P1_SUPPORTED_LEGAL,
        "tenant_rental",
        [
            "landlord refuses to return security deposit after vacating apartment",
            "tenant eviction notice rent agreement rental rights house owner",
            "rent increase lock-in period lease termination repair obligations",
        ],
    ),
    "student_grievance": (
        INTENT_P1_SUPPORTED_LEGAL,
        "student_grievance",
        [
            "college or university withholding original certificates or marksheets",
            "student grievance redressal fee refund admission cancellation ragging",
            "exam evaluation hostel scholarship complaint against university",
        ],
    ),
    "workplace_leave": (
        INTENT_P1_SUPPORTED_LEGAL,
        "workplace_leave",
        [
            "workplace leave policy annual sick casual maternity paternity leave",
            "employer denied medical leave earned leave encashment HR policy",
            "notice period leave balance bereavement leave rules at work",
        ],
    ),
    "other_legal": (
        INTENT_P2_OTHER_LEGAL,
        None,
        [
            "criminal law FIR bail police arrest theft cybercrime IPC BNS",
            "divorce alimony child custody marriage registration family law",
            "income tax GST customs corporate merger patent trademark copyright",
            "property sale deed inheritance will traffic challan visa immigration",
        ],
    ),
    "general_practical": (
        INTENT_P3_GENERAL_PRACTICAL,
        None,
        [
            "what should I do if I lose my car keys or lock myself out",
            "practical tips for organizing time travel packing cooking troubleshooting",
            "lost wallet phone charger repair daily life advice how to fix laptop",
        ],
    ),
    "educational": (
        INTENT_P4_EDUCATIONAL,
        None,
        [
            "explain artificial intelligence machine learning neural networks",
            "how does Python sorting algorithm photosynthesis gravity work",
            "teach me mathematics calculus history biology computer science programming",
        ],
    ),
    "conversational": (
        INTENT_P5_CONVERSATIONAL,
        None,
        [
            "hello how are you doing today nice to meet you",
            "thank you so much for your help goodbye have a great day",
        ],
    ),
}

# Domain keyword boosts (auxiliary only, never brittle sole decision)
_DOMAIN_HINTS: Dict[str, Tuple[str, ...]] = {
    "consumer_protection": ("consumer", "refund", "seller", "defective", "warranty", "product", "order", "ecommerce", "e-commerce", "dukaan", "samaan"),
    "tenant_rental": ("landlord", "tenant", "deposit", "rent", "lease", "evict", "eviction", "rental", "flat", "kiraya", "makaan"),
    "student_grievance": ("student", "college", "university", "grievance", "marksheet", "certificate", "withhold", "hostel", "tuition", "admission", "ugc", "exam"),
    "workplace_leave": ("leave", "maternity", "paternity", "sick leave", "casual leave", "earned leave", "employer", "workplace", "hr", "chutti", "office"),
}

_OTHER_LEGAL_HINTS = (
    "divorce", "alimony", "custody", "fir", "police", "bail", "murder", "criminal",
    "patent", "trademark", "copyright", "income tax", "gst", "visa", "passport",
    "immigration", "inheritance", "will ", "probate", "traffic challan", "supreme court",
)

_PRACTICAL_HINTS = (
    "car key", "car keys", "lost my keys", "locked out", "recipe", "cook ", "workout",
    "sleep better", "travel itinerary", "battery drain", "wifi not working",
)

_EDUCATIONAL_HINTS = (
    "artificial intelligence", "machine learning", "deep learning", "python", "java",
    "javascript", "algorithm", "quantum", "photosynthesis", "calculus", "theorem",
    "history of", "how does photosynthesis", "what is ai", "explain ai",
)


def detect_language_hint(text: str) -> str:
    """Detect script or Hinglish/English hint for response language alignment."""
    for ch in text:
        code = ord(ch)
        if 0x0900 <= code <= 0x097F:
            return "Hindi (Devanagari)"
        if 0x0C80 <= code <= 0x0CFF:
            return "Kannada"
        if 0x0C00 <= code <= 0x0C7F:
            return "Telugu"
        if 0x0A00 <= code <= 0x0A7F:
            return "Punjabi (Gurmukhi)"
    if _HINGLISH_MARKERS.search(text):
        return "Hinglish"
    return "English"


def _cosine_sim(a: List[float], b: List[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


@dataclass
class IntentResult:
    """Structured intent classification output."""

    intent: str
    category: Optional[str]
    confidence: float
    language_hint: str
    reason: str
    is_followup: bool = False


class IntentClassifier:
    """Hybrid semantic + LLM fallback intent classifier."""

    def __init__(self, embedding_service: Optional[EmbeddingService] = None) -> None:
        self.embedding_service = embedding_service or EmbeddingService()
        self._prototype_vectors: Optional[Dict[str, Tuple[str, Optional[str], List[List[float]]]]] = None

    def _ensure_prototypes(self) -> Dict[str, Tuple[str, Optional[str], List[List[float]]]]:
        if self._prototype_vectors is not None:
            return self._prototype_vectors
        built: Dict[str, Tuple[str, Optional[str], List[List[float]]]] = {}
        for key, (intent, cat, phrases) in _PROTOTYPES.items():
            vecs = self.embedding_service.embed_documents(phrases)
            built[key] = (intent, cat, vecs)
        self._prototype_vectors = built
        return built

    @staticmethod
    def _extract_last_legal_category(history: Optional[List[ChatMessage]]) -> Optional[str]:
        if not history:
            return None
        combined = " ".join(m.content.lower() for m in history[-4:])
        for cat, hints in _DOMAIN_HINTS.items():
            if any(h in combined for h in hints):
                return cat
        return None

    def _llm_classify(
        self,
        query: str,
        llm_client: BaseLLMClient,
    ) -> Optional[Tuple[str, Optional[str], float]]:
        """Optional structured LLM classification for non-English scripts or narrow margins."""
        sys_prompt = (
            "Classify the user message into exactly ONE JSON object with keys: "
            "`intent` and `category`.\n"
            "Allowed `intent` values:\n"
            "- P1_SUPPORTED_LEGAL (only if clearly about consumer protection/refunds, "
            "tenant/rental deposits/leases, student grievances/college rules, or workplace leave policy)\n"
            "- P2_OTHER_LEGAL (legal topics outside those 4 domains, e.g. criminal, divorce, tax, visa)\n"
            "- P3_GENERAL_PRACTICAL (everyday practical advice like lost keys, troubleshooting)\n"
            "- P4_EDUCATIONAL (learning, science, math, coding, AI)\n"
            "- P5_CONVERSATIONAL (greetings, thanks, casual chat)\n"
            "- P6_AMBIGUOUS (too vague to understand intent)\n"
            "Allowed `category` values: consumer_protection, tenant_rental, student_grievance, "
            "workplace_leave, or null.\n"
            "Respond with raw JSON only."
        )
        try:
            resp = llm_client.generate(
                prompt=query,
                system_prompt=sys_prompt,
                temperature=0.0,
            )
            match = re.search(r"\{.*\}", resp.text, re.DOTALL)
            if not match:
                return None
            data = json.loads(match.group(0))
            intent = data.get("intent", "")
            category = data.get("category")
            valid_intents = {
                INTENT_P1_SUPPORTED_LEGAL,
                INTENT_P2_OTHER_LEGAL,
                INTENT_P3_GENERAL_PRACTICAL,
                INTENT_P4_EDUCATIONAL,
                INTENT_P5_CONVERSATIONAL,
                INTENT_P6_AMBIGUOUS,
            }
            if intent not in valid_intents:
                return None
            if category not in LEGAL_CATEGORIES:
                category = None
            if intent == INTENT_P1_SUPPORTED_LEGAL and category is None:
                return None
            return (intent, category, 0.85)
        except Exception:
            return None

    def classify(
        self,
        query: str,
        history: Optional[List[ChatMessage]] = None,
        category_override: Optional[str] = None,
        llm_client: Optional[BaseLLMClient] = None,
    ) -> IntentResult:
        """Classify query according to PRD P1-P6 priority without forcing general queries into RAG."""
        cleaned = (query or "").strip()
        lang_hint = detect_language_hint(cleaned)

        # 1. Empty or ultra-vague prompt -> P6 Ambiguous
        words = re.findall(r"\w+", cleaned, flags=re.UNICODE)
        if not cleaned or (len(words) <= 1 and not _GREETING_RE.match(cleaned) and lang_hint == "English"):
            return IntentResult(
                intent=INTENT_P6_AMBIGUOUS,
                category=None,
                confidence=0.9,
                language_hint=lang_hint,
                reason="Query is too brief or underspecified.",
            )

        # 2. Pure conversational greeting / thanks -> P5 Conversational
        if _GREETING_RE.match(cleaned):
            return IntentResult(
                intent=INTENT_P5_CONVERSATIONAL,
                category=None,
                confidence=0.98,
                language_hint=lang_hint,
                reason="Matched natural conversational greeting or courtesy.",
            )

        lower = cleaned.lower()

        # 3. Follow-up detection with recent legal context
        if _FOLLOWUP_RE.match(cleaned) and history:
            prev_cat = category_override if category_override in LEGAL_CATEGORIES else self._extract_last_legal_category(history)
            if prev_cat:
                return IntentResult(
                    intent=INTENT_P1_SUPPORTED_LEGAL,
                    category=prev_cat,
                    confidence=0.82,
                    language_hint=lang_hint,
                    reason=f"Follow-up question continuing active '{prev_cat}' context.",
                    is_followup=True,
                )

        # 4. Non-Latin script or Hinglish: use LLM classifier if available for high multilingual accuracy
        if lang_hint != "English" and llm_client is not None:
            llm_guess = self._llm_classify(cleaned, llm_client)
            if llm_guess is not None:
                intent, cat, conf = llm_guess
                return IntentResult(
                    intent=intent,
                    category=cat,
                    confidence=conf,
                    language_hint=lang_hint,
                    reason=f"Multilingual LLM classification ({lang_hint}).",
                )

        # 5. Clear practical / educational non-legal guards so general questions are never trapped in RAG
        if any(h in lower for h in _PRACTICAL_HINTS) and not any(
            any(dh in lower for dh in hints) for hints in _DOMAIN_HINTS.values()
        ):
            return IntentResult(
                intent=INTENT_P3_GENERAL_PRACTICAL,
                category=None,
                confidence=0.90,
                language_hint=lang_hint,
                reason="Detected everyday practical question.",
            )

        if any(h in lower for h in _EDUCATIONAL_HINTS) and not any(
            any(dh in lower for dh in hints) for hints in _DOMAIN_HINTS.values()
        ):
            return IntentResult(
                intent=INTENT_P4_EDUCATIONAL,
                category=None,
                confidence=0.90,
                language_hint=lang_hint,
                reason="Detected educational/technical concept query.",
            )

        # 6. Semantic embedding similarity against curated prototypes + mild domain cues
        q_vec = self.embedding_service.embed_query(cleaned)
        protos = self._ensure_prototypes()

        scored: List[Tuple[float, str, str, Optional[str]]] = []
        for proto_key, (intent, cat, vecs) in protos.items():
            best_sim = max(_cosine_sim(q_vec, v) for v in vecs)
            # Mild domain hint boost (0.14) helps informal/typo/Hinglish queries align accurately
            if cat and any(h in lower for h in _DOMAIN_HINTS.get(cat, ())):
                best_sim += 0.14
            elif proto_key == "other_legal" and any(h in lower for h in _OTHER_LEGAL_HINTS):
                best_sim += 0.14
            scored.append((best_sim, proto_key, intent, cat))

        scored.sort(key=lambda item: item[0], reverse=True)
        top_score, top_key, top_intent, top_cat = scored[0]
        second_score = scored[1][0] if len(scored) > 1 else 0.0

        # If semantic margin is narrow and an LLM is available, ask LLM to disambiguate
        if (top_score < 0.36 or (top_score - second_score) < 0.04) and llm_client is not None:
            llm_guess = self._llm_classify(cleaned, llm_client)
            if llm_guess is not None:
                intent, cat, conf = llm_guess
                return IntentResult(
                    intent=intent,
                    category=cat,
                    confidence=conf,
                    language_hint=lang_hint,
                    reason="LLM disambiguated borderline semantic intent.",
                )

        # Explicit sidebar category override applies when the user is asking a legal/ambiguous question
        if category_override in LEGAL_CATEGORIES and top_intent in (
            INTENT_P1_SUPPORTED_LEGAL,
            INTENT_P6_AMBIGUOUS,
        ):
            top_intent = INTENT_P1_SUPPORTED_LEGAL
            top_cat = category_override

        if top_score < 0.22 and not any(
            any(dh in lower for dh in hints) for hints in _DOMAIN_HINTS.values()
        ):
            return IntentResult(
                intent=INTENT_P6_AMBIGUOUS,
                category=None,
                confidence=round(top_score, 3),
                language_hint=lang_hint,
                reason="Low confidence across all intent categories; clarification requested.",
            )

        return IntentResult(
            intent=top_intent,
            category=top_cat,
            confidence=round(min(1.0, top_score), 3),
            language_hint=lang_hint,
            reason=f"Semantic match '{top_key}' (score={top_score:.2f}).",
        )
