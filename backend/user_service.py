"""Per-user scoped workspace factory reusing existing AI, RAG, memory, and settings modules."""

from __future__ import annotations

import hashlib
import logging
import shutil
from pathlib import Path
from typing import Dict, List, Optional

from backend.auth_service import AuthService, UserProfile
from backend.chat_engine import ChatEngine
from backend.conversation_memory import ConversationMemoryManager
from config.settings import (
    CLAUSES_INDEX_PATH,
    DEFAULT_CORPUS_DIR,
    DOCUMENTS_REGISTRY_PATH,
    LEGAL_CATEGORIES,
    RAW_DOCS_DIR,
    SettingsManager,
    USERS_DATA_DIR,
)
from rag.document_loader import DocumentManager, DocumentRecord
from rag.embeddings import EmbeddingService
from rag.vector_store import VectorStore

LOGGER = logging.getLogger(__name__)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


class UserWorkspaceManager:
    """Provides strictly isolated per-user workspaces plus shared system default legal corpora."""

    def __init__(
        self,
        auth_service: Optional[AuthService] = None,
        settings_manager: Optional[SettingsManager] = None,
        system_raw_docs_dir: Optional[Path] = None,
        system_registry_path: Optional[Path] = None,
        system_clauses_index_path: Optional[Path] = None,
    ) -> None:
        self.settings_manager = settings_manager or SettingsManager()
        self.auth_service = auth_service or AuthService(settings_manager=self.settings_manager)
        settings = self.settings_manager.load_settings()
        self.embedding_service = EmbeddingService(
            model_name=settings.embedding_model,
            ollama_base_url=settings.ollama_base_url,
        )
        self.vector_store = VectorStore()
        self._engines: Dict[str, ChatEngine] = {}

        isolated_base = (
            Path(self.auth_service.users_dir).parent
            if Path(self.auth_service.users_dir) != USERS_DATA_DIR
            else None
        )
        self.system_raw_docs_dir = (
            Path(system_raw_docs_dir)
            if system_raw_docs_dir is not None
            else (isolated_base / "raw_docs" if isolated_base is not None else RAW_DOCS_DIR)
        )
        self.system_registry_path = (
            Path(system_registry_path)
            if system_registry_path is not None
            else (
                isolated_base / "processed" / "documents_registry.json"
                if isolated_base is not None
                else DOCUMENTS_REGISTRY_PATH
            )
        )
        self.system_clauses_index_path = (
            Path(system_clauses_index_path)
            if system_clauses_index_path is not None
            else (
                isolated_base / "processed" / "clauses_index.json"
                if isolated_base is not None
                else CLAUSES_INDEX_PATH
            )
        )

    def get_memory_manager(self, user_id: str) -> ConversationMemoryManager:
        user_dir = self.auth_service.ensure_user_workspace(user_id)
        return ConversationMemoryManager(base_dir=user_dir / "conversations")

    def get_document_manager(self, user_id: str) -> DocumentManager:
        user_dir = self.auth_service.ensure_user_workspace(user_id)
        return DocumentManager(
            raw_docs_dir=user_dir / "raw_docs",
            registry_path=user_dir / "processed" / "documents_registry.json",
            clauses_index_path=user_dir / "processed" / "clauses_index.json",
            vector_store=self.vector_store,
            embedding_service=self.embedding_service,
            owner_id=user_id,
        )

    def get_system_document_manager(self) -> DocumentManager:
        """Return the shared read-only default corpus manager (owner_id='system')."""
        return DocumentManager(
            raw_docs_dir=self.system_raw_docs_dir,
            registry_path=self.system_registry_path,
            clauses_index_path=self.system_clauses_index_path,
            vector_store=self.vector_store,
            embedding_service=self.embedding_service,
            owner_id="system",
        )

    def _seed_bundled_default_corpus(self) -> None:
        """Copy bundled official PDFs into system_raw_docs_dir when a fresh volume is mounted."""
        if self.system_raw_docs_dir != RAW_DOCS_DIR or not DEFAULT_CORPUS_DIR.exists():
            return
        self.system_raw_docs_dir.mkdir(parents=True, exist_ok=True)
        for category in LEGAL_CATEGORIES:
            src_dir = DEFAULT_CORPUS_DIR / category
            dst_dir = self.system_raw_docs_dir / category
            dst_dir.mkdir(parents=True, exist_ok=True)
            if not src_dir.exists():
                continue
            for src_pdf in sorted(src_dir.glob("*.pdf")):
                dst_pdf = dst_dir / src_pdf.name
                if not dst_pdf.exists():
                    shutil.copy2(src_pdf, dst_pdf)

    def sync_system_corpus(self, max_mb: Optional[int] = None) -> Dict[str, int]:
        """Index any new/changed PDFs found under system_raw_docs_dir/<category>/ into owner_id='system'."""
        stats = {"indexed": 0, "skipped": 0, "removed": 0, "errors": 0}
        self._seed_bundled_default_corpus()
        if not self.system_raw_docs_dir.exists():
            return stats

        settings = self.settings_manager.load_settings()
        limit_mb = max(settings.max_upload_mb if max_mb is None else max_mb, 50)
        sys_dm = self.get_system_document_manager()
        existing_docs = sys_dm.list_documents()

        # Index map by (category, filename) so renaming or moving a file is detected cleanly.
        existing_by_key = {(d.category, d.filename): d for d in existing_docs}
        seen_keys = set()

        for category, meta in LEGAL_CATEGORIES.items():
            cat_dir = self.system_raw_docs_dir / category
            if not cat_dir.exists():
                continue
            for pdf_path in sorted(cat_dir.glob("*.pdf")):
                key = (category, pdf_path.name)
                seen_keys.add(key)
                existing = existing_by_key.get(key)
                try:
                    file_hash = _sha256_file(pdf_path)
                    already_vectorized = (
                        existing is not None
                        and existing.status == "indexed"
                        and existing.file_hash == file_hash
                        and self.vector_store.count(category=category, owner_id="system") > 0
                    )
                    if already_vectorized:
                        stats["skipped"] += 1
                        continue
                    sys_dm.ingest_file(
                        file_path=pdf_path,
                        category=category,
                        source_status="verified_official",
                        verification_note=(
                            f"Default shared {meta['label']} reference corpus ({pdf_path.name})."
                        ),
                        doc_id=existing.doc_id if existing is not None else None,
                        max_mb=limit_mb,
                    )
                    stats["indexed"] += 1
                except Exception as exc:  # pragma: no cover - defensive boot guard
                    stats["errors"] += 1
                    LOGGER.warning("Failed to ingest system default PDF %s: %s", pdf_path, exc)

        for key, rec in existing_by_key.items():
            if key not in seen_keys:
                sys_dm.delete_document(rec.doc_id, delete_file=False)
                stats["removed"] += 1

        return stats

    @staticmethod
    def serialize_document(record: DocumentRecord, is_system_default: bool) -> dict:
        payload = record.to_dict()
        payload["is_system_default"] = is_system_default
        payload["owner_id"] = "system" if is_system_default else "user"
        return payload

    def list_effective_documents(
        self,
        user_id: Optional[str],
        category: Optional[str] = None,
    ) -> List[dict]:
        """List user-uploaded documents together with shared read-only system default documents."""
        items: List[dict] = []
        if user_id:
            user_docs = self.get_document_manager(user_id).list_documents(category=category)
            items.extend(self.serialize_document(doc, is_system_default=False) for doc in user_docs)

        sys_docs = self.get_system_document_manager().list_documents(category=category)
        items.extend(self.serialize_document(doc, is_system_default=True) for doc in sys_docs)
        return items

    def get_effective_category_summary(self, user_id: Optional[str]) -> Dict[str, Dict[str, int]]:
        """Summarize indexed document and clause counts combining user + shared system default corpora."""
        docs = self.list_effective_documents(user_id=user_id)
        summary: Dict[str, Dict[str, int]] = {}
        for cat in LEGAL_CATEGORIES:
            cat_docs = [d for d in docs if d["category"] == cat and d["status"] == "indexed"]
            verified_docs = [d for d in cat_docs if d["source_status"] == "verified_official"]
            system_docs = [d for d in cat_docs if d["is_system_default"]]
            summary[cat] = {
                "documents": len(cat_docs),
                "verified_documents": len(verified_docs),
                "unverified_documents": len(cat_docs) - len(verified_docs),
                "system_documents": len(system_docs),
                "clauses": sum(int(d["clause_count"]) for d in cat_docs),
            }
        return summary

    def get_chat_engine(self, user_id: str) -> ChatEngine:
        mem = self.get_memory_manager(user_id)
        docs = self.get_document_manager(user_id)
        return ChatEngine(
            settings_manager=self.settings_manager,
            memory_manager=mem,
            document_manager=docs,
            embedding_service=self.embedding_service,
        )

    def get_dashboard_summary(self, user: UserProfile) -> Dict[str, object]:
        """Compute strictly real counts and live provider status for the user's dashboard."""
        mem = self.get_memory_manager(user.id)
        convs = mem.list_conversations()
        indexed_docs = [
            d for d in self.list_effective_documents(user_id=user.id) if d["status"] == "indexed"
        ]
        cat_summary = self.get_effective_category_summary(user_id=user.id)
        prefs = self.auth_service.get_user_preferences(user.id)
        app_settings = self.settings_manager.load_settings()

        return {
            "total_conversations": len(convs),
            "recent_conversations": [
                {
                    "id": c.id,
                    "title": c.title,
                    "category_focus": c.category_focus,
                    "message_count": len(c.messages),
                    "updated_at": c.updated_at,
                    "last_preview": (c.messages[-1].content[:110] + "...")
                    if c.messages and len(c.messages[-1].content) > 110
                    else (c.messages[-1].content if c.messages else "No messages yet"),
                }
                for c in convs[:6]
            ],
            "total_documents": len(indexed_docs),
            "total_clauses": sum(int(d["clause_count"]) for d in indexed_docs),
            "recent_documents": [
                {
                    "doc_id": d["doc_id"],
                    "filename": d["filename"],
                    "category": d["category"],
                    "source_status": d["source_status"],
                    "is_system_default": bool(d["is_system_default"]),
                    "page_count": d["page_count"],
                    "clause_count": d["clause_count"],
                    "ingested_at": d["ingested_at"],
                }
                for d in indexed_docs[:5]
            ],
            "categories": cat_summary,
            "active_provider_mode": prefs.default_provider_mode or app_settings.provider_mode,
        }
