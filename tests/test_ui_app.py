"""Streamlit UI smoke and navigation tests using streamlit.testing.v1.AppTest."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import streamlit as st
from streamlit.testing.v1 import AppTest

from backend.api import LegalMateService
from backend.conversation_memory import ConversationMemoryManager
from config.settings import AppSettings, SettingsManager
from rag.document_loader import DocumentManager
from rag.embeddings import EmbeddingService
from rag.vector_store import VectorStore


APP_PATH = Path(__file__).resolve().parent.parent / "app.py"


def _isolated_service(tmp_path: Path, onboarded: bool) -> LegalMateService:
    sm = SettingsManager(env_path=tmp_path / ".env", runtime_path=tmp_path / "rt.json")
    sm.save_settings(AppSettings(onboarding_completed=onboarded, ollama_model="qwen3:4b", provider_mode="ollama"))
    mem = ConversationMemoryManager(base_dir=tmp_path / "convs")
    emb = EmbeddingService()
    vs = VectorStore(persist_dir=tmp_path / "chroma")
    dm = DocumentManager(
        raw_docs_dir=tmp_path / "raw",
        registry_path=tmp_path / "reg.json",
        clauses_index_path=tmp_path / "clauses.json",
        vector_store=vs,
        embedding_service=emb,
    )
    svc = LegalMateService(settings_manager=sm)
    svc.memory = mem
    svc.documents = dm
    svc.chat_engine.memory_manager = mem
    svc.chat_engine.document_manager = dm
    return svc


def test_first_run_setup_screen_renders_cleanly(tmp_path: Path) -> None:
    st.cache_resource.clear()
    svc = _isolated_service(tmp_path, onboarded=False)
    with patch("backend.api.LegalMateService", return_value=svc):
        at = AppTest.from_file(str(APP_PATH), default_timeout=20)
        at.run()
        assert not at.exception
        assert any("Initial AI Setup" in m.value for m in at.markdown)


def test_main_pages_render_without_errors(tmp_path: Path) -> None:
    st.cache_resource.clear()
    svc = _isolated_service(tmp_path, onboarded=True)
    with patch("backend.api.LegalMateService", return_value=svc):
        at = AppTest.from_file(str(APP_PATH), default_timeout=20)
        at.run()
        assert not at.exception

        # Navigate to Document Library
        at.sidebar.button(key="nav_library").click().run()
        assert not at.exception

        # Navigate to Settings
        at.sidebar.button(key="nav_settings").click().run()
        assert not at.exception

        # Navigate to About
        at.sidebar.button(key="nav_about").click().run()
        assert not at.exception
