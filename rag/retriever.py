"""Semantic clause retriever with configurable confidence threshold and empty-corpus checks."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional

from rag.embeddings import EmbeddingService
from rag.vector_store import VectorStore


@dataclass
class RetrievedClause:
    """Single retrieved legal clause with similarity score and source provenance."""

    chunk_id: str
    doc_id: str
    filename: str
    category: str
    page_number: int
    page_range: str
    section_clause: str
    heading: str
    text: str
    source_status: str
    metadata_complete: bool
    similarity: float


@dataclass
class RetrievalResult:
    """Outcome of querying the legal corpus for a given category and user question."""

    category: str
    clauses: List[RetrievedClause] = field(default_factory=list)
    best_similarity: float = 0.0
    corpus_empty: bool = False
    sufficient_evidence: bool = False
    status_message: str = ""


class LegalRetriever:
    """Retrieves relevant legal clauses from ChromaDB with threshold enforcement."""

    def __init__(
        self,
        vector_store: Optional[VectorStore] = None,
        embedding_service: Optional[EmbeddingService] = None,
        similarity_threshold: float = 0.32,
        top_k: int = 5,
    ) -> None:
        self.vector_store = vector_store or VectorStore()
        self.embedding_service = embedding_service or EmbeddingService()
        self.similarity_threshold = similarity_threshold
        self.top_k = top_k

    def retrieve(
        self,
        query: str,
        category: Optional[str] = None,
        top_k: Optional[int] = None,
        similarity_threshold: Optional[float] = None,
        doc_id: Optional[str] = None,
        owner_id: Optional[str] = None,
    ) -> RetrievalResult:
        """Retrieve clauses matching query in the target category and evaluate evidence sufficiency."""
        target_cat = category or "all"
        threshold = self.similarity_threshold if similarity_threshold is None else similarity_threshold
        limit = self.top_k if top_k is None else top_k

        total_in_scope = self.vector_store.count(category=category, owner_id=owner_id)
        if total_in_scope == 0:
            return RetrievalResult(
                category=target_cat,
                clauses=[],
                best_similarity=0.0,
                corpus_empty=True,
                sufficient_evidence=False,
                status_message=(
                    f"No indexed documents are available in the '{target_cat}' corpus yet. "
                    "Please upload and verify a relevant legal/policy PDF in the Document Library."
                ),
            )

        query_vec = self.embedding_service.embed_query(query)
        raw_hits = self.vector_store.query(
            query_embedding=query_vec,
            top_k=limit,
            category=category,
            doc_id=doc_id,
            owner_id=owner_id,
        )

        if not raw_hits:
            return RetrievalResult(
                category=target_cat,
                clauses=[],
                best_similarity=0.0,
                corpus_empty=False,
                sufficient_evidence=False,
                status_message="No matching clauses were returned by the vector store.",
            )

        best_score = raw_hits[0]["similarity"]
        accepted: List[RetrievedClause] = []
        for hit in raw_hits:
            if hit["similarity"] >= threshold:
                meta = hit["metadata"]
                accepted.append(
                    RetrievedClause(
                        chunk_id=hit["chunk_id"],
                        doc_id=str(meta.get("doc_id", "")),
                        filename=str(meta.get("filename", "Unknown Document")),
                        category=str(meta.get("category", target_cat)),
                        page_number=int(meta.get("page_number", 0)),
                        page_range=str(meta.get("page_range", "")),
                        section_clause=str(meta.get("section_clause", "Unnumbered Passage")),
                        heading=str(meta.get("heading", "")),
                        text=hit["text"],
                        source_status=str(meta.get("source_status", "unverified_user_upload")),
                        metadata_complete=bool(meta.get("metadata_complete", False)),
                        similarity=float(hit["similarity"]),
                    )
                )

        if not accepted:
            return RetrievalResult(
                category=target_cat,
                clauses=[],
                best_similarity=best_score,
                corpus_empty=False,
                sufficient_evidence=False,
                status_message=(
                    f"Retrieved passages scored below the confidence threshold "
                    f"({best_score:.2f} < {threshold:.2f}). The available corpus cannot verify this answer."
                ),
            )

        return RetrievalResult(
            category=target_cat,
            clauses=accepted,
            best_similarity=best_score,
            corpus_empty=False,
            sufficient_evidence=True,
            status_message=f"Verified {len(accepted)} relevant clause(s) from corpus.",
        )
