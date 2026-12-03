"""About page summarizing CSE276 architecture, corpus readiness, and safeguards."""

from __future__ import annotations

import streamlit as st

from backend.api import LegalMateService
from config.settings import LEGAL_CATEGORIES
from frontend.components.ui_helpers import render_brand_header, render_disclaimer_banner


def render_about_view(service: LegalMateService) -> None:
    """Render project overview, pipeline architecture, and corpus coverage."""
    render_brand_header("About LegalMateAI — CSE276 Artificial Intelligence Foundations")
    render_disclaimer_banner()

    c1, c2 = st.columns(2, gap="large")
    with c1:
        with st.container(border=True):
            st.markdown("### 🎯 Project Purpose")
            st.write(
                "LegalMateAI is a multilingual rights-awareness assistant designed to explain "
                "supported consumer protection, tenancy/rental, student grievance, and workplace leave "
                "provisions in plain language with verifiable clause-level citations—while remaining "
                "capable as an everyday practical, educational, and conversational AI assistant."
            )
            st.markdown("### 🛡️ Legal Guardrails")
            st.markdown(
                "- Citations are anchored strictly to retrieved chunk metadata (`filename`, `section/clause`, `page`).\n"
                "- Quotes and page numbers are validated against retrieved source text.\n"
                "- Case-specific outcome predictions and live dispute judgments are politely declined.\n"
                "- Unverified user uploads are clearly labeled as unverified unless confirmed."
            )
    with c2:
        with st.container(border=True):
            st.markdown("### ⚙️ Unified Request Pipeline")
            st.markdown(
                "1. **Conversation Memory** — Isolated per-thread short-term context.\n"
                "2. **Intent Classifier (P1–P6)** — Semantic + multilingual routing.\n"
                "3. **Legal RAG / General Path** — Clause-level ChromaDB retrieval only for legal domains.\n"
                "4. **Guardrail Layer** — Ongoing-dispute refusal & untrusted PDF isolation.\n"
                "5. **Unified Provider Adapter** — Shared execution across Gemini & Ollama.\n"
                "6. **Citation Validator & Formatter** — Exact source verification + 6-part guidance."
            )

    st.markdown("### 📊 Knowledge Corpus Readiness")
    summary = service.get_category_summary()
    cols = st.columns(4)
    for col, (cat_key, meta) in zip(cols, LEGAL_CATEGORIES.items()):
        stats = summary.get(cat_key, {"documents": 0, "verified_documents": 0, "clauses": 0})
        with col:
            with st.container(border=True):
                st.markdown(f"**{meta['label']}**")
                st.metric("Indexed PDFs", stats["documents"])
                st.caption(
                    f"Verified: {stats['verified_documents']} · Clauses: {stats['clauses']}"
                )
