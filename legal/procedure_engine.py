"""Corpus-grounded procedural guidance extraction."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List

from rag.retriever import RetrievedClause

_PROCEDURE_HINT_RE = re.compile(
    r"\b(file|submit|apply|appeal|notify|notice|complaint|redressal|within \d+ days|"
    r"written|portal|register|approach|escalate|form|documents|proof|receipt|acknowledg)\b",
    re.I,
)


@dataclass
class ProceduralGuidance:
    """Procedural steps strictly grounded in retrieved clauses plus explicit gap notes."""

    steps_found_in_corpus: List[str] = field(default_factory=list)
    documents_mentioned: List[str] = field(default_factory=list)
    requires_external_confirmation: bool = False
    gap_note: str = ""


def extract_procedural_guidance(clauses: List[RetrievedClause]) -> ProceduralGuidance:
    """Identify documented procedural hints and document requirements from retrieved clauses."""
    if not clauses:
        return ProceduralGuidance(
            requires_external_confirmation=True,
            gap_note="No source clauses retrieved to verify procedural timelines or filing steps.",
        )

    steps: List[str] = []
    docs_set: List[str] = []
    doc_keywords = (
        "receipt", "invoice", "bill", "agreement", "lease", "contract", "notice",
        "application", "id card", "identity", "certificate", "medical certificate",
        "acknowledgement", "proof", "complaint", "bank statement",
    )

    for clause in clauses:
        sentences = re.split(r"(?<=[.!?])\s+", clause.text)
        for sent in sentences:
            cleaned = sent.strip()
            if len(cleaned) < 20:
                continue
            if _PROCEDURE_HINT_RE.search(cleaned) and cleaned not in steps:
                steps.append(f"{cleaned} [{clause.filename}, {clause.section_clause}, p.{clause.page_number}]")
            lower_sent = cleaned.lower()
            for kw in doc_keywords:
                if kw in lower_sent and kw.title() not in docs_set:
                    docs_set.append(kw.title())

    requires_confirm = len(steps) == 0
    gap_note = ""
    if requires_confirm:
        gap_note = (
            "The retrieved clauses establish the substantive rule, but detailed step-by-step "
            "filing procedures or deadlines are not specified in the retrieved excerpt and require external confirmation."
        )

    return ProceduralGuidance(
        steps_found_in_corpus=steps[:6],
        documents_mentioned=docs_set[:8],
        requires_external_confirmation=requires_confirm,
        gap_note=gap_note,
    )
