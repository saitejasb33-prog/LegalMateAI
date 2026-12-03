"""ChromaDB persistent vector store with metadata filtering and synchronized lifecycle ops."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

import chromadb
from chromadb.config import Settings as ChromaSettings

from config.settings import CHROMA_DIR
from rag.clause_chunker import ClauseChunk


class VectorStore:
    """Manages persistent ChromaDB storage for legal clause chunks."""

    COLLECTION_NAME = "legalmate_clauses"

    def __init__(self, persist_dir: Path = CHROMA_DIR) -> None:
        self.persist_dir = Path(persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(
            path=str(self.persist_dir),
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self._collection = self._client.get_or_create_collection(
            name=self.COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )

    def add_chunks(
        self,
        chunks: List[ClauseChunk],
        embeddings: List[List[float]],
        owner_id: str = "system",
    ) -> int:
        """Insert or upsert clause chunks and their embeddings into ChromaDB."""
        if not chunks:
            return 0
        if len(chunks) != len(embeddings):
            raise ValueError("Chunks count must match embeddings count.")

        ids = [c.chunk_id for c in chunks]
        documents = [c.text for c in chunks]
        metadatas: List[Dict[str, Any]] = [
            {
                "doc_id": c.doc_id,
                "owner_id": owner_id or "system",
                "filename": c.filename,
                "category": c.category,
                "chunk_index": int(c.chunk_index),
                "page_number": int(c.page_number),
                "page_range": c.page_range,
                "section_clause": c.section_clause,
                "heading": c.heading,
                "source_status": c.source_status,
                "metadata_complete": bool(c.metadata_complete),
                "ingested_at": c.ingested_at,
            }
            for c in chunks
        ]
        self._collection.upsert(
            ids=ids,
            documents=documents,
            embeddings=embeddings,
            metadatas=metadatas,
        )
        return len(chunks)

    def delete_document(self, doc_id: str) -> int:
        """Delete all vector records belonging to doc_id so no stale chunks remain."""
        existing = self._collection.get(where={"doc_id": doc_id}, include=[])
        ids = existing.get("ids") or []
        if ids:
            self._collection.delete(ids=ids)
        return len(ids)

    @staticmethod
    def _build_where_filter(
        category: Optional[str] = None,
        doc_id: Optional[str] = None,
        owner_id: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        clauses: List[Dict[str, Any]] = []
        if category:
            clauses.append({"category": category})
        if doc_id:
            clauses.append({"doc_id": doc_id})
        if owner_id:
            clauses.append({"owner_id": {"$in": [owner_id, "system"]}})
        if not clauses:
            return None
        if len(clauses) == 1:
            return clauses[0]
        return {"$and": clauses}

    def query(
        self,
        query_embedding: List[float],
        top_k: int = 5,
        category: Optional[str] = None,
        doc_id: Optional[str] = None,
        owner_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Query top_k nearest chunks with optional category/doc_id/owner_id metadata filters."""
        where_filter = self._build_where_filter(category=category, doc_id=doc_id, owner_id=owner_id)

        # Guard against querying more results than currently stored in the filter
        matching = self._collection.get(where=where_filter, include=[]) if where_filter else self._collection.get(include=[])
        available_count = len(matching.get("ids") or [])
        if available_count == 0:
            return []

        n_results = min(max(1, top_k), available_count)
        results = self._collection.query(
            query_embeddings=[query_embedding],
            n_results=n_results,
            where=where_filter,
            include=["documents", "metadatas", "distances"],
        )

        docs = (results.get("documents") or [[]])[0]
        metas = (results.get("metadatas") or [[]])[0]
        dists = (results.get("distances") or [[]])[0]
        ids = (results.get("ids") or [[]])[0]

        hits: List[Dict[str, Any]] = []
        for chunk_id, doc_text, meta, dist in zip(ids, docs, metas, dists):
            # Chroma cosine distance = 1 - cosine_similarity
            similarity = max(0.0, min(1.0, 1.0 - float(dist)))
            hits.append(
                {
                    "chunk_id": chunk_id,
                    "text": doc_text,
                    "metadata": meta or {},
                    "distance": float(dist),
                    "similarity": similarity,
                }
            )
        hits.sort(key=lambda h: h["similarity"], reverse=True)
        return hits

    def count(
        self,
        category: Optional[str] = None,
        owner_id: Optional[str] = None,
    ) -> int:
        """Return total indexed chunk count, optionally filtered by category/owner_id."""
        where_filter = self._build_where_filter(category=category, owner_id=owner_id)
        if where_filter:
            res = self._collection.get(where=where_filter, include=[])
            return len(res.get("ids") or [])
        return self._collection.count()

    def clear_all(self) -> None:
        """Reset the vector collection completely."""
        self._client.delete_collection(self.COLLECTION_NAME)
        self._collection = self._client.get_or_create_collection(
            name=self.COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )
