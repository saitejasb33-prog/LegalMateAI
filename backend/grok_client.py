"""Backend-only Grok (OpenAI-compatible) provider adapter for default fallback inference."""

from __future__ import annotations

import json
import time
from typing import Dict, Iterator, List, Optional

import httpx

from backend.provider_base import ChatMessage, ProviderHealth, ProviderResponse

DEFAULT_GROK_URL = "https://api.x.ai/v1"
DEFAULT_GROK_MODEL = "grok-3-mini"
DEFAULT_GROQ_URL = "https://api.groq.com/openai/v1"
DEFAULT_GROQ_MODEL = "llama-3.3-70b-versatile"


class GrokClientError(RuntimeError):
    """Raised when Grok inference fails with a sanitized message (never leaks API key)."""


def _sanitize_grok_error(exc: Exception, status_code: Optional[int] = None) -> str:
    msg = str(exc)
    if status_code in (401, 403) or "401" in msg or "403" in msg or "invalid api key" in msg.lower():
        return "Default cloud AI credentials are unauthorized or expired."
    if status_code == 429 or "429" in msg or "rate limit" in msg.lower():
        return "Default cloud AI rate limit reached. Please try again shortly."
    if "timeout" in msg.lower() or "connect" in msg.lower():
        return "Network timeout while contacting default cloud AI service."
    return f"Default cloud AI error: {msg[:200]}"


class GrokClient:
    """Backend-only adapter for Grok (xAI) or Groq OpenAI-compatible chat completions."""

    provider_name = "grok"

    def __init__(
        self,
        api_key: str,
        base_url: str = "",
        default_model: str = "",
        timeout_seconds: float = 45.0,
    ) -> None:
        self._api_key = (api_key or "").strip()
        # Support both xAI Grok (xai-...) and Groq (gsk_...) keys seamlessly if base_url isn't forced
        if base_url.strip():
            self.base_url = base_url.strip().rstrip("/")
        elif self._api_key.startswith("gsk_"):
            self.base_url = DEFAULT_GROQ_URL
        else:
            self.base_url = DEFAULT_GROK_URL

        if default_model.strip():
            self.default_model = default_model.strip()
        elif self.base_url == DEFAULT_GROQ_URL:
            self.default_model = DEFAULT_GROQ_MODEL
        else:
            self.default_model = DEFAULT_GROK_MODEL

        self.timeout_seconds = timeout_seconds

    def is_configured(self) -> bool:
        return bool(self._api_key)

    def health_check(self) -> ProviderHealth:
        if not self._api_key:
            return ProviderHealth(
                provider="grok",
                available=False,
                message="Default backend AI key not configured.",
                error_code="MISSING_KEY",
            )
        return ProviderHealth(
            provider="grok",
            available=True,
            message="Default backend cloud engine ready.",
            models=[self.default_model],
        )

    @staticmethod
    def _build_messages(
        prompt: str,
        system_prompt: str = "",
        history: Optional[List[ChatMessage]] = None,
    ) -> List[Dict[str, str]]:
        messages: List[Dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        if history:
            for msg in history:
                if msg.content.strip():
                    role = "assistant" if msg.role == "assistant" else "user"
                    messages.append({"role": role, "content": msg.content})
        messages.append({"role": "user", "content": prompt})
        return messages

    def _headers(self) -> Dict[str, str]:
        if not self._api_key:
            raise GrokClientError("Default backend AI key is not configured.")
        return {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

    def generate(
        self,
        prompt: str,
        system_prompt: str = "",
        history: Optional[List[ChatMessage]] = None,
        model: Optional[str] = None,
        temperature: float = 0.3,
    ) -> ProviderResponse:
        target_model = model or self.default_model
        start = time.perf_counter()
        payload = {
            "model": target_model,
            "messages": self._build_messages(prompt, system_prompt, history),
            "temperature": temperature,
            "stream": False,
        }
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                resp = client.post(
                    f"{self.base_url}/chat/completions",
                    headers=self._headers(),
                    json=payload,
                )
                if resp.status_code >= 400:
                    raise GrokClientError(_sanitize_grok_error(RuntimeError(resp.text), resp.status_code))
                data = resp.json()
            text = (
                data.get("choices", [{}])[0]
                .get("message", {})
                .get("content", "")
                .strip()
            )
            if not text:
                raise GrokClientError("Default cloud AI returned an empty response.")
            elapsed = (time.perf_counter() - start) * 1000.0
            return ProviderResponse(
                text=text,
                provider="grok",
                model=target_model,
                latency_ms=elapsed,
            )
        except GrokClientError:
            raise
        except Exception as exc:
            raise GrokClientError(_sanitize_grok_error(exc)) from exc

    def stream_generate(
        self,
        prompt: str,
        system_prompt: str = "",
        history: Optional[List[ChatMessage]] = None,
        model: Optional[str] = None,
        temperature: float = 0.3,
    ) -> Iterator[str]:
        target_model = model or self.default_model
        payload = {
            "model": target_model,
            "messages": self._build_messages(prompt, system_prompt, history),
            "temperature": temperature,
            "stream": True,
        }
        yielded = False
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                with client.stream(
                    "POST",
                    f"{self.base_url}/chat/completions",
                    headers=self._headers(),
                    json=payload,
                ) as resp:
                    if resp.status_code >= 400:
                        body = resp.read().decode("utf-8", errors="replace")
                        raise GrokClientError(_sanitize_grok_error(RuntimeError(body), resp.status_code))
                    for line in resp.iter_lines():
                        if not line or not line.startswith("data:"):
                            continue
                        raw = line[5:].strip()
                        if raw == "[DONE]":
                            break
                        chunk = json.loads(raw)
                        delta = (
                            chunk.get("choices", [{}])[0]
                            .get("delta", {})
                            .get("content")
                        )
                        if delta:
                            yielded = True
                            yield delta
            if not yielded:
                raise GrokClientError("Default cloud AI stream returned no output.")
        except GrokClientError:
            raise
        except Exception as exc:
            raise GrokClientError(_sanitize_grok_error(exc)) from exc
