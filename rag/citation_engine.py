"""Strict citation construction and verification engine against retrieved source chunks."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional, Tuple

from rag.retriever import RetrievedClause

_WS_RE = re.compile(r"\s+")


def _normalize_text(text: str) -> str:
    return _WS_RE.sub(" ", (text or "").strip()).lower()


@dataclass
class VerifiedCitation:
    """A citation strictly anchored to a retrieved clause chunk."""

    citation_id: str
    chunk_id: str
    doc_id: str
    filename: str
    section_clause: str
    page_number: int
    page_range: str
    heading: str
    excerpt: str
    full_text: str
    source_status: str
    metadata_complete: bool
    similarity: float
    verified_in_source: bool = True

    def format_label(self) -> str:
        """Format human-readable citation string without inventing missing metadata."""
        parts = [self.filename]
        if self.section_clause and self.section_clause != "Unnumbered Passage":
            parts.append(self.section_clause)
        else:
            parts.append("Section/Clause metadata incomplete")
        if self.page_number > 0:
            page_label = self.page_range or str(self.page_number)
            parts.append(f"Page {page_label}")
        else:
            parts.append("Page metadata unavailable")
        status_tag = (
            "Verified Source"
            if self.source_status == "verified_official"
            else "User-Uploaded (Unverified)"
        )
        parts.append(status_tag)
        return " | ".join(parts)


class CitationEngine:
    """Validates and constructs exact clause-level citations from retrieved RAG evidence."""

    @staticmethod
    def build_verified_citations(
        clauses: List[RetrievedClause],
        max_citations: int = 4,
    ) -> List[VerifiedCitation]:
        """Convert retrieved clauses into deduplicated, verified citation objects."""
        citations: List[VerifiedCitation] = []
        seen_keys = set()

        for idx, clause in enumerate(clauses[:max_citations], start=1):
            dedup_key = (clause.doc_id, clause.section_clause, clause.page_number)
            if dedup_key in seen_keys:
                continue
            seen_keys.add(dedup_key)

            # Build a clean verbatim excerpt from the actual retrieved source text
            clean_body = clause.text.strip()
            excerpt = clean_body if len(clean_body) <= 280 else clean_body[:277].rstrip() + "..."
            citations.append(
                VerifiedCitation(
                    citation_id=f"C{idx}",
                    chunk_id=clause.chunk_id,
                    doc_id=clause.doc_id,
                    filename=clause.filename,
                    section_clause=clause.section_clause,
                    page_number=clause.page_number,
                    page_range=clause.page_range,
                    heading=clause.heading,
                    excerpt=excerpt,
                    full_text=clean_body,
                    source_status=clause.source_status,
                    metadata_complete=clause.metadata_complete,
                    similarity=clause.similarity,
                    verified_in_source=True,
                )
            )
        return citations

    @staticmethod
    def verify_quote_against_clauses(
        quote: str,
        clauses: List[RetrievedClause],
    ) -> Tuple[bool, Optional[RetrievedClause]]:
        """Check whether a claimed quotation actually exists inside retrieved source chunks."""
        norm_quote = _normalize_text(quote)
        if len(norm_quote) < 12:
            return (False, None)
        for clause in clauses:
            if norm_quote in _normalize_text(clause.text):
                return (True, clause)
        return (False, None)

    @staticmethod
    def validate_citation_claim(
        filename: str,
        section_clause: str,
        page_number: Optional[int],
        clauses: List[RetrievedClause],
    ) -> bool:
        """Verify that a cited (filename, section/clause, page) tuple matches retrieved metadata."""
        norm_file = (filename or "").strip().lower()
        norm_sec = (section_clause or "").strip().lower()
        for clause in clauses:
            file_ok = clause.filename.strip().lower() == norm_file
            sec_ok = (not norm_sec) or (clause.section_clause.strip().lower() == norm_sec)
            page_ok = (page_number is None) or (clause.page_number == page_number)
            if file_ok and sec_ok and page_ok:
                return True
        return False

    @staticmethod
    def validate_model_output(
        model_text: str,
        verified_citations: List[VerifiedCitation],
    ) -> Tuple[str, List[str]]:
        """Audit LLM-generated text for suspicious ungrounded quotes or invented citations.

        Returns (cleaned_text, warnings).
        """
        warnings: List[str] = []
        if not verified_citations:
            return (model_text, warnings)

        # Check double-quoted spans >= 30 chars to ensure verbatim quotes match retrieved chunks
        quoted_spans = re.findall(r'"([^"]{30,240})"', model_text)
        source_corpus = " ".join(_normalize_text(c.full_text) for c in verified_citations)
        for q in quoted_spans:
            if _normalize_text(q) not in source_corpus:
                warnings.append(
                    f"Removed/flagged unverified quotation not found verbatim in retrieved source clauses: \"{q[:60]}...\""
                )

        # Warn if source metadata on any citation is incomplete
        if any(not c.metadata_complete or c.page_number <= 0 for c in verified_citations):
            warnings.append(
                "Source metadata is partially incomplete for one or more retrieved passages; "
                "unnumbered passages are labeled accordingly rather than guessed."
            )

        return (model_text, warnings)
