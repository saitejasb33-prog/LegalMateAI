"""Sidebar navigation, chat history, legal domain shortcuts, and status controls."""

from __future__ import annotations

import streamlit as st

from backend.api import LegalMateService
from config.settings import LEGAL_CATEGORIES
from frontend.components.ui_helpers import get_logo_data_uri


def render_sidebar(service: LegalMateService) -> None:
    """Render interactive SaaS navigation sidebar."""
    settings = service.get_settings()
    cat_summary = service.get_category_summary()

    with st.sidebar:
        logo_uri = get_logo_data_uri()
        img_tag = (
            f'<img src="{logo_uri}" alt="Logo" style="width:32px;height:32px;" />'
            if logo_uri
            else "⚖️"
        )
        st.markdown(
            f"""
            <div style="display:flex;align-items:center;gap:0.65rem;padding:0.25rem 0 0.75rem 0;">
                {img_tag}
                <div>
                    <div style="font-weight:800;font-size:1.1rem;line-height:1.1;">LegalMateAI</div>
                    <div style="font-size:0.72rem;color:var(--lm-text-muted);">Rights &amp; Consumer AI</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Primary New Chat button
        if st.button("＋ New Chat", use_container_width=True, type="primary", key="sb_new_chat"):
            conv = service.create_conversation(title="New Conversation")
            st.session_state["active_conv_id"] = conv.id
            st.session_state["active_category"] = None
            st.session_state["active_page"] = "chat"
            st.rerun()

        st.markdown("##### Navigation")
        nav_items = [
            ("chat", "💬 Chat Workspace"),
            ("library", "📚 Document Library"),
            ("settings", "⚙️ Settings"),
            ("about", "ℹ️ About"),
        ]
        current_page = st.session_state.get("active_page", "chat")
        for page_key, label in nav_items:
            btn_type = "secondary" if current_page != page_key else "primary"
            if st.button(label, use_container_width=True, type=btn_type, key=f"nav_{page_key}"):
                st.session_state["active_page"] = page_key
                st.rerun()

        st.markdown("---")
        st.markdown("##### Legal Domains (Corpus Focus)")
        domain_icons = {
            "consumer_protection": "🛍️",
            "tenant_rental": "🏠",
            "student_grievance": "🎓",
            "workplace_leave": "💼",
        }
        active_cat = st.session_state.get("active_category")
        for cat_key, meta in LEGAL_CATEGORIES.items():
            stats = cat_summary.get(cat_key, {"documents": 0, "clauses": 0})
            doc_cnt = stats["documents"]
            badge = f"{doc_cnt} PDF" if doc_cnt else "Empty"
            icon = domain_icons.get(cat_key, "📄")
            is_selected = active_cat == cat_key and current_page == "chat"
            if st.button(
                f"{icon} {meta['label']} · {badge}",
                use_container_width=True,
                type="primary" if is_selected else "secondary",
                key=f"sb_domain_{cat_key}",
            ):
                conv = service.create_conversation(
                    title=f"{meta['label']} Inquiry",
                    category_focus=cat_key,
                )
                st.session_state["active_conv_id"] = conv.id
                st.session_state["active_category"] = cat_key
                st.session_state["active_page"] = "chat"
                st.rerun()

        st.markdown("---")
        st.markdown("##### Chat History")
        conversations = service.list_conversations()
        active_conv_id = st.session_state.get("active_conv_id")
        if not conversations:
            st.caption("No saved conversations yet.")
        else:
            for conv in conversations[:12]:
                c_col, del_col = st.columns([0.82, 0.18])
                is_active = conv.id == active_conv_id and current_page == "chat"
                title_short = conv.title if len(conv.title) <= 24 else conv.title[:22] + "…"
                with c_col:
                    if st.button(
                        f"{'▸ ' if is_active else ''}{title_short}",
                        use_container_width=True,
                        key=f"hist_open_{conv.id}",
                    ):
                        st.session_state["active_conv_id"] = conv.id
                        st.session_state["active_category"] = conv.category_focus
                        st.session_state["active_page"] = "chat"
                        st.rerun()
                with del_col:
                    if st.button("✕", key=f"hist_del_{conv.id}", help="Delete conversation"):
                        service.delete_conversation(conv.id)
                        if st.session_state.get("active_conv_id") == conv.id:
                            remaining = service.list_conversations()
                            st.session_state["active_conv_id"] = remaining[0].id if remaining else None
                        st.rerun()

        st.markdown("---")
        # Live provider & quick theme footer
        mode_label = settings.provider_mode.capitalize()
        gem_ready = "Ready" if service.has_gemini_key() else "No Key"
        st.caption(f"**Engine Mode:** {mode_label} · Gemini: {gem_ready}")
        theme_label = "🌙 Dark Mode" if settings.theme == "light" else "☀️ Light Mode"
        if st.button(theme_label, use_container_width=True, key="sb_theme_toggle"):
            settings.theme = "dark" if settings.theme == "light" else "light"
            service.save_settings(settings)
            st.rerun()
