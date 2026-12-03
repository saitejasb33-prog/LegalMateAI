"""Configurable Sentence Transformers (and optional Ollama) embedding service with caching."""

from __future__ import annotations

import threading
from typing import Dict, List

import httpx
from sentence_transformers import SentenceTransformer

from config.settings import DEFAULT_EMBEDDING_MODEL, DEFAULT_OLLAMA_URL

_MODEL_CACHE: Dict[str, SentenceTransformer] = {}
_CACHE_LOCK = threading.Lock()


class EmbeddingError(RuntimeError):
    """Raised when embedding generation fails."""


class EmbeddingService:
    """Provides vector embeddings using Sentence Transformers or Ollama embedding models."""

    def __init__(
        self,
        model_name: str = DEFAULT_EMBEDDING_MODEL,
        ollama_base_url: str = DEFAULT_OLLAMA_URL,
    ) -> None:
        self.model_name = (model_name or DEFAULT_EMBEDDING_MODEL).strip()
        self.ollama_base_url = (ollama_base_url or DEFAULT_OLLAMA_URL).strip().rstrip("/")

    def _is_ollama_embedding(self) -> bool:
        return self.model_name.lower().startswith("ollama:")

    def _get_st_model(self) -> SentenceTransformer:
        with _CACHE_LOCK:
            if self.model_name not in _MODEL_CACHE:
                try:
                    _MODEL_CACHE[self.model_name] = SentenceTransformer(
                        self.model_name, local_files_only=True
                    )
                except Exception:
                    _MODEL_CACHE[self.model_name] = SentenceTransformer(self.model_name)
            return _MODEL_CACHE[self.model_name]

    def _embed_via_ollama(self, texts: List[str]) -> List[List[float]]:
        ollama_model = self.model_name.split(":", 1)[1].strip()
        vectors: List[List[float]] = []
        try:
            with httpx.Client(timeout=30.0) as client:
                for text in texts:
                    resp = client.post(
                        f"{self.ollama_base_url}/api/embeddings",
                        json={"model": ollama_model, "prompt": text},
                    )
                    resp.raise_for_status()
                    emb = resp.json().get("embedding")
                    if not emb:
                        raise EmbeddingError(f"Ollama returned empty embedding for model '{ollama_model}'.")
                    vectors.append(emb)
            return vectors
        except Exception as exc:
            raise EmbeddingError(f"Ollama embedding error: {exc}") from exc

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """Generate normalized dense vectors for a batch of document chunks."""
        if not texts:
            return []
        if self._is_ollama_embedding():
            return self._embed_via_ollama(texts)
        try:
            model = self._get_st_model()
            vectors = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
            return [vec.tolist() for vec in vectors]
        except Exception as exc:
            raise EmbeddingError(f"SentenceTransformer embedding failed: {exc}") from exc

    def embed_query(self, query: str) -> List[float]:
        """Generate an embedding vector for a single search query."""
        cleaned = (query or "").strip()
        if not cleaned:
            raise EmbeddingError("Cannot embed an empty query.")
        return self.embed_documents([cleaned])[0]
