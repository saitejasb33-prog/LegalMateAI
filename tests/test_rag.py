"""End-to-end tests for PDF validation, clause-level chunking, ChromaDB, and RAG retrieval."""

from __future__ import annotations

from pathlib import Path

import pytest
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from rag.clause_chunker import LegalClauseChunker
from rag.document_loader import DocumentManager
from rag.embeddings import EmbeddingService
from rag.pdf_processor import PDFProcessingError, extract_pdf
from rag.retriever import LegalRetriever
from rag.vector_store import VectorStore


def _create_test_pdf(path: Path, pages_lines: list[list[str]]) -> Path:
    c = canvas.Canvas(str(path), pagesize=letter)
    for lines in pages_lines:
        y = 740
        for line in lines:
            c.drawString(60, y, line)
            y -= 18
        c.showPage()
    c.save()
    return path


def test_pdf_validation_rejects_malformed_and_non_pdf(tmp_path: Path) -> None:
    bad_file = tmp_path / "not_a_pdf.txt"
    bad_file.write_text("hello", encoding="utf-8")
    with pytest.raises(PDFProcessingError):
        extract_pdf(bad_file)

    fake_pdf = tmp_path / "corrupt.pdf"
    fake_pdf.write_bytes(b"%PDF-1.4\ncorrupted-garbage-bytes")
    with pytest.raises(PDFProcessingError):
        extract_pdf(fake_pdf)


def test_clause_chunking_preserves_sections_and_pages(tmp_path: Path) -> None:
    pdf_path = _create_test_pdf(
        tmp_path / "sample_consumer_rules.pdf",
        [
            [
                "CHAPTER I: PRELIMINARY",
                "Section 1. Short Title and Scope.",
                "These test consumer provisions govern refund of defective goods purchased from sellers.",
                "Section 2. Right to Refund for Defective Products.",
                "If an online seller supplies a defective product and refuses replacement, the consumer may demand a full refund within 14 days.",
            ],
            [
                "Section 3. Consumer Redressal Forum.",
                "Complaints regarding unfair trade practices may be filed before the District Consumer Disputes Redressal Commission with the purchase receipt.",
            ],
        ],
    )
    extracted = extract_pdf(pdf_path)
    assert extracted.page_count == 2

    chunker = LegalClauseChunker()
    chunks = chunker.chunk_document(
        extracted=extracted,
        doc_id="doc_test1",
        category="consumer_protection",
        source_status="verified_official",
        ingested_at="2026-12-03T00:00:00Z",
    )
    assert len(chunks) >= 3
    sec2 = next(c for c in chunks if "Section 2" in c.section_clause)
    assert sec2.page_number == 1
    assert sec2.metadata_complete is True
    sec3 = next(c for c in chunks if "Section 3" in c.section_clause)
    assert sec3.page_number == 2


def test_document_lifecycle_ingest_retrieve_reindex_delete(tmp_path: Path) -> None:
    pdf_path = _create_test_pdf(
        tmp_path / "tenancy_fixture.pdf",
        [
            [
                "Section 11. Return of Security Deposit.",
                "Upon termination of the tenancy and handover of peaceful possession, the landlord must refund the security deposit within 30 days.",
                "Deductions are permitted only for documented unpaid rent or verified property damage beyond normal wear and tear.",
            ]
        ],
    )

    emb = EmbeddingService()
    vs = VectorStore(persist_dir=tmp_path / "chroma")
    dm = DocumentManager(
        raw_docs_dir=tmp_path / "raw",
        registry_path=tmp_path / "reg.json",
        clauses_index_path=tmp_path / "clauses.json",
        vector_store=vs,
        embedding_service=emb,
    )

    rec = dm.ingest_uploaded_bytes(
        data=pdf_path.read_bytes(),
        filename="tenancy_fixture.pdf",
        category="tenant_rental",
        is_verified=True,
        verification_note="Unit test fixture",
    )
    assert rec.status == "indexed"
    assert rec.clause_count >= 1
    assert vs.count("tenant_rental") == rec.clause_count

    retriever = LegalRetriever(vector_store=vs, embedding_service=emb, similarity_threshold=0.25)
    hit = retriever.retrieve("landlord refuses to return security deposit", category="tenant_rental")
    assert hit.sufficient_evidence is True
    assert hit.clauses[0].filename == "tenancy_fixture.pdf"
    assert "Section 11" in hit.clauses[0].section_clause

    # Empty category check
    empty_hit = retriever.retrieve("refund", category="consumer_protection")
    assert empty_hit.corpus_empty is True
    assert empty_hit.sufficient_evidence is False

    # Low-confidence check
    low_hit = retriever.retrieve("quantum entanglement orbital physics", category="tenant_rental")
    assert low_hit.sufficient_evidence is False

    # Re-index keeps vector counts clean (no duplicates)
    reindexed = dm.reindex_document(rec.doc_id)
    assert vs.count("tenant_rental") == reindexed.clause_count

    # Delete removes all vectors
    assert dm.delete_document(rec.doc_id) is True
    assert vs.count("tenant_rental") == 0
    assert dm.list_documents() == []
