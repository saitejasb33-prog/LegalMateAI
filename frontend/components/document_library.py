"""Document Library & Knowledge Corpus Management Dashboard."""

from __future__ import annotations

import streamlit as st

from backend.api import LegalMateService
from config.settings import LEGAL_CATEGORIES
from frontend.components.ui_helpers import render_disclaimer_banner, status_pill
from rag.pdf_processor import PDFProcessingError


def render_document_library(service: LegalMateService) -> None:
    """Render PDF upload, category readiness, clause inspection, re-index, and delete controls."""
    st.markdown("## 📚 Document Library & Legal Corpus")
    st.caption(
        "Upload verified statutes, regulations, or policy PDFs into one of the four supported legal domains. "
        "User-uploaded files are marked as unverified unless you explicitly confirm verification."
    )
    render_disclaimer_banner()

    # Category Summary Cards (with explicit empty-state messaging)
    summary = service.get_category_summary()
    cols = st.columns(4)
    for col, (cat_key, meta) in zip(cols, LEGAL_CATEGORIES.items()):
        stats = summary.get(cat_key, {"documents": 0, "verified_documents": 0, "clauses": 0})
        with col:
            with st.container(border=True):
                st.markdown(f"**{meta['label']}**")
                st.metric("Documents", stats["documents"])
                if stats["documents"] == 0:
                    st.markdown(status_pill("Empty Corpus", "amber"), unsafe_allow_html=True)
                    st.caption("Upload a PDF below to enable grounded answers.")
                else:
                    st.markdown(
                        status_pill(f"{stats['clauses']} clauses · {stats['verified_documents']} verified", "green"),
                        unsafe_allow_html=True,
                    )

    st.markdown("---")

    # Upload & Ingestion Panel
    with st.container(border=True):
        st.markdown("### ⬆️ Upload & Index Legal PDF")
        u_col1, u_col2 = st.columns([0.55, 0.45])
        with u_col1:
            uploaded_file = st.file_uploader(
                "Select a PDF document (text-selectable PDF, max 25 MB)",
                type=["pdf"],
                key="lib_pdf_uploader",
            )
        with u_col2:
            cat_keys = list(LEGAL_CATEGORIES.keys())
            selected_cat = st.selectbox(
                "Legal Category",
                options=cat_keys,
                format_func=lambda k: LEGAL_CATEGORIES[k]["label"],
                key="lib_upload_category",
            )
            is_verified = st.checkbox(
                "Mark as Verified Official Source (jurisdiction, issuing authority & currency checked)",
                value=False,
                key="lib_upload_verified",
            )
            ver_note = st.text_input(
                "Verification / Issuing Authority Note (optional)",
                placeholder="e.g., Central Act 2019 / University Circular 2025",
                key="lib_upload_ver_note",
            )

        if st.button("Ingest & Index PDF", type="primary", disabled=uploaded_file is None, key="lib_ingest_btn"):
            if uploaded_file is not None:
                try:
                    with st.spinner(f"Extracting clauses and indexing '{uploaded_file.name}' into ChromaDB..."):
                        rec = service.upload_document(
                            data=uploaded_file.getvalue(),
                            filename=uploaded_file.name,
                            category=selected_cat,
                            is_verified=is_verified,
                            verification_note=ver_note,
                        )
                    st.success(
                        f"Indexed **{rec.filename}** ({rec.page_count} page(s), {rec.clause_count} clause chunks) "
                        f"under **{LEGAL_CATEGORIES[rec.category]['label']}**."
                    )
                    st.rerun()
                except (PDFProcessingError, ValueError) as exc:
                    st.error(f"Ingestion failed: {exc}")
                except Exception as exc:
                    st.error(f"Unexpected error during ingestion: {exc}")

    st.markdown("---")

    # Indexed Documents Filter & List
    f_col1, f_col2 = st.columns([0.4, 0.6])
    with f_col1:
        filter_options = ["all"] + list(LEGAL_CATEGORIES.keys())
        cat_filter = st.selectbox(
            "Filter by Category",
            options=filter_options,
            format_func=lambda k: "All Categories" if k == "all" else LEGAL_CATEGORIES[k]["label"],
            key="lib_cat_filter",
        )

    docs = service.list_documents(category=None if cat_filter == "all" else cat_filter)
    st.markdown(f"### 📄 Indexed Documents ({len(docs)})")

    if not docs:
        st.info(
            "No documents are currently indexed for this filter. "
            "Upload a verified legal or institutional policy PDF above to enable exact clause-level RAG citations."
        )
        return

    for doc in docs:
        cat_label = LEGAL_CATEGORIES.get(doc.category, {}).get("label", doc.category)
        is_official = doc.source_status == "verified_official"
        ver_badge = status_pill("Verified Official Source", "green") if is_official else status_pill("User-Uploaded (Unverified)", "amber")
        status_badge = status_pill(f"Status: {doc.status.upper()}", "blue")

        with st.container(border=True):
            top_l, top_r = st.columns([0.68, 0.32])
            with top_l:
                st.markdown(f"**{doc.filename}**  ·  `{cat_label}`")
                st.markdown(f"{ver_badge} {status_badge}", unsafe_allow_html=True)
                st.caption(
                    f"Pages: **{doc.page_count}** · Extracted Clauses: **{doc.clause_count}** · "
                    f"ID: `{doc.doc_id}` · Ingested: {doc.ingested_at[:19].replace('T', ' ')} UTC"
                )
                if doc.verification_note:
                    st.caption(f"Source Note: {doc.verification_note}")
            with top_r:
                b1, b2, b3 = st.columns(3)
                with b1:
                    if st.button("🔄 Re-index", key=f"reindex_{doc.doc_id}", use_container_width=True):
                        try:
                            with st.spinner("Re-indexing document..."):
                                service.reindex_document(doc.doc_id)
                            st.success("Re-indexed successfully.")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Re-index failed: {exc}")
                with b2:
                    toggle_lbl = "Unverify" if is_official else "Verify"
                    if st.button(f"✓ {toggle_lbl}", key=f"verify_{doc.doc_id}", use_container_width=True):
                        try:
                            with st.spinner("Updating verification metadata..."):
                                service.update_document_verification(
                                    doc.doc_id,
                                    is_verified=not is_official,
                                    verification_note=doc.verification_note,
                                )
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Update failed: {exc}")
                with b3:
                    if st.button("🗑️ Delete", key=f"delete_{doc.doc_id}", use_container_width=True):
                        service.delete_document(doc.doc_id)
                        st.success(f"Removed '{doc.filename}' and its ChromaDB vector records.")
                        st.rerun()

            # Clause & Metadata Inspector
            with st.expander(f"Inspect Extracted Clauses & Metadata ({doc.clause_count})"):
                clauses = service.get_document_clauses(doc.doc_id)
                if not clauses:
                    st.caption("No clause index records found.")
                else:
                    max_show = min(len(clauses), 50)
                    st.caption(f"Showing {max_show} of {len(clauses)} extracted clause chunks.")
                    for c in clauses[:max_show]:
                        meta_flag = "Complete" if c.metadata_complete else "Incomplete (No explicit clause header)"
                        st.markdown(
                            f"**{c.section_clause}** · Page `{c.page_range or c.page_number}` · "
                            f"Metadata: *{meta_flag}*"
                        )
                        if c.heading:
                            st.caption(f"Heading: {c.heading}")
                        st.code(c.text, language=None)
