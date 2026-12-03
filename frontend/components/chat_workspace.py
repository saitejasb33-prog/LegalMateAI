"""Central Chat Workspace with Suggested Prompts, Streaming, Citations, and Composer."""

from __future__ import annotations

import html
from typing import Dict, List, Optional

import streamlit as st

from backend.api import LegalMateService
from backend.chat_engine import ProviderUnavailableError
from config.settings import LEGAL_CATEGORIES
from frontend.components.ui_helpers import (
    render_brand_header,
    render_disclaimer_banner,
    status_pill,
)
from rag.pdf_processor import PDFProcessingError

SUGGESTED_QUESTIONS = [
    ("🛍️ Consumer Rights", "What are my consumer rights?", "consumer_protection"),
    ("🏠 Rental Deposit", "What if my landlord refuses to return my deposit?", "tenant_rental"),
    ("🧾 Consumer Complaint", "How can I file a consumer complaint?", "consumer_protection"),
    ("🎓 Student Grievances", "What are my student grievance rights?", "student_grievance"),
    ("💼 Workplace Leave", "Explain workplace leave policies.", "workplace_leave"),
]


def _ensure_active_conversation(service: LegalMateService) -> str:
    conv_id = st.session_state.get("active_conv_id")
    if conv_id and service.get_conversation(conv_id) is not None:
        return conv_id
    existing = service.list_conversations()
    if existing:
        st.session_state["active_conv_id"] = existing[0].id
        return existing[0].id
    created = service.create_conversation(title="New Conversation")
    st.session_state["active_conv_id"] = created.id
    return created.id


def _render_citations_block(citations: List[dict], msg_id: str) -> None:
    if not citations:
        return
    st.markdown("**Sources & Clause Citations:**")
    for idx, cit in enumerate(citations):
        cid = cit.get("citation_id", f"C{idx+1}")
        fname = cit.get("filename", "Unknown")
        sec = cit.get("section_clause", "Unnumbered Passage")
        pg = cit.get("page_range") or cit.get("page_number") or "N/A"
        sim = cit.get("similarity", 0.0)
        is_ver = cit.get("source_status") == "verified_official"
        ver_label = "Verified Source" if is_ver else "User-Uploaded (Unverified)"
        ver_tone = "green" if is_ver else "amber"

        st.markdown(
            f"""
            <div class="lm-citation-card">
                <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.4rem;">
                    <strong>[{html.escape(str(cid))}] {html.escape(str(fname))} — {html.escape(str(sec))} (Page {html.escape(str(pg))})</strong>
                    {status_pill(f"{ver_label} · Match {sim:.2f}", ver_tone)}
                </div>
                <div style="margin-top:0.4rem;color:var(--lm-text-secondary);">
                    {html.escape(str(cit.get("excerpt", "")))}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        with st.expander(f"Inspect source clause [{cid}] ({fname}, p.{pg})"):
            if cit.get("heading"):
                st.caption(f"Heading: {cit['heading']}")
            meta_status = "Complete" if cit.get("metadata_complete") else "Incomplete (no explicit clause header)"
            st.caption(f"Source Status: {ver_label} · Metadata: {meta_status}")
            st.code(cit.get("full_text", ""), language=None)


def _execute_prompt(
    service: LegalMateService,
    conv_id: str,
    prompt_text: str,
    category_override: Optional[str],
) -> None:
    """Run a user prompt through the unified pipeline with live streaming UI feedback."""
    with st.chat_message("user", avatar="🧑"):
        st.markdown(prompt_text)

    with st.chat_message("assistant", avatar="⚖️"):
        stream_box = st.empty()
        stream_box.markdown("*Thinking and verifying sources...*")

        def on_chunk(partial_text: str) -> None:
            stream_box.markdown(partial_text + " ▌")

        try:
            result = service.send_message(
                conversation_id=conv_id,
                user_query=prompt_text,
                category_override=category_override,
                stream_callback=on_chunk,
            )
            stream_box.markdown(result.answer)
            if result.fallback_used:
                st.session_state["last_fallback_notice"] = (
                    f"Automatic mode fell back to {result.provider.capitalize()} ({result.model}) "
                    "because Gemini was unavailable."
                )
            st.rerun()
        except ProviderUnavailableError as exc:
            stream_box.empty()
            st.error(f"Provider Error: {exc}")
        except Exception as exc:
            stream_box.empty()
            st.error(f"An error occurred while generating the response: {exc}")


def render_chat_workspace(service: LegalMateService) -> None:
    """Render welcome/landing state, active chat messages, actions, and composer."""
    settings = service.get_settings()
    conv_id = _ensure_active_conversation(service)
    conv = service.get_conversation(conv_id)

    render_disclaimer_banner()

    if fallback_notice := st.session_state.pop("last_fallback_notice", None):
        st.info(fallback_notice)

    # Top Workspace Bar: Active Conversation Title, Category Focus, Engine Indicator, Clear Chat
    active_cat = st.session_state.get("active_category")
    bar_c1, bar_c2, bar_c3 = st.columns([0.48, 0.34, 0.18])
    with bar_c1:
        cat_text = (
            f" · Focus: **{LEGAL_CATEGORIES[active_cat]['label']}**"
            if active_cat in LEGAL_CATEGORIES
            else " · Focus: **Auto-Detect (All Paths)**"
        )
        st.markdown(f"### 💬 {conv.title if conv else 'New Conversation'}")
        st.caption(f"Engine: **{settings.provider_mode.capitalize()}**{cat_text}")
    with bar_c2:
        cat_choices = [None] + list(LEGAL_CATEGORIES.keys())
        cur_idx = cat_choices.index(active_cat) if active_cat in cat_choices else 0
        chosen_focus = st.selectbox(
            "Domain Focus",
            options=cat_choices,
            index=cur_idx,
            format_func=lambda k: "Auto-Detect Intent & Domain" if k is None else LEGAL_CATEGORIES[k]["label"],
            label_visibility="collapsed",
            key="ws_domain_focus",
        )
        if chosen_focus != active_cat:
            st.session_state["active_category"] = chosen_focus
            if conv is not None:
                conv.category_focus = chosen_focus
                service.memory.save_conversation(conv)
            st.rerun()
    with bar_c3:
        if st.button("🧹 Clear Chat", use_container_width=True, key="ws_clear_chat"):
            service.clear_conversation(conv_id)
            st.rerun()

    # Empty-chat Landing / Welcome Screen with Suggested Question Cards
    messages = conv.messages if conv else []
    if not messages:
        render_brand_header()
        col_a, col_b, col_c = st.columns(3)
        with col_a:
            with st.container(border=True):
                st.markdown("**🔍 Clause-Level Citations**")
                st.caption("Answers grounded in uploaded PDFs cite exact filename, section/clause, and page.")
        with col_b:
            with st.container(border=True):
                st.markdown("**🌐 Multilingual & Natural**")
                st.caption("Supports English, Hindi, Kannada, Telugu, Punjabi, Hinglish, and everyday chat.")
        with col_c:
            with st.container(border=True):
                st.markdown("**🔄 Dual AI Engine**")
                st.caption("Unified pipeline across Google Gemini (cloud) and local Ollama models.")

        st.markdown("#### Try asking LegalMateAI:")
        q_cols = st.columns(2)
        for i, (badge_title, prompt_q, _) in enumerate(SUGGESTED_QUESTIONS):
            with q_cols[i % 2]:
                if st.button(f"{badge_title}\n“{prompt_q}”", use_container_width=True, key=f"sug_q_{i}"):
                    st.session_state["queued_prompt"] = prompt_q
                    st.rerun()

    # Render Existing Conversation Messages
    for idx, msg in enumerate(messages):
        avatar = "🧑" if msg.role == "user" else "⚖️"
        with st.chat_message(msg.role, avatar=avatar):
            if msg.role == "user":
                st.markdown(msg.content)
            else:
                meta: Dict[str, object] = msg.metadata or {}
                prov = str(meta.get("provider", ""))
                mdl = str(meta.get("model", ""))
                intent = str(meta.get("intent", ""))
                lang = str(meta.get("language_hint", ""))
                if prov or intent:
                    pills = []
                    if prov:
                        pills.append(status_pill(f"{prov.capitalize()}: {mdl}", "blue"))
                    if intent:
                        pills.append(status_pill(intent, "green" if meta.get("corpus_verified") else "amber"))
                    if lang:
                        pills.append(status_pill(lang, "blue"))
                    st.markdown(" ".join(pills), unsafe_allow_html=True)

                st.markdown(msg.content)

                citations = meta.get("citations") or []
                if isinstance(citations, list) and citations:
                    _render_citations_block(citations, msg.id)

                # Functional Message Actions: Copy & Regenerate
                act_c1, act_c2, _ = st.columns([0.16, 0.20, 0.64])
                with act_c1:
                    with st.popover("📋 Copy", use_container_width=True):
                        st.caption("Copy response Markdown:")
                        st.code(msg.content, language="markdown")
                with act_c2:
                    is_last_assistant = idx == len(messages) - 1
                    if is_last_assistant:
                        if st.button("↻ Regenerate", key=f"regen_{msg.id}", use_container_width=True):
                            st.session_state["trigger_regenerate"] = True
                            st.rerun()

    # Handle queued prompt from Suggested Questions
    queued_prompt = st.session_state.pop("queued_prompt", None)
    if queued_prompt:
        _execute_prompt(service, conv_id, queued_prompt, st.session_state.get("active_category"))

    # Handle Regenerate action
    if st.session_state.pop("trigger_regenerate", False):
        with st.chat_message("assistant", avatar="⚖️"):
            stream_box = st.empty()
            stream_box.markdown("*Regenerating response...*")
            try:
                res = service.regenerate_last_response(
                    conversation_id=conv_id,
                    category_override=st.session_state.get("active_category"),
                    stream_callback=lambda p: stream_box.markdown(p + " ▌"),
                )
                if res:
                    stream_box.markdown(res.answer)
                st.rerun()
            except Exception as exc:
                stream_box.empty()
                st.error(f"Regenerate failed: {exc}")

    # Selected-engine status strip directly above composer
    st.caption(
        f"Active Engine Mode: **{settings.provider_mode.capitalize()}** · "
        f"Attach a PDF in the composer to index into **{LEGAL_CATEGORIES.get(active_cat or 'consumer_protection', {}).get('label')}**."
    )

    # Chat Composer with multiline input, Enter-to-send, and PDF attachment
    user_submission = st.chat_input(
        "Ask about consumer, tenant, student, or leave rights — or any general/educational question...",
        accept_file=True,
        file_type=["pdf"],
        key="ws_chat_input",
    )

    if user_submission is not None:
        prompt_text = ""
        uploaded_files = []
        if isinstance(user_submission, str):
            prompt_text = user_submission.strip()
        else:
            prompt_text = (getattr(user_submission, "text", "") or "").strip()
            uploaded_files = getattr(user_submission, "files", []) or []

        target_cat = st.session_state.get("active_category") or "consumer_protection"
        for up in uploaded_files:
            try:
                with st.spinner(f"Indexing attached PDF '{up.name}' into {LEGAL_CATEGORIES[target_cat]['label']}..."):
                    rec = service.upload_document(
                        data=up.getvalue(),
                        filename=up.name,
                        category=target_cat,
                        is_verified=False,
                        verification_note="Attached directly in chat composer (unverified).",
                    )
                st.toast(f"Indexed {rec.filename} ({rec.clause_count} clauses)", icon="✅")
            except (PDFProcessingError, Exception) as exc:
                st.error(f"Failed to index '{up.name}': {exc}")

        if prompt_text:
            _execute_prompt(service, conv_id, prompt_text, st.session_state.get("active_category"))
        elif uploaded_files:
            st.rerun()
