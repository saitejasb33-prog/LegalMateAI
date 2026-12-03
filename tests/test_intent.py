"""Tests for hybrid P1-P6 intent classification and multilingual hints."""

from __future__ import annotations

import pytest

from backend.intent_classifier import (
    INTENT_P1_SUPPORTED_LEGAL,
    INTENT_P2_OTHER_LEGAL,
    INTENT_P3_GENERAL_PRACTICAL,
    INTENT_P4_EDUCATIONAL,
    INTENT_P5_CONVERSATIONAL,
    INTENT_P6_AMBIGUOUS,
    IntentClassifier,
    detect_language_hint,
)
from backend.provider_base import ChatMessage
from rag.embeddings import EmbeddingService


@pytest.fixture(scope="module")
def classifier() -> IntentClassifier:
    return IntentClassifier(embedding_service=EmbeddingService())


def test_conversational_and_general_paths_do_not_trigger_rag(classifier: IntentClassifier) -> None:
    res_hi = classifier.classify("Hello, how are you?")
    assert res_hi.intent == INTENT_P5_CONVERSATIONAL
    assert res_hi.category is None

    res_keys = classifier.classify("What should I do if I lose my car keys?")
    assert res_keys.intent == INTENT_P3_GENERAL_PRACTICAL
    assert res_keys.category is None

    res_ai = classifier.classify("Explain artificial intelligence.")
    assert res_ai.intent == INTENT_P4_EDUCATIONAL
    assert res_ai.category is None


def test_supported_legal_domains_routing(classifier: IntentClassifier) -> None:
    r_cons = classifier.classify("What can I do if an online seller refuses a refund?")
    assert r_cons.intent == INTENT_P1_SUPPORTED_LEGAL
    assert r_cons.category == "consumer_protection"

    r_rent = classifier.classify("What if my landlord refuses to return my security deposit?")
    assert r_rent.intent == INTENT_P1_SUPPORTED_LEGAL
    assert r_rent.category == "tenant_rental"

    r_stud = classifier.classify("Can my college withhold my original marksheet and certificates?")
    assert r_stud.intent == INTENT_P1_SUPPORTED_LEGAL
    assert r_stud.category == "student_grievance"

    r_work = classifier.classify("Explain workplace leave policies for medical and earned leave.")
    assert r_work.intent == INTENT_P1_SUPPORTED_LEGAL
    assert r_work.category == "workplace_leave"


def test_other_legal_and_ambiguous_intents(classifier: IntentClassifier) -> None:
    r_other = classifier.classify("How do divorce and child custody proceedings work?")
    assert r_other.intent == INTENT_P2_OTHER_LEGAL
    assert r_other.category is None

    r_amb = classifier.classify("help")
    assert r_amb.intent == INTENT_P6_AMBIGUOUS


def test_followup_preserves_domain_context(classifier: IntentClassifier) -> None:
    history = [
        ChatMessage(role="user", content="What if my landlord refuses to return my deposit?"),
        ChatMessage(role="assistant", content="Under the tenancy rules..."),
    ]
    res = classifier.classify("What documents do I need for this?", history=history)
    assert res.intent == INTENT_P1_SUPPORTED_LEGAL
    assert res.category == "tenant_rental"
    assert res.is_followup is True


def test_multilingual_language_detection() -> None:
    assert detect_language_hint("मेरा मकान मालिक डिपॉजिट वापस नहीं कर रहा") == "Hindi (Devanagari)"
    assert detect_language_hint("ನನ್ನ ಮನೆ ಮಾಲೀಕರು ಠೇವಣಿ ಹಿಂದಿರುಗಿಸುತ್ತಿಲ್ಲ") == "Kannada"
    assert detect_language_hint("నా అద్దె డిపాజిట్ తిరిగి ఇవ్వడం లేదు") == "Telugu"
    assert detect_language_hint("ਮੇਰਾ ਮਕਾਨ ਮਾਲਕ ਜਮ੍ਹਾਂ ਰਕਮ ਵਾਪਸ ਨਹੀਂ ਕਰ ਰਿਹਾ") == "Punjabi (Gurmukhi)"
    assert detect_language_hint("Mera landlord deposit wapas nahi kar raha") == "Hinglish"
