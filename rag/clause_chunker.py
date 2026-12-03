"""Structure-aware legal clause and subclause chunker."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional, Tuple

from langchain_text_splitters import RecursiveCharacterTextSplitter

from rag.pdf_processor import ExtractedPDF

# Patterns identifying explicit legal structure boundaries
_CHAPTER_PART_RE = re.compile(
    r"^(CHAPTER|PART|SCHEDULE|ANNEXURE|APPENDIX)\s+([IVXLC\d]+|[A-Z])\b(.*)$",
    re.IGNORECASE,
)
_NAMED_CLAUSE_RE = re.compile(
    r"^(Section|Sec\.?|Clause|Article|Art\.?|Rule|Regulation|Reg\.?|Para\.?|Paragraph)\s+"
    r"(\d+[A-Za-z]?(?:\(\d+[A-Za-z]?\))*(?:\([a-z]+\))*|[IVXLC]+)\b[.:—\-–\s]*(.*)$",
    re.IGNORECASE,
)
_NUMBERED_CLAUSE_RE = re.compile(
    r"^(\d+(?:\.\d+){0,3}(?:\([a-z0-9]+\))?)\s*[.):\-–]\s+([A-Z\"'\(\[].{3,})$"
)
_INLINE_SECTION_HEAD_RE = re.compile(
    r"^(\d+[A-Za-z]?)\.\s+([A-Z][A-Za-z0-9\s,;:'\"\-\(\)/]{2,90})(?:\.—|\.\-|\.$|:)"
)


@dataclass
class ClauseChunk:
    """Single retrievable clause-level chunk with verified provenance metadata."""

    chunk_id: str
    doc_id: str
    filename: str
    category: str
    chunk_index: int
    page_number: int
    page_range: str
    section_clause: str
    heading: str
    text: str
    source_status: str
    metadata_complete: bool
    ingested_at: str


def _detect_boundary(line: str) -> Optional[Tuple[str, str, str]]:
    """Detect if a line starts a new legal heading/section/clause.

    Returns (kind, identifier, title_or_rest) or None.
    """
    stripped = line.strip()
    if not stripped or len(stripped) > 220:
        return None

    m = _CHAPTER_PART_RE.match(stripped)
    if m:
        label = f"{m.group(1).title()} {m.group(2).upper()}"
        title = m.group(3).strip(" :.-—–")
        return ("heading", label, title)

    m = _NAMED_CLAUSE_RE.match(stripped)
    if m:
        kind = m.group(1).rstrip(".").title()
        if kind.lower() == "sec":
            kind = "Section"
        elif kind.lower() == "art":
            kind = "Article"
        elif kind.lower() == "reg":
            kind = "Regulation"
        elif kind.lower() == "para":
            kind = "Paragraph"
        ident = f"{kind} {m.group(2)}"
        rest = m.group(3).strip()
        return ("clause", ident, rest)

    m = _INLINE_SECTION_HEAD_RE.match(stripped)
    if m:
        ident = f"Section {m.group(1)}"
        heading = m.group(2).strip()
        return ("clause", ident, heading)

    m = _NUMBERED_CLAUSE_RE.match(stripped)
    if m:
        num = m.group(1)
        rest = m.group(2).strip()
        # Avoid false positives on years like "2024. ..."
        if num.isdigit() and int(num) > 1900:
            return None
        ident = f"Clause {num}"
        return ("clause", ident, rest)

    return None


class LegalClauseChunker:
    """Splits extracted PDF pages along clause/section boundaries without arbitrary mid-clause cuts."""

    def __init__(self, max_chunk_chars: int = 1600, sub_overlap_chars: int = 160) -> None:
        self.max_chunk_chars = max_chunk_chars
        self._fallback_splitter = RecursiveCharacterTextSplitter(
            chunk_size=max_chunk_chars,
            chunk_overlap=sub_overlap_chars,
            separators=["\n\n", "\n", ". ", "; ", " "],
        )

    def chunk_document(
        self,
        extracted: ExtractedPDF,
        doc_id: str,
        category: str,
        source_status: str,
        ingested_at: str,
    ) -> List[ClauseChunk]:
        """Convert ExtractedPDF into clause-level chunks with exact page and section metadata."""
        raw_blocks: List[dict] = []
        current_heading = ""
        current_clause = ""
        current_lines: List[str] = []
        current_pages: List[int] = []
        current_has_explicit_clause = False

        def flush_block() -> None:
            nonlocal current_lines, current_pages, current_clause, current_has_explicit_clause
            body = "\n".join(current_lines).strip()
            if body and len(body) >= 25:
                unique_pages = sorted(set(current_pages))
                start_p = unique_pages[0]
                end_p = unique_pages[-1]
                page_range = f"{start_p}" if start_p == end_p else f"{start_p}-{end_p}"
                raw_blocks.append(
                    {
                        "section_clause": current_clause or "Unnumbered Passage",
                        "heading": current_heading,
                        "page_number": start_p,
                        "page_range": page_range,
                        "text": body,
                        "metadata_complete": current_has_explicit_clause,
                    }
                )
            current_lines = []
            current_pages = []

        for page in extracted.pages:
            for line in page.text.splitlines():
                stripped = line.strip()
                if not stripped:
                    if current_lines:
                        current_lines.append("")
                    continue

                boundary = _detect_boundary(stripped)
                if boundary:
                    kind, ident, rest = boundary
                    if kind == "heading":
                        flush_block()
                        current_heading = f"{ident}: {rest}".strip(": ")
                        current_clause = ""
                        current_has_explicit_clause = False
                        current_lines.append(stripped)
                        current_pages.append(page.page_number)
                    else:
                        flush_block()
                        current_clause = ident
                        current_has_explicit_clause = True
                        if rest and len(rest) <= 100 and rest.endswith((".", ":")):
                            current_heading = rest.rstrip(".:")
                        current_lines.append(stripped)
                        current_pages.append(page.page_number)
                else:
                    if not current_pages:
                        current_pages.append(page.page_number)
                    elif current_pages[-1] != page.page_number:
                        current_pages.append(page.page_number)
                    current_lines.append(stripped)

        flush_block()

        # If the document had no explicit clause structure, fall back gracefully per page/paragraph
        if not raw_blocks:
            for page in extracted.pages:
                parts = self._fallback_splitter.split_text(page.text)
                for idx, part in enumerate(parts, start=1):
                    raw_blocks.append(
                        {
                            "section_clause": f"Page {page.page_number} Segment {idx}",
                            "heading": "",
                            "page_number": page.page_number,
                            "page_range": str(page.page_number),
                            "text": part.strip(),
                            "metadata_complete": False,
                        }
                    )

        # Sub-split only oversized single clauses while keeping parent clause metadata intact
        final_chunks: List[ClauseChunk] = []
        chunk_counter = 0
        for block in raw_blocks:
            text = block["text"]
            if len(text) <= self.max_chunk_chars:
                subparts = [text]
            else:
                subparts = self._fallback_splitter.split_text(text)

            total_sub = len(subparts)
            for sub_idx, subpart in enumerate(subparts, start=1):
                clause_label = block["section_clause"]
                if total_sub > 1:
                    clause_label = f"{clause_label} (Part {sub_idx}/{total_sub})"
                final_chunks.append(
                    ClauseChunk(
                        chunk_id=f"{doc_id}_c{chunk_counter:04d}",
                        doc_id=doc_id,
                        filename=extracted.filename,
                        category=category,
                        chunk_index=chunk_counter,
                        page_number=block["page_number"],
                        page_range=block["page_range"],
                        section_clause=clause_label,
                        heading=block["heading"],
                        text=subpart.strip(),
                        source_status=source_status,
                        metadata_complete=block["metadata_complete"],
                        ingested_at=ingested_at,
                    )
                )
                chunk_counter += 1

        return final_chunks
