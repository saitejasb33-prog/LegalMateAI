"""Local Ollama HTTP API adapter with dynamic model discovery and streaming."""

from __future__ import annotations

import json
import re
import time
from typing import Dict, Iterator, List, Optional

import httpx

from backend.provider_base import ChatMessage, ProviderHealth, ProviderResponse
from config.settings import DEFAULT_OLLAMA_URL

_EMBED_MODEL_HINTS = ("embed", "bge-", "minilm", "nomic-embed")
_THINK_BLOCK_RE = re.compile(r"<think>.*?</think>\s*", flags=re.DOTALL)


class OllamaClientError(RuntimeError):
    """Raised when Ollama connectivity or inference fails."""


def _is_chat_capable_model(model_name: str) -> bool:
    lower = model_name.lower()
    return not any(hint in lower for hint in _EMBED_MODEL_HINTS)


def _strip_think_tags(text: str) -> str:
    """Remove internal chain-of-thought tags emitted by reasoning models like qwen3."""
    cleaned = _THINK_BLOCK_RE.sub("", text)
    return cleaned.strip()


class OllamaClient:
    """Adapter for local Ollama HTTP API (default http://localhost:11434)."""

    provider_name = "ollama"

    def __init__(
        self,
        base_url: str = DEFAULT_OLLAMA_URL,
        default_model: str = "",
        timeout_seconds: float = 90.0,
        max_retries: int = 1,
    ) -> None:
        self.base_url = (base_url or DEFAULT_OLLAMA_URL).strip().rstrip("/")
        self.default_model = (default_model or "").strip()
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries

    def list_models(self) -> Dict[str, List[str]]:
        """Discover installed models from Ollama /api/tags without hardcoding."""
        with httpx.Client(timeout=4.0) as client:
            resp = client.get(f"{self.base_url}/api/tags")
            resp.raise_for_status()
            payload = resp.json()
        all_models: List[str] = []
        chat_models: List[str] = []
        embed_models: List[str] = []
        for item in payload.get("models", []):
            name = item.get("name", "")
            if not name:
                continue
            all_models.append(name)
            caps = item.get("capabilities")
            if isinstance(caps, list) and caps:
                if "completion" in caps:
                    chat_models.append(name)
                else:
                    embed_models.append(name)
            elif _is_chat_capable_model(name):
                chat_models.append(name)
            else:
                embed_models.append(name)
        return {
            "all": all_models,
            "chat": chat_models,
            "embedding": embed_models,
        }

    def health_check(self) -> ProviderHealth:
        """Check Ollama daemon reachability and return discovered chat models."""
        try:
            discovered = self.list_models()
            chat_models = discovered["chat"]
            all_models = discovered["all"]
            if not all_models:
                return ProviderHealth(
                    provider="ollama",
                    available=False,
                    message=(
                        f"Ollama is running at {self.base_url}, but no models are installed. "
                        "Run `ollama pull qwen3:4b` or another chat model."
                    ),
                    models=[],
                    endpoint=self.base_url,
                    error_code="NO_MODELS",
                )
            if not chat_models:
                return ProviderHealth(
                    provider="ollama",
                    available=False,
                    message=(
                        f"Ollama is running at {self.base_url}, but only embedding models "
                        f"({', '.join(all_models)}) were found. Pull a chat model to generate answers."
                    ),
                    models=all_models,
                    endpoint=self.base_url,
                    error_code="NO_CHAT_MODELS",
                )
            return ProviderHealth(
                provider="ollama",
                available=True,
                message=f"Connected to Ollama ({len(chat_models)} chat model(s) available).",
                models=chat_models,
                endpoint=self.base_url,
            )
        except httpx.ConnectError:
            return ProviderHealth(
                provider="ollama",
                available=False,
                message=f"Cannot connect to Ollama at {self.base_url}. Ensure the Ollama service is running.",
                models=[],
                endpoint=self.base_url,
                error_code="CONNECTION_REFUSED",
            )
        except httpx.TimeoutException:
            return ProviderHealth(
                provider="ollama",
                available=False,
                message=f"Timed out connecting to Ollama at {self.base_url}.",
                models=[],
                endpoint=self.base_url,
                error_code="TIMEOUT",
            )
        except Exception as exc:
            return ProviderHealth(
                provider="ollama",
                available=False,
                message=f"Ollama check failed: {exc}",
                models=[],
                endpoint=self.base_url,
                error_code="UNKNOWN",
            )

    def _resolve_model(self, model: Optional[str]) -> str:
        chosen = (model or self.default_model).strip()
        health = self.health_check()
        if not health.available:
            raise OllamaClientError(health.message)
        if chosen and chosen in health.models:
            return chosen
        if chosen and chosen not in health.models:
            raise OllamaClientError(
                f"Ollama model '{chosen}' is not installed. Available chat models: {', '.join(health.models)}"
            )
        return health.models[0]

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

    @staticmethod
    def _format_ollama_http_error(status_code: int, raw_body: str, model_name: str) -> str:
        err_text = raw_body
        try:
            parsed = json.loads(raw_body)
            if isinstance(parsed, dict) and parsed.get("error"):
                err_text = str(parsed["error"])
        except Exception:
            pass
        lower = err_text.lower()
        if "out of memory" in lower or "unable to allocate" in lower or "cudamalloc" in lower:
            return (
                f"Local Ollama does not have enough free RAM/VRAM to load '{model_name}' right now. "
                "Close unused heavy apps, pull a smaller model (e.g. `ollama pull qwen3:0.6b`), "
                "or switch to Gemini mode."
            )
        return f"Ollama server error ({status_code}): {err_text[:240]}"

    def generate(
        self,
        prompt: str,
        system_prompt: str = "",
        history: Optional[List[ChatMessage]] = None,
        model: Optional[str] = None,
        temperature: float = 0.3,
    ) -> ProviderResponse:
        """Generate a synchronous completion using Ollama /api/chat."""
        target_model = self._resolve_model(model)
        start = time.perf_counter()
        messages = self._build_messages(prompt, system_prompt, history)
        option_attempts = [
            {"temperature": temperature, "num_ctx": 4096},
            {"temperature": temperature, "num_ctx": 1024, "num_gpu": 0},
        ]
        last_err_msg = ""
        for idx, opts in enumerate(option_attempts):
            payload = {
                "model": target_model,
                "messages": messages,
                "stream": False,
                "options": opts,
            }
            try:
                with httpx.Client(timeout=self.timeout_seconds) as client:
                    resp = client.post(f"{self.base_url}/api/chat", json=payload)
                    if resp.status_code >= 400:
                        body = resp.text
                        last_err_msg = self._format_ollama_http_error(resp.status_code, body, target_model)
                        lower = body.lower()
                        if idx == 0 and ("out of memory" in lower or "unable to allocate" in lower or "cudamalloc" in lower):
                            continue
                        raise OllamaClientError(last_err_msg)
                    data = resp.json()
                raw_text = (data.get("message", {}).get("content") or "").strip()
                cleaned = _strip_think_tags(raw_text) or raw_text
                if not cleaned:
                    raise OllamaClientError("Ollama returned an empty response.")
                elapsed = (time.perf_counter() - start) * 1000.0
                return ProviderResponse(
                    text=cleaned,
                    provider="ollama",
                    model=target_model,
                    latency_ms=elapsed,
                )
            except OllamaClientError:
                raise
            except Exception as exc:
                last_err_msg = f"Ollama inference failed: {exc}"
                if idx == 0 and isinstance(exc, httpx.TimeoutException):
                    time.sleep(0.5)
                    continue
                break
        raise OllamaClientError(last_err_msg or "Ollama inference failed.")

    def stream_generate(
        self,
        prompt: str,
        system_prompt: str = "",
        history: Optional[List[ChatMessage]] = None,
        model: Optional[str] = None,
        temperature: float = 0.3,
    ) -> Iterator[str]:
        """Stream response tokens from Ollama /api/chat while filtering <think> blocks."""
        target_model = self._resolve_model(model)
        messages = self._build_messages(prompt, system_prompt, history)
        option_attempts = [
            {"temperature": temperature, "num_ctx": 4096},
            {"temperature": temperature, "num_ctx": 1024, "num_gpu": 0},
        ]
        last_err_msg = ""

        for idx, opts in enumerate(option_attempts):
            payload = {
                "model": target_model,
                "messages": messages,
                "stream": True,
                "options": opts,
            }
            in_think = False
            buffer = ""
            yielded = False
            retry_cpu = False

            try:
                with httpx.Client(timeout=self.timeout_seconds) as client:
                    with client.stream("POST", f"{self.base_url}/api/chat", json=payload) as resp:
                        if resp.status_code >= 400:
                            body = resp.read().decode("utf-8", errors="replace")
                            last_err_msg = self._format_ollama_http_error(resp.status_code, body, target_model)
                            lower = body.lower()
                            if idx == 0 and ("out of memory" in lower or "unable to allocate" in lower or "cudamalloc" in lower):
                                retry_cpu = True
                            else:
                                raise OllamaClientError(last_err_msg)
                        else:
                            for line in resp.iter_lines():
                                if not line:
                                    continue
                                chunk_data = json.loads(line)
                                token = chunk_data.get("message", {}).get("content", "")
                                if not token:
                                    continue
                                buffer += token
                                while buffer:
                                    if not in_think:
                                        start_idx = buffer.find("<think>")
                                        if start_idx == -1:
                                            safe_len = max(0, len(buffer) - 7)
                                            if safe_len > 0:
                                                out = buffer[:safe_len]
                                                buffer = buffer[safe_len:]
                                                yielded = True
                                                yield out
                                            break
                                        if start_idx > 0:
                                            out = buffer[:start_idx]
                                            yielded = True
                                            yield out
                                        buffer = buffer[start_idx + 7:]
                                        in_think = True
                                    else:
                                        end_idx = buffer.find("</think>")
                                        if end_idx == -1:
                                            if len(buffer) > 8:
                                                buffer = buffer[-8:]
                                            break
                                        buffer = buffer[end_idx + 8:].lstrip()
                                        in_think = False
                            if buffer and not in_think:
                                yielded = True
                                yield buffer
                            if not yielded:
                                raise OllamaClientError("Ollama stream returned no visible output.")
                            return
            except OllamaClientError:
                raise
            except Exception as exc:
                last_err_msg = f"Ollama streaming failed: {exc}"
                if idx == 0 and isinstance(exc, httpx.TimeoutException):
                    continue
                raise OllamaClientError(last_err_msg) from exc

            if retry_cpu:
                continue

        raise OllamaClientError(last_err_msg or "Ollama streaming failed.")
