"""LegalMateAI — Main Streamlit Application Entrypoint."""

from __future__ import annotations

import streamlit as st

from backend.api import LegalMateService
from frontend.components.about_view import render_about_view
from frontend.components.chat_workspace import render_chat_workspace
from frontend.components.document_library import render_document_library
from frontend.components.settings_view import render_settings_view
from frontend.components.setup_view import render_setup_view
from frontend.components.sidebar import render_sidebar
from frontend.styles.theme import get_theme_css

st.set_page_config(
    page_title="LegalMateAI — Legal Rights & Consumer Awareness Chatbot",
    page_icon="⚖️",
    layout="wide",
    initial_sidebar_state="expanded",
)


@st.cache_resource
def get_service() -> LegalMateService:
    """Initialize and cache the shared LegalMateService instance."""
    return LegalMateService()


def main() -> None:
    service = get_service()
    settings = service.get_settings()

    # Inject active Light/Dark SaaS theme CSS
    st.markdown(get_theme_css(settings.theme), unsafe_allow_html=True)

    # Enforce first-run onboarding when required configuration is missing
    if service.needs_first_run_setup():
        render_setup_view(service)
        return

    if "active_page" not in st.session_state:
        st.session_state["active_page"] = "chat"

    render_sidebar(service)

    page = st.session_state.get("active_page", "chat")
    if page == "library":
        render_document_library(service)
    elif page == "settings":
        render_settings_view(service)
    elif page == "about":
        render_about_view(service)
    else:
        render_chat_workspace(service)


if __name__ == "__main__":
    main()
