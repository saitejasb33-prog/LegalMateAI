"""Routes classified user intents to the appropriate execution pipeline."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from backend.intent_classifier import (
    INTENT_P1_SUPPORTED_LEGAL,
    INTENT_P2_OTHER_LEGAL,
    INTENT_P3_GENERAL_PRACTICAL,
    INTENT_P4_EDUCATIONAL,
    INTENT_P5_CONVERSATIONAL,
    INTENT_P6_AMBIGUOUS,
    IntentResult,
)


@dataclass
class RoutingPlan:
    """Execution plan produced by QueryRouter."""

    path: str  # "rag_legal" | "other_legal" | "general_practical" | "educational" | "conversational" | "clarify"
    intent: str
    category: Optional[str]
    use_rag: bool
    apply_legal_disclaimer: bool
    language_hint: str
    reason: str


class QueryRouter:
    """Maps classified IntentResult to the corresponding processing path."""

    @staticmethod
    def route(intent_result: IntentResult) -> RoutingPlan:
        intent = intent_result.intent
        if intent == INTENT_P1_SUPPORTED_LEGAL and intent_result.category:
            return RoutingPlan(
                path="rag_legal",
                intent=intent,
                category=intent_result.category,
                use_rag=True,
                apply_legal_disclaimer=True,
                language_hint=intent_result.language_hint,
                reason=intent_result.reason,
            )
        if intent == INTENT_P2_OTHER_LEGAL:
            return RoutingPlan(
                path="other_legal",
                intent=intent,
                category=None,
                use_rag=False,
                apply_legal_disclaimer=True,
                language_hint=intent_result.language_hint,
                reason=intent_result.reason,
            )
        if intent == INTENT_P3_GENERAL_PRACTICAL:
            return RoutingPlan(
                path="general_practical",
                intent=intent,
                category=None,
                use_rag=False,
                apply_legal_disclaimer=False,
                language_hint=intent_result.language_hint,
                reason=intent_result.reason,
            )
        if intent == INTENT_P4_EDUCATIONAL:
            return RoutingPlan(
                path="educational",
                intent=intent,
                category=None,
                use_rag=False,
                apply_legal_disclaimer=False,
                language_hint=intent_result.language_hint,
                reason=intent_result.reason,
            )
        if intent == INTENT_P5_CONVERSATIONAL:
            return RoutingPlan(
                path="conversational",
                intent=intent,
                category=None,
                use_rag=False,
                apply_legal_disclaimer=False,
                language_hint=intent_result.language_hint,
                reason=intent_result.reason,
            )
        return RoutingPlan(
            path="clarify",
            intent=INTENT_P6_AMBIGUOUS,
            category=None,
            use_rag=False,
            apply_legal_disclaimer=False,
            language_hint=intent_result.language_hint,
            reason=intent_result.reason,
        )
