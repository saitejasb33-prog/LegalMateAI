"""Google Gemini provider adapter using the official google-genai SDK."""

from __future__ import annotations

import time
from typing import Iterator, List, Optional

from google import genai
from google.genai import types

from backend.provider_base import ChatMessage, ProviderHealth, ProviderResponse
from config.settings import DEFAULT_GEMINI_MODEL, SUPPORTED_GEMINI_MODELS


class GeminiClientError(RuntimeError):
    """Raised when Gemini API calls fail with a sanitized user-facing message."""


def _sanitize_error(exc: Exception) -> str:
    """Return a clean error message without leaking any API key or raw secret."""
    msg = str(exc)
    if "API_KEY_INVALID" in msg or "API key not valid" in msg or "401" in msg or "403" in msg:
        return "Invalid or unauthorized Gemini API key. Please verify your key in Google AI Studio."
    if "429" in msg or "RESOURCE_EXHAUSTED" in msg or "quota" in msg.lower():
        return "Gemini API rate limit or quota exceeded. Please wait briefly or switch to Ollama."
    if "404" in msg or "not found" in msg.lower():
        return "Requested Gemini model was not found or is unavailable for this API key."
    if "timeout" in msg.lower() or "timed out" in msg.lower() or "connect" in msg.lower():
        return "Network timeout while contacting Gemini API. Check internet connectivity."
    return f"Gemini API error: {msg[:240]}"


class GeminiClient:
    """Unified adapter around the official Google GenAI Python SDK."""

    provider_name = "gemini"

    def __init__(
        self,
        api_key: str,
        default_model: str = DEFAULT_GEMINI_MODEL,
        timeout_seconds: float = 45.0,
        max_retries: int = 2,
    ) -> None:
        self._api_key = (api_key or "").strip()
        self.default_model = default_model or DEFAULT_GEMINI_MODEL
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries

    def _build_client(
        self,
        api_key: Optional[str] = None,
        timeout_seconds: Optional[float] = None,
    ) -> genai.Client:
        key = (api_key if api_key is not None else self._api_key).strip()
        if not key:
            raise GeminiClientError("Gemini API key is not configured.")
        eff_timeout = timeout_seconds if timeout_seconds is not None else self.timeout_seconds
        return genai.Client(
            api_key=key,
            http_options=types.HttpOptions(timeout=int(eff_timeout * 1000)),
        )

    def validate_api_key(self, api_key: Optional[str] = None) -> ProviderHealth:
        """Validate a Gemini API key using a lightweight supported SDK call."""
        key = (api_key if api_key is not None else self._api_key).strip()
        if not key:
            return ProviderHealth(
                provider="gemini",
                available=False,
                message="No Gemini API key provided.",
                error_code="MISSING_KEY",
            )
        try:
            client = self._build_client(key, timeout_seconds=6.0)
            discovered: List[str] = []
            for model in client.models.list():
                name = getattr(model, "name", "") or ""
                if name.startswith("models/"):
                    name = name[len("models/"):]
                actions = getattr(model, "supported_actions", None) or []
                lower_n = name.lower()
                if (
                    "gemini" in lower_n
                    and not any(skip in lower_n for skip in ("image", "tts", "nano-banana", "embedding"))
                    and (not actions or "generateContent" in actions)
                ):
                    discovered.append(name)
            if not discovered:
                # Fallback lightweight generate_content probe if models.list returned empty
                client.models.generate_content(
                    model=self.default_model,
                    contents="Reply with OK.",
                    config=types.GenerateContentConfig(max_output_tokens=8),
                )
                discovered = list(SUPPORTED_GEMINI_MODELS)
            # Prioritize recommended models at the top
            prioritized = [m for m in SUPPORTED_GEMINI_MODELS if m in discovered]
            others = [m for m in discovered if m not in prioritized][:12]
            return ProviderHealth(
                provider="gemini",
                available=True,
                message="Gemini API key validated successfully.",
                models=prioritized + others,
            )
        except Exception as exc:
            return ProviderHealth(
                provider="gemini",
                available=False,
                message=_sanitize_error(exc),
                error_code="VALIDATION_FAILED",
            )

    def health_check(self) -> ProviderHealth:
        """Check whether the configured Gemini key and service are healthy."""
        return self.validate_api_key(self._api_key)

    @staticmethod
    def _build_contents(
        prompt: str,
        history: Optional[List[ChatMessage]] = None,
    ) -> List[types.Content]:
        contents: List[types.Content] = []
        if history:
            for msg in history:
                role = "model" if msg.role == "assistant" else "user"
                if msg.content.strip():
                    contents.append(
                        types.Content(
                            role=role,
                            parts=[types.Part.from_text(text=msg.content)],
                        )
                    )
        contents.append(
            types.Content(
                role="user",
                parts=[types.Part.from_text(text=prompt)],
            )
        )
        return contents

    def _candidate_models(self, primary: str) -> List[str]:
        candidates = [primary] + [m for m in SUPPORTED_GEMINI_MODELS if m != primary]
        return candidates

    def generate(
        self,
        prompt: str,
        system_prompt: str = "",
        history: Optional[List[ChatMessage]] = None,
        model: Optional[str] = None,
        temperature: float = 0.3,
    ) -> ProviderResponse:
        """Generate a full response from Gemini with bounded retries and model fallback."""
        target_model = model or self.default_model
        start = time.perf_counter()
        last_exc: Optional[Exception] = None

        for candidate in self._candidate_models(target_model):
            for attempt in range(self.max_retries + 1):
                try:
                    client = self._build_client()
                    config = types.GenerateContentConfig(
                        temperature=temperature,
                        system_instruction=system_prompt or None,
                    )
                    resp = client.models.generate_content(
                        model=candidate,
                        contents=self._build_contents(prompt, history),
                        config=config,
                    )
                    text = (getattr(resp, "text", None) or "").strip()
                    if not text:
                        raise GeminiClientError("Gemini returned an empty response.")
                    elapsed = (time.perf_counter() - start) * 1000.0
                    return ProviderResponse(
                        text=text,
                        provider="gemini",
                        model=candidate,
                        latency_ms=elapsed,
                    )
                except Exception as exc:
                    last_exc = exc
                    err_str = str(exc).lower()
                    is_transient = any(tok in err_str for tok in ("429", "503", "timeout", "unavailable"))
                    is_model_miss = any(tok in err_str for tok in ("404", "not_found", "not found", "503", "unavailable"))
                    if attempt < 1 and is_transient:
                        time.sleep(0.5)
                        continue
                    if is_model_miss:
                        break
                    raise GeminiClientError(_sanitize_error(exc)) from exc

        raise GeminiClientError(_sanitize_error(last_exc or RuntimeError("Unknown error")))

    def stream_generate(
        self,
        prompt: str,
        system_prompt: str = "",
        history: Optional[List[ChatMessage]] = None,
        model: Optional[str] = None,
        temperature: float = 0.3,
    ) -> Iterator[str]:
        """Yield text chunks incrementally from Gemini, falling back across healthy Gemini models."""
        target_model = model or self.default_model
        last_exc: Optional[Exception] = None

        for candidate in self._candidate_models(target_model):
            try:
                client = self._build_client()
                config = types.GenerateContentConfig(
                    temperature=temperature,
                    system_instruction=system_prompt or None,
                )
                stream = client.models.generate_content_stream(
                    model=candidate,
                    contents=self._build_contents(prompt, history),
                    config=config,
                )
                yielded = False
                for chunk in stream:
                    part = getattr(chunk, "text", None)
                    if part:
                        yielded = True
                        yield part
                if not yielded:
                    raise GeminiClientError("Gemini stream produced no output.")
                return
            except GeminiClientError:
                raise
            except Exception as exc:
                last_exc = exc
                err_str = str(exc).lower()
                if any(tok in err_str for tok in ("404", "not_found", "not found", "503", "unavailable", "429")):
                    continue
                raise GeminiClientError(_sanitize_error(exc)) from exc

        raise GeminiClientError(_sanitize_error(last_exc or RuntimeError("Gemini stream failed")))
