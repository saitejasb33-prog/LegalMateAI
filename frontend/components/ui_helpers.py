"""Shared UI rendering helpers for LegalMateAI."""

from __future__ import annotations

import base64
import html
from pathlib import Path
from typing import Optional

import streamlit as st

from legal.disclaimer import LEGAL_DISCLAIMER_TEXT

LOGO_PATH = Path(__file__).resolve().parent.parent / "assets" / "logo.svg"


def get_logo_data_uri() -> str:
    """Return base64 data URI for the SVG brand logo."""
    if not LOGO_PATH.exists():
        return ""
    svg_bytes = LOGO_PATH.read_bytes()
    b64 = base64.b64encode(svg_bytes).decode("ascii")
    return f"data:image/svg+xml;base64,{b64}"


def render_brand_header(subtitle: str = "Know Your Rights. Understand the Law. Make Informed Decisions.") -> None:
    """Render branded LegalMateAI hero header."""
    logo_uri = get_logo_data_uri()
    img_html = (
        f'<img src="{logo_uri}" alt="LegalMateAI Logo" style="width:44px;height:44px;flex-shrink:0;" />'
        if logo_uri
        else ""
    )
    st.markdown(
        f"""
        <div class="lm-hero-banner">
            <div style="display:flex;align-items:center;gap:0.9rem;margin-bottom:0.5rem;">
                {img_html}
                <div>
                    <div class="lm-display-title" style="font-size:1.65rem;font-weight:800;line-height:1.15;">
                        LegalMateAI
                    </div>
                    <div style="font-size:0.86rem;color:var(--lm-text-secondary);font-weight:500;">
                        Legal Rights &amp; Consumer Awareness Assistant
                    </div>
                </div>
            </div>
            <div class="lm-tagline">{html.escape(subtitle)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_disclaimer_banner() -> None:
    """Render persistent accessible legal information disclaimer."""
    st.markdown(
        f"""
        <div class="lm-disclaimer-bar" role="note" aria-label="Legal Disclaimer">
            <span style="font-size:1.05rem;">⚖️</span>
            <span><strong>Legal Information Notice:</strong> {html.escape(LEGAL_DISCLAIMER_TEXT)}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def status_pill(label: str, tone: str = "blue") -> str:
    """Return HTML span for a compact status pill."""
    cls = {
        "green": "lm-pill lm-pill-green",
        "amber": "lm-pill lm-pill-amber",
        "red": "lm-pill lm-pill-red",
        "blue": "lm-pill lm-pill-blue",
    }.get(tone, "lm-pill")
    return f'<span class="{cls}">{html.escape(label)}</span>'
