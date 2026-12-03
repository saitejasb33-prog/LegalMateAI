"""Document ingestion lifecycle manager: upload, index, re-index, inspect, and delete."""

from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from config.settings import (
    CLAUSES_INDEX_PATH,
    DOCUMENTS_REGISTRY_PATH,
    LEGAL_CATEGORIES,
    RAW_DOCS_DIR,
)
from rag.clause_chunker import ClauseChunk, LegalClauseChunker
from rag.embeddings import EmbeddingService
from rag.pdf_processor import PDFProcessingError, extract_pdf, validate_pdf_bytes
from rag.vector_store import VectorStore


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class DocumentRecord:
    """Metadata record for an ingested or attempted legal PDF document."""

    doc_id: str
    filename: str
    category: str
    file_path: str
    source_status: str  # "verified_official" | "unverified_user_upload"
    status: str  # "indexed" | "error"
    page_count: int
    clause_count: int
    file_hash: str
    ingested_at: str
    verification_note: str = ""
    error_message: str = ""

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "DocumentRecord":
        return cls(**data)


class DocumentManager:
    """Coordinates PDF storage, clause chunking, index persistence, and ChromaDB sync."""

    def __init__(
        self,
        raw_docs_dir: Path = RAW_DOCS_DIR,
        registry_path: Path = DOCUMENTS_REGISTRY_PATH,
        clauses_index_path: Path = CLAUSES_INDEX_PATH,
        vector_store: Optional[VectorStore] = None,
        embedding_service: Optional[EmbeddingService] = None,
        chunker: Optional[LegalClauseChunker] = None,
        owner_id: str = "system",
    ) -> None:
        self.raw_docs_dir = Path(raw_docs_dir)
        self.registry_path = Path(registry_path)
        self.clauses_index_path = Path(clauses_index_path)
        self.raw_docs_dir.mkdir(parents=True, exist_ok=True)
        self.registry_path.parent.mkdir(parents=True, exist_ok=True)
        self.clauses_index_path.parent.mkdir(parents=True, exist_ok=True)

        self.vector_store = vector_store or VectorStore()
        self.embedding_service = embedding_service or EmbeddingService()
        self.chunker = chunker or LegalClauseChunker()
        self.owner_id = owner_id or "system"

    def _load_registry(self) -> Dict[str, DocumentRecord]:
        if not self.registry_path.exists():
            return {}
        try:
            raw = json.loads(self.registry_path.read_text(encoding="utf-8"))
            return {k: DocumentRecord.from_dict(v) for k, v in raw.items()}
        except (json.JSONDecodeError, OSError, TypeError):
            return {}

    def _save_registry(self, reg: Dict[str, DocumentRecord]) -> None:
        payload = {k: v.to_dict() for k, v in reg.items()}
        self.registry_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    def _load_clauses_index(self) -> Dict[str, List[dict]]:
        if not self.clauses_index_path.exists():
            return {}
        try:
            return json.loads(self.clauses_index_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}

    def _save_clauses_index(self, idx: Dict[str, List[dict]]) -> None:
        self.clauses_index_path.write_text(json.dumps(idx, indent=2, ensure_ascii=False), encoding="utf-8")

    @staticmethod
    def _sanitize_filename(filename: str) -> str:
        base = Path(filename).name
        safe = "".join(ch if ch.isalnum() or ch in ("-", "_", ".", " ") else "_" for ch in base).strip()
        if not safe.lower().endswith(".pdf"):
            safe = f"{safe}.pdf"
        return safe

    def list_documents(self, category: Optional[str] = None) -> List[DocumentRecord]:
        """Return registered documents, optionally filtered by category."""
        reg = self._load_registry()
        docs = list(reg.values())
        if category:
            docs = [d for d in docs if d.category == category]
        docs.sort(key=lambda d: d.ingested_at, reverse=True)
        return docs

    def get_document(self, doc_id: str) -> Optional[DocumentRecord]:
        return self._load_registry().get(doc_id)

    def get_document_clauses(self, doc_id: str) -> List[ClauseChunk]:
        """Return extracted clauses for inspection from clauses_index.json."""
        idx = self._load_clauses_index()
        items = idx.get(doc_id, [])
        return [ClauseChunk(**item) for item in items]

    def get_category_summary(self) -> Dict[str, Dict[str, int]]:
        """Summarize indexed document and clause counts across all 4 categories."""
        docs = self.list_documents()
        summary: Dict[str, Dict[str, int]] = {}
        for cat in LEGAL_CATEGORIES:
            cat_docs = [d for d in docs if d.category == cat and d.status == "indexed"]
            verified_docs = [d for d in cat_docs if d.source_status == "verified_official"]
            summary[cat] = {
                "documents": len(cat_docs),
                "verified_documents": len(verified_docs),
                "unverified_documents": len(cat_docs) - len(verified_docs),
                "clauses": sum(d.clause_count for d in cat_docs),
            }
        return summary

    def ingest_uploaded_bytes(
        self,
        data: bytes,
        filename: str,
        category: str,
        is_verified: bool = False,
        verification_note: str = "",
        max_mb: int = 25,
    ) -> DocumentRecord:
        """Validate, save, parse, chunk, embed, and index an uploaded PDF."""
        if category not in LEGAL_CATEGORIES:
            raise ValueError(f"Unsupported legal category: {category}")

        safe_name = self._sanitize_filename(filename)
        validate_pdf_bytes(data, safe_name, max_mb=max_mb)

        cat_dir = self.raw_docs_dir / category
        cat_dir.mkdir(parents=True, exist_ok=True)
        target_path = cat_dir / safe_name
        if target_path.exists():
            stem = target_path.stem
            target_path = cat_dir / f"{stem}_{uuid.uuid4().hex[:6]}.pdf"
        target_path.write_bytes(data)

        source_status = "verified_official" if is_verified else "unverified_user_upload"
        try:
            return self.ingest_file(
                file_path=target_path,
                category=category,
                source_status=source_status,
                verification_note=verification_note,
                max_mb=max_mb,
            )
        except Exception:
            if target_path.exists():
                target_path.unlink(missing_ok=True)
            raise

    def ingest_file(
        self,
        file_path: Path,
        category: str,
        source_status: str = "unverified_user_upload",
        verification_note: str = "",
        doc_id: Optional[str] = None,
        max_mb: int = 25,
    ) -> DocumentRecord:
        """Extract, chunk, embed, and store a local PDF file into ChromaDB."""
        if category not in LEGAL_CATEGORIES:
            raise ValueError(f"Unsupported legal category: {category}")

        path = Path(file_path)
        assigned_id = doc_id or f"doc_{uuid.uuid4().hex[:10]}"
        timestamp = _utc_now_iso()

        try:
            extracted = extract_pdf(path, max_mb=max_mb)
            chunks = self.chunker.chunk_document(
                extracted=extracted,
                doc_id=assigned_id,
                category=category,
                source_status=source_status,
                ingested_at=timestamp,
            )
            if not chunks:
                raise PDFProcessingError("No indexable clauses could be extracted from the PDF.")

            embeddings = self.embedding_service.embed_documents([c.text for c in chunks])
            # Synchronize: remove any old vectors for this doc_id before adding new ones
            self.vector_store.delete_document(assigned_id)
            self.vector_store.add_chunks(chunks, embeddings, owner_id=self.owner_id)

            record = DocumentRecord(
                doc_id=assigned_id,
                filename=extracted.filename,
                category=category,
                file_path=str(path),
                source_status=source_status,
                status="indexed",
                page_count=extracted.page_count,
                clause_count=len(chunks),
                file_hash=extracted.file_hash,
                ingested_at=timestamp,
                verification_note=verification_note.strip(),
                error_message="",
            )

            reg = self._load_registry()
            reg[assigned_id] = record
            self._save_registry(reg)

            clauses_idx = self._load_clauses_index()
            clauses_idx[assigned_id] = [asdict(c) for c in chunks]
            self._save_clauses_index(clauses_idx)
            return record
        except Exception as exc:
            raise PDFProcessingError(str(exc)) from exc

    def reindex_document(self, doc_id: str, max_mb: int = 25) -> DocumentRecord:
        """Re-extract and re-index an existing registered document without leaving stale vectors."""
        record = self.get_document(doc_id)
        if record is None:
            raise ValueError(f"Document '{doc_id}' not found.")
        path = Path(record.file_path)
        if not path.exists():
            raise FileNotFoundError(f"Source PDF no longer exists on disk: {path}")
        return self.ingest_file(
            file_path=path,
            category=record.category,
            source_status=record.source_status,
            verification_note=record.verification_note,
            doc_id=record.doc_id,
            max_mb=max_mb,
        )

    def update_verification_status(
        self,
        doc_id: str,
        is_verified: bool,
        verification_note: str = "",
    ) -> DocumentRecord:
        """Update whether a document has been verified as official/current and re-sync metadata."""
        record = self.get_document(doc_id)
        if record is None:
            raise ValueError(f"Document '{doc_id}' not found.")
        record.source_status = "verified_official" if is_verified else "unverified_user_upload"
        record.verification_note = verification_note.strip()
        reg = self._load_registry()
        reg[doc_id] = record
        self._save_registry(reg)
        # Re-index vectors so Chroma metadata reflects updated source_status
        return self.reindex_document(doc_id)

    def delete_document(self, doc_id: str, delete_file: bool = True) -> bool:
        """Remove document vectors, clause index entries, registry entry, and optionally raw PDF."""
        reg = self._load_registry()
        record = reg.get(doc_id)
        self.vector_store.delete_document(doc_id)

        clauses_idx = self._load_clauses_index()
        if doc_id in clauses_idx:
            del clauses_idx[doc_id]
            self._save_clauses_index(clauses_idx)

        if record is None:
            return False

        if delete_file and record.file_path:
            Path(record.file_path).unlink(missing_ok=True)

        del reg[doc_id]
        self._save_registry(reg)
        return True
