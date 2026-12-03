"""Tests for AI providers (Gemini & Ollama), settings persistence, and fallback policy."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import httpx
import pytest

from backend.chat_engine import ChatEngine, ProviderUnavailableError
from backend.gemini_client import GeminiClient, GeminiClientError
from backend.ollama_client import OllamaClient, _strip_think_tags
from backend.provider_base import ProviderHealth, ProviderResponse
from config.settings import AppSettings, SettingsManager


def test_settings_manager_secrets_and_persistence(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    env_path = tmp_path / ".env"
    rt_path = tmp_path / ".runtime_settings.json"
    sm = SettingsManager(env_path=env_path, runtime_path=rt_path)

    assert sm.has_valid_initial_config() is False
    assert sm.get_gemini_api_key() == ""

    sm.set_gemini_api_key("AIzaTestSecretKey12345")
    assert sm.get_gemini_api_key() == "AIzaTestSecretKey12345"
    assert sm.mask_api_key("AIzaTestSecretKey12345") == "AIza••••2345"

    settings = AppSettings(provider_mode="automatic", onboarding_completed=True, gemini_key_validated=True)
    sm.save_settings(settings)
    loaded = sm.load_settings()
    assert loaded.onboarding_completed is True
    assert sm.has_valid_initial_config() is True

    sm.clear_gemini_api_key()
    assert sm.get_gemini_api_key() == ""


def test_gemini_client_missing_key_and_sanitized_errors() -> None:
    client = GeminiClient(api_key="")
    health = client.validate_api_key("")
    assert health.available is False
    assert health.error_code == "MISSING_KEY"

    with pytest.raises(GeminiClientError):
        client.generate("Hello")


def test_gemini_client_mocked_validation_and_generation() -> None:
    mock_model = MagicMock()
    mock_model.name = "models/gemini-2.5-flash"
    mock_model.supported_actions = ["generateContent"]

    mock_resp = MagicMock()
    mock_resp.text = "Hello from Gemini!"

    mock_sdk_client = MagicMock()
    mock_sdk_client.models.list.return_value = [mock_model]
    mock_sdk_client.models.generate_content.return_value = mock_resp

    with patch("backend.gemini_client.genai.Client", return_value=mock_sdk_client):
        client = GeminiClient(api_key="AIzaDummyKeyForUnitTest")
        health = client.validate_api_key()
        assert health.available is True
        assert "gemini-2.5-flash" in health.models

        out = client.generate("Hi")
        assert out.text == "Hello from Gemini!"
        assert out.provider == "gemini"


def test_ollama_think_strip_and_model_discovery() -> None:
    raw = "<think>internal reasoning</think>\nFinal clean answer."
    assert _strip_think_tags(raw) == "Final clean answer."

    fake_tags = {
        "models": [
            {"name": "qwen3:4b"},
            {"name": "nomic-embed-text:latest"},
        ]
    }
    mock_resp = MagicMock()
    mock_resp.json.return_value = fake_tags
    mock_resp.raise_for_status.return_value = None

    mock_http = MagicMock()
    mock_http.__enter__.return_value = mock_http
    mock_http.get.return_value = mock_resp

    with patch("backend.ollama_client.httpx.Client", return_value=mock_http):
        oc = OllamaClient(base_url="http://localhost:11434")
        health = oc.health_check()
        assert health.available is True
        assert health.models == ["qwen3:4b"]


def test_ollama_connection_error_handled_gracefully() -> None:
    mock_http = MagicMock()
    mock_http.__enter__.return_value = mock_http
    mock_http.get.side_effect = httpx.ConnectError("Connection refused")

    with patch("backend.ollama_client.httpx.Client", return_value=mock_http):
        oc = OllamaClient(base_url="http://localhost:11434")
        health = oc.health_check()
        assert health.available is False
        assert health.error_code == "CONNECTION_REFUSED"


def test_provider_resolution_automatic_and_explicit_modes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GROK_API_KEY", raising=False)
    sm = SettingsManager(env_path=tmp_path / ".env", runtime_path=tmp_path / "rt.json")
    sm.set_gemini_api_key("AIzaSomeKey")
    sm.save_settings(AppSettings(provider_mode="automatic", onboarding_completed=True))

    engine = ChatEngine(settings_manager=sm)

    bad_gem = ProviderHealth(provider="gemini", available=False, message="Invalid key")
    ok_oll = ProviderHealth(provider="ollama", available=True, models=["qwen3:4b"], message="OK")

    with patch.object(GeminiClient, "health_check", return_value=bad_gem), patch.object(
        OllamaClient, "health_check", return_value=ok_oll
    ):
        client, model, fallback = engine.resolve_provider("automatic")
        assert client.provider_name == "ollama"
        assert model == "qwen3:4b"
        assert fallback is True

        # Explicit gemini mode must NOT silently switch to Ollama
        sm.clear_gemini_api_key()
        with pytest.raises(ProviderUnavailableError):
            engine.resolve_provider("gemini")


def test_backend_default_grok_fallback_when_no_user_key(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GROK_API_KEY", raising=False)
    grok_key_file = tmp_path / "grok.key"
    grok_key_file.write_text("xai-test-backend-secret-key", encoding="utf-8")

    sm = SettingsManager(
        env_path=tmp_path / ".env",
        runtime_path=tmp_path / "rt.json",
        grok_key_path=grok_key_file,
    )
    sm.save_settings(AppSettings(provider_mode="automatic", onboarding_completed=True))

    engine = ChatEngine(settings_manager=sm)
    client, model, fallback = engine.resolve_provider("automatic")
    assert client.provider_name == "grok"
    assert model == "grok-3-mini"
    assert fallback is False

    # Verify streaming generation works through the unified pipeline with Grok
    sse_lines = [
        'data: {"choices":[{"delta":{"content":"Hello! "}}]}',
        'data: {"choices":[{"delta":{"content":"How can I help?"}}]}',
        "data: [DONE]",
    ]
    mock_stream_resp = MagicMock()
    mock_stream_resp.status_code = 200
    mock_stream_resp.iter_lines.return_value = iter(sse_lines)
    mock_stream_resp.__enter__.return_value = mock_stream_resp

    mock_http = MagicMock()
    mock_http.__enter__.return_value = mock_http
    mock_http.stream.return_value = mock_stream_resp

    with patch("backend.grok_client.httpx.Client", return_value=mock_http):
        chunks: list[str] = []
        text, prov, mdl, fb = engine._generate_maybe_stream(
            client=client,
            model=model,
            prompt="Hello",
            system_prompt="Be helpful",
            history=[],
            provider_mode="automatic",
            temperature=0.3,
            stream_callback=chunks.append,
        )
        assert prov == "grok"
        assert mdl == "grok-3-mini"
        assert text == "Hello! How can I help?"
        assert len(chunks) == 2
