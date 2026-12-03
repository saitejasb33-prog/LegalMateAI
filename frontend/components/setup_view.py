"""First-run onboarding and AI provider configuration screen."""

from __future__ import annotations

import streamlit as st

from backend.api import LegalMateService
from config.settings import DEFAULT_OLLAMA_URL, SUPPORTED_GEMINI_MODELS
from frontend.components.ui_helpers import render_brand_header, render_disclaimer_banner, status_pill


def render_setup_view(service: LegalMateService) -> None:
    """Render first-run setup screen for Gemini API key & local Ollama discovery."""
    settings = service.get_settings()

    render_brand_header()
    render_disclaimer_banner()

    st.markdown(
        """
        <div class="lm-glass-card" style="margin-bottom:1.25rem;">
            <h3 style="margin-top:0;margin-bottom:0.4rem;">Welcome to LegalMateAI — Initial AI Setup</h3>
            <p style="margin:0;color:var(--lm-text-secondary);font-size:0.95rem;">
                Configure at least one AI inference engine before entering the workspace.
                You can use <strong>Google Gemini</strong> (cloud), <strong>Ollama</strong> (local/private),
                or <strong>Automatic Mode</strong> (prefers Gemini and falls back to Ollama).
                Your settings are saved locally so you won't be asked again on future launches.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_gem, col_oll = st.columns(2, gap="large")

    # --- Column 1: Google Gemini Configuration ---
    with col_gem:
        with st.container(border=True):
            st.markdown("### ☁️ Google Gemini API")
            st.caption(
                "Need an API key? Create one free at "
                "[Google AI Studio](https://aistudio.google.com/apikey)."
            )

            has_key = service.has_gemini_key()
            if has_key:
                st.markdown(
                    status_pill(f"Saved Key: {service.get_masked_gemini_key()}", "green"),
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(status_pill("Not Configured", "amber"), unsafe_allow_html=True)

            show_key = st.checkbox("Show API key", value=False, key="setup_show_gem_key")
            key_input = st.text_input(
                "Gemini API Key",
                type="default" if show_key else "password",
                placeholder="AIza...",
                key="setup_gem_key_input",
                help="Stored server-side in local .env; never exposed to client scripts.",
            )

            c1, c2 = st.columns(2)
            with c1:
                if st.button("Validate & Save Key", use_container_width=True, type="primary", key="setup_val_gem"):
                    if not key_input.strip():
                        st.error("Please enter a Gemini API key first.")
                    else:
                        with st.spinner("Testing Gemini API key..."):
                            health = service.test_and_save_gemini_key(key_input, save_on_success=True)
                        if health.available:
                            st.session_state["setup_gemini_models"] = health.models
                            st.success(health.message)
                            st.rerun()
                        else:
                            st.error(health.message)
            with c2:
                if st.button("Clear Saved Key", use_container_width=True, key="setup_clr_gem", disabled=not has_key):
                    service.clear_gemini_key()
                    st.info("Saved Gemini API key removed.")
                    st.rerun()

            avail_gem_models = st.session_state.get("setup_gemini_models") or SUPPORTED_GEMINI_MODELS
            idx = avail_gem_models.index(settings.gemini_model) if settings.gemini_model in avail_gem_models else 0
            chosen_gem_model = st.selectbox(
                "Preferred Gemini Model",
                options=avail_gem_models,
                index=idx,
                key="setup_gem_model_select",
            )
            if chosen_gem_model != settings.gemini_model:
                settings.gemini_model = chosen_gem_model
                service.save_settings(settings)

    # --- Column 2: Local Ollama Configuration ---
    with col_oll:
        with st.container(border=True):
            st.markdown("### 🖥️ Local Ollama Models")
            st.caption(
                "Runs completely locally on your machine (`http://localhost:11434` by default). "
                "Installed models are discovered dynamically."
            )

            ollama_url = st.text_input(
                "Ollama Endpoint URL",
                value=settings.ollama_base_url or DEFAULT_OLLAMA_URL,
                key="setup_ollama_url",
            )

            if st.button("Test Connectivity & Discover Models", use_container_width=True, key="setup_test_ollama"):
                with st.spinner("Checking Ollama endpoint..."):
                    o_health = service.check_ollama(ollama_url)
                st.session_state["setup_ollama_health"] = o_health

            o_health = st.session_state.get("setup_ollama_health")
            if o_health is None:
                o_health = service.check_ollama(ollama_url)
                st.session_state["setup_ollama_health"] = o_health

            if o_health.available:
                st.markdown(status_pill(o_health.message, "green"), unsafe_allow_html=True)
                o_models = o_health.models
                o_idx = o_models.index(settings.ollama_model) if settings.ollama_model in o_models else 0
                chosen_o_model = st.selectbox(
                    "Discovered Ollama Chat Model",
                    options=o_models,
                    index=o_idx,
                    key="setup_ollama_model_select",
                )
                if chosen_o_model != settings.ollama_model:
                    settings.ollama_model = chosen_o_model
                    service.save_settings(settings)
            else:
                st.markdown(status_pill("Unavailable", "amber"), unsafe_allow_html=True)
                st.caption(o_health.message)

    st.markdown("---")

    # --- Provider Mode & Continue ---
    with st.container(border=True):
        st.markdown("### ⚡ Provider Mode & Launch")
        mode_labels = {
            "automatic": "Automatic (Prefer healthy Gemini, fallback to local Ollama)",
            "gemini": "Gemini Only (Google Cloud)",
            "ollama": "Ollama Only (Local Machine)",
        }
        modes = list(mode_labels.keys())
        cur_mode_idx = modes.index(settings.provider_mode) if settings.provider_mode in modes else 0
        selected_mode = st.radio(
            "Select Active Provider Policy",
            options=modes,
            index=cur_mode_idx,
            format_func=lambda m: mode_labels[m],
            horizontal=True,
            key="setup_provider_mode",
        )
        if selected_mode != settings.provider_mode:
            settings.provider_mode = selected_mode
            service.save_settings(settings)

        gemini_ready = service.has_gemini_key()
        ollama_ready = bool(o_health and o_health.available)
        can_continue = (
            (selected_mode == "gemini" and gemini_ready)
            or (selected_mode == "ollama" and ollama_ready)
            or (selected_mode == "automatic" and (gemini_ready or ollama_ready))
        )

        if not can_continue:
            st.warning(
                "No usable provider is ready for the selected mode yet. "
                "Please validate a Gemini API key or start Ollama with a chat model installed."
            )

        if st.button(
            "Continue to LegalMateAI →",
            type="primary",
            use_container_width=True,
            disabled=not can_continue,
            key="setup_continue_btn",
        ):
            updated = service.get_settings()
            updated.provider_mode = selected_mode
            if ollama_ready and o_health.models and not updated.ollama_model:
                updated.ollama_model = o_health.models[0]
            updated.onboarding_completed = True
            service.save_settings(updated)
            st.session_state["active_page"] = "chat"
            st.rerun()
