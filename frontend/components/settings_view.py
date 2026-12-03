"""Application Settings View: Gemini, Ollama, Provider Mode, RAG, Theme & History Controls."""

from __future__ import annotations

import streamlit as st

from backend.api import LegalMateService
from config.settings import (
    DEFAULT_EMBEDDING_MODEL,
    DEFAULT_OLLAMA_URL,
    SUPPORTED_GEMINI_MODELS,
)
from frontend.components.ui_helpers import status_pill


def render_settings_view(service: LegalMateService) -> None:
    """Render interactive Settings & Preferences panel."""
    settings = service.get_settings()

    st.markdown("## ⚙️ Settings & AI Configuration")
    st.caption("Manage AI providers, retrieval thresholds, privacy controls, theme, and local data.")

    col1, col2 = st.columns(2, gap="large")

    # --- Gemini Settings ---
    with col1:
        with st.container(border=True):
            st.markdown("### ☁️ Google Gemini")
            st.caption("Obtain or manage keys at [Google AI Studio](https://aistudio.google.com/apikey).")
            has_key = service.has_gemini_key()
            st.markdown(
                status_pill(f"Key: {service.get_masked_gemini_key()}", "green" if has_key else "amber"),
                unsafe_allow_html=True,
            )
            show_key = st.checkbox("Show API key input", value=False, key="set_show_gem")
            new_key = st.text_input(
                "Update Gemini API Key",
                type="default" if show_key else "password",
                placeholder="Enter new Gemini API key...",
                key="set_gem_key",
            )
            c_a, c_b = st.columns(2)
            with c_a:
                if st.button("Validate & Save", use_container_width=True, type="primary", key="set_save_gem"):
                    if not new_key.strip():
                        st.warning("Enter a key before validating.")
                    else:
                        with st.spinner("Validating key..."):
                            health = service.test_and_save_gemini_key(new_key, save_on_success=True)
                        if health.available:
                            st.session_state["set_gemini_models"] = health.models
                            st.success(health.message)
                            st.rerun()
                        else:
                            st.error(health.message)
            with c_b:
                if st.button("Remove Key", use_container_width=True, disabled=not has_key, key="set_rm_gem"):
                    service.clear_gemini_key()
                    st.info("Gemini API key removed.")
                    st.rerun()

            gem_models = st.session_state.get("set_gemini_models") or SUPPORTED_GEMINI_MODELS
            if settings.gemini_model not in gem_models:
                gem_models = [settings.gemini_model] + list(gem_models)
            chosen_gem = st.selectbox(
                "Gemini Model",
                options=gem_models,
                index=gem_models.index(settings.gemini_model),
                key="set_gem_model",
            )
            settings.gemini_model = chosen_gem

    # --- Ollama Settings ---
    with col2:
        with st.container(border=True):
            st.markdown("### 🖥️ Local Ollama")
            ollama_url = st.text_input(
                "Ollama Base URL",
                value=settings.ollama_base_url or DEFAULT_OLLAMA_URL,
                key="set_ollama_url",
            )
            if st.button("Test & Refresh Installed Models", use_container_width=True, key="set_test_ollama"):
                with st.spinner("Probing Ollama..."):
                    o_health = service.check_ollama(ollama_url)
                st.session_state["set_ollama_health"] = o_health

            o_health = st.session_state.get("set_ollama_health")
            if o_health is None:
                o_health = service.check_ollama(ollama_url)
                st.session_state["set_ollama_health"] = o_health

            if o_health.available:
                st.markdown(status_pill(o_health.message, "green"), unsafe_allow_html=True)
                o_models = o_health.models
                idx = o_models.index(settings.ollama_model) if settings.ollama_model in o_models else 0
                settings.ollama_model = st.selectbox(
                    "Ollama Chat Model",
                    options=o_models,
                    index=idx,
                    key="set_ollama_model",
                )
            else:
                st.markdown(status_pill("Unavailable", "amber"), unsafe_allow_html=True)
                st.caption(o_health.message)
            settings.ollama_base_url = ollama_url.strip().rstrip("/")

    st.markdown("---")

    # --- Routing, Retrieval, Privacy & Theme ---
    with st.container(border=True):
        st.markdown("### 🎛️ Provider Mode, RAG & Appearance")
        r_c1, r_c2 = st.columns(2)
        with r_c1:
            modes = ["automatic", "gemini", "ollama"]
            mode_names = {
                "automatic": "Automatic (Prefer healthy Gemini, fallback to Ollama)",
                "gemini": "Gemini Only",
                "ollama": "Ollama Only",
            }
            settings.provider_mode = st.selectbox(
                "Active AI Provider Mode",
                options=modes,
                index=modes.index(settings.provider_mode) if settings.provider_mode in modes else 0,
                format_func=lambda m: mode_names[m],
                key="set_provider_mode",
            )

            settings.theme = st.radio(
                "Interface Theme",
                options=["light", "dark"],
                index=0 if settings.theme == "light" else 1,
                format_func=lambda t: "☀️ Clean Light" if t == "light" else "🌙 Sleek Dark",
                horizontal=True,
                key="set_theme",
            )

            settings.allow_cloud_doc_context = st.checkbox(
                "Allow sending retrieved local document excerpts to cloud Gemini when Gemini is active",
                value=settings.allow_cloud_doc_context,
                key="set_cloud_privacy",
                help="Uncheck to block sending local corpus text to cloud Gemini (use Ollama for local-only RAG).",
            )

        with r_c2:
            settings.embedding_model = st.text_input(
                "Embedding Model (SentenceTransformers or `ollama:<model>`)",
                value=settings.embedding_model or DEFAULT_EMBEDDING_MODEL,
                key="set_embed_model",
            )
            settings.similarity_threshold = st.slider(
                "Minimum Retrieval Confidence Threshold",
                min_value=0.10,
                max_value=0.80,
                value=float(settings.similarity_threshold),
                step=0.02,
                key="set_sim_thresh",
            )
            settings.top_k = st.slider(
                "Retrieved Clauses per Legal Query (top_k)",
                min_value=1,
                max_value=10,
                value=int(settings.top_k),
                step=1,
                key="set_top_k",
            )

        if st.button("💾 Save All Settings", type="primary", key="set_save_all"):
            service.save_settings(settings)
            st.success("Settings saved and applied.")
            st.rerun()

    st.markdown("---")

    # --- Data & Cache Controls ---
    with st.container(border=True):
        st.markdown("### 🧹 Conversation History & Cache Controls")
        d1, d2, d3 = st.columns(3)
        with d1:
            if st.button("Delete All Chat History", use_container_width=True, key="set_del_chats"):
                count = service.delete_all_conversations()
                conv = service.create_conversation(title="New Conversation")
                st.session_state["active_conv_id"] = conv.id
                st.success(f"Deleted {count} saved conversation(s).")
                st.rerun()
        with d2:
            if st.button("Clear Streamlit UI Cache", use_container_width=True, key="set_clr_cache"):
                st.cache_data.clear()
                st.cache_resource.clear()
                st.success("UI caches cleared.")
        with d3:
            if st.button("Re-open First-Run Setup Wizard", use_container_width=True, key="set_reopen_setup"):
                settings.onboarding_completed = False
                service.save_settings(settings)
                st.rerun()
