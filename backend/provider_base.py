"""Unified AI provider interface and shared response models."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Iterator, List, Optional, Protocol


@dataclass
class ChatMessage:
    """Normalized message exchanged with an LLM provider."""

    role: str  # "user" | "assistant" | "system"
    content: str


@dataclass
class ProviderHealth:
    """Health and model discovery status for an AI provider."""

    provider: str  # "gemini" | "ollama"
    available: bool
    message: str
    models: List[str] = field(default_factory=list)
    endpoint: Optional[str] = None
    error_code: Optional[str] = None


@dataclass
class ProviderResponse:
    """Unified response returned by any AI provider."""

    text: str
    provider: str
    model: str
    latency_ms: float = 0.0
    error: Optional[str] = None
    metadata: Dict[str, str] = field(default_factory=dict)


class BaseLLMClient(Protocol):
    """Protocol implemented by both GeminiClient and OllamaClient."""

    provider_name: str

    def health_check(self) -> ProviderHealth:
        """Verify provider reachability and available models."""
        ...

    def generate(
        self,
        prompt: str,
        system_prompt: str = "",
        history: Optional[List[ChatMessage]] = None,
        model: Optional[str] = None,
        temperature: float = 0.3,
    ) -> ProviderResponse:
        """Generate a complete response synchronously."""
        ...

    def stream_generate(
        self,
        prompt: str,
        system_prompt: str = "",
        history: Optional[List[ChatMessage]] = None,
        model: Optional[str] = None,
        temperature: float = 0.3,
    ) -> Iterator[str]:
        """Stream response text chunks incrementally."""
        ...
