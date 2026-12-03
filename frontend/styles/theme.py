"""Premium SaaS Light & Dark theme CSS for LegalMateAI."""

from __future__ import annotations


def get_theme_css(theme: str = "light") -> str:
    """Return custom CSS with restrained gradients, glass surfaces, cards, and full widget contrast."""
    is_dark = theme == "dark"

    if is_dark:
        bg_primary = "#0B1120"
        bg_secondary = "#111827"
        bg_surface = "rgba(17, 24, 39, 0.85)"
        bg_card = "#162033"
        bg_input = "#0F172A"
        bg_user_msg = "linear-gradient(135deg, #1E40AF 0%, #1D4ED8 100%)"
        bg_assistant_msg = "#162033"
        text_primary = "#F8FAFC"
        text_secondary = "#CBD5E1"
        text_muted = "#94A3B8"
        border_color = "rgba(148, 163, 184, 0.22)"
        accent = "#3B82F6"
        accent_hover = "#2563EB"
        accent_soft = "rgba(59, 130, 246, 0.18)"
        shadow = "0 10px 30px rgba(2, 6, 23, 0.45)"
        disclaimer_bg = "rgba(30, 58, 138, 0.32)"
        disclaimer_border = "rgba(96, 165, 250, 0.35)"
        secondary_btn_bg = "#1E293B"
        secondary_btn_text = "#F8FAFC"
    else:
        bg_primary = "#F6F8FC"
        bg_secondary = "#FFFFFF"
        bg_surface = "rgba(255, 255, 255, 0.92)"
        bg_card = "#FFFFFF"
        bg_input = "#F8FAFC"
        bg_user_msg = "linear-gradient(135deg, #1D4ED8 0%, #2563EB 100%)"
        bg_assistant_msg = "#FFFFFF"
        text_primary = "#0F172A"
        text_secondary = "#334155"
        text_muted = "#64748B"
        border_color = "rgba(15, 23, 42, 0.11)"
        accent = "#2563EB"
        accent_hover = "#1D4ED8"
        accent_soft = "rgba(37, 99, 235, 0.09)"
        shadow = "0 8px 24px rgba(15, 23, 42, 0.06)"
        disclaimer_bg = "linear-gradient(90deg, rgba(239, 246, 255, 0.98), rgba(240, 249, 255, 0.98))"
        disclaimer_border = "rgba(37, 99, 235, 0.24)"
        secondary_btn_bg = "#FFFFFF"
        secondary_btn_text = "#0F172A"

    return f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@600;700;800&display=swap');

:root {{
    --lm-bg-primary: {bg_primary};
    --lm-bg-secondary: {bg_secondary};
    --lm-bg-surface: {bg_surface};
    --lm-bg-card: {bg_card};
    --lm-bg-input: {bg_input};
    --lm-text-primary: {text_primary};
    --lm-text-secondary: {text_secondary};
    --lm-text-muted: {text_muted};
    --lm-border: {border_color};
    --lm-accent: {accent};
    --lm-accent-hover: {accent_hover};
    --lm-accent-soft: {accent_soft};
    --lm-shadow: {shadow};
}}

html, body, [class*="css"] {{
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    color: var(--lm-text-primary);
}}

.stApp, [data-testid="stAppViewContainer"] {{
    background: var(--lm-bg-primary) !important;
    color: var(--lm-text-primary) !important;
}}

[data-testid="stHeader"] {{
    background: transparent !important;
}}

/* Enforce crisp typography & high contrast across all Streamlit markdown & widget labels */
h1, h2, h3, h4, h5, h6, .lm-display-title {{
    font-family: 'Plus Jakarta Sans', 'Inter', sans-serif !important;
    letter-spacing: -0.02em;
    color: var(--lm-text-primary) !important;
}}

[data-testid="stMarkdownContainer"] p,
[data-testid="stMarkdownContainer"] li,
[data-testid="stMarkdownContainer"] span,
[data-testid="stWidgetLabel"] label,
[data-testid="stWidgetLabel"] p,
[data-testid="stRadio"] label,
[data-testid="stRadio"] p,
[data-testid="stCheckbox"] label,
[data-testid="stCheckbox"] p {{
    color: var(--lm-text-primary) !important;
}}

[data-testid="stCaptionContainer"],
[data-testid="stCaptionContainer"] p,
[data-testid="stCaptionContainer"] span {{
    color: var(--lm-text-secondary) !important;
}}

/* Subtle ambient top gradient */
.stApp::before {{
    content: "";
    position: fixed;
    top: 0;
    left: 0;
    right: 0;
    height: 280px;
    background: radial-gradient(ellipse at 50% -20%, rgba(37, 99, 235, 0.11), transparent 70%);
    pointer-events: none;
    z-index: 0;
}}

/* Sidebar Styling */
section[data-testid="stSidebar"] {{
    background: var(--lm-bg-secondary) !important;
    border-right: 1px solid var(--lm-border);
}}

section[data-testid="stSidebar"] * {{
    color: var(--lm-text-primary);
}}

/* Bordered containers styled as crisp SaaS cards */
[data-testid="stVerticalBlockBorderWrapper"] > div {{
    background: var(--lm-bg-card);
    border-color: var(--lm-border) !important;
    border-radius: 16px !important;
    box-shadow: var(--lm-shadow);
}}

/* Inputs, Textareas, Selectboxes */
[data-baseweb="input"] > div,
[data-baseweb="base-input"],
[data-baseweb="select"] > div {{
    background-color: var(--lm-bg-input) !important;
    border-color: var(--lm-border) !important;
    color: var(--lm-text-primary) !important;
    border-radius: 10px !important;
}}

[data-baseweb="input"] input,
[data-baseweb="select"] span,
[data-baseweb="select"] div {{
    color: var(--lm-text-primary) !important;
}}

/* Main container spacing */
.main .block-container {{
    max-width: 1080px;
    padding-top: 1.5rem;
    padding-bottom: 5rem;
}}

/* Brand Header & Glass Cards */
.lm-glass-card {{
    background: var(--lm-bg-surface);
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    border: 1px solid var(--lm-border);
    border-radius: 16px;
    padding: 1.25rem 1.4rem;
    box-shadow: var(--lm-shadow);
    transition: transform 0.2s ease, box-shadow 0.2s ease, border-color 0.2s ease;
}}

.lm-glass-card:hover {{
    border-color: rgba(37, 99, 235, 0.3);
}}

.lm-hero-banner {{
    background: linear-gradient(135deg, rgba(37, 99, 235, 0.10) 0%, rgba(14, 165, 233, 0.08) 100%);
    border: 1px solid var(--lm-border);
    border-radius: 20px;
    padding: 1.65rem 1.9rem;
    margin-bottom: 1.15rem;
    box-shadow: var(--lm-shadow);
}}

.lm-tagline {{
    display: inline-block;
    font-size: 0.85rem;
    font-weight: 600;
    color: var(--lm-accent);
    background: var(--lm-accent-soft);
    padding: 0.3rem 0.75rem;
    border-radius: 999px;
    margin-top: 0.35rem;
}}

.lm-disclaimer-bar {{
    background: {disclaimer_bg};
    border: 1px solid {disclaimer_border};
    border-radius: 12px;
    padding: 0.65rem 1rem;
    font-size: 0.84rem;
    color: var(--lm-text-secondary);
    margin-bottom: 1rem;
    display: flex;
    align-items: center;
    gap: 0.6rem;
}}

/* Status Pills */
.lm-pill {{
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    padding: 0.24rem 0.66rem;
    border-radius: 999px;
    font-size: 0.75rem;
    font-weight: 600;
    border: 1px solid var(--lm-border);
    background: var(--lm-bg-card);
    color: var(--lm-text-secondary);
}}

.lm-pill-green {{
    background: rgba(16, 185, 129, 0.12);
    color: #059669;
    border-color: rgba(16, 185, 129, 0.28);
}}

.lm-pill-amber {{
    background: rgba(245, 158, 11, 0.14);
    color: #B45309;
    border-color: rgba(245, 158, 11, 0.30);
}}

.lm-pill-red {{
    background: rgba(239, 68, 68, 0.12);
    color: #DC2626;
    border-color: rgba(239, 68, 68, 0.28);
}}

.lm-pill-blue {{
    background: rgba(37, 99, 235, 0.12);
    color: #2563EB;
    border-color: rgba(37, 99, 235, 0.28);
}}

/* Chat Bubbles */
.lm-msg-user {{
    background: {bg_user_msg};
    color: #FFFFFF;
    padding: 0.9rem 1.15rem;
    border-radius: 16px 16px 4px 16px;
    box-shadow: 0 4px 14px rgba(37, 99, 235, 0.18);
    margin: 0.35rem 0;
    line-height: 1.55;
}}

.lm-msg-assistant {{
    background: {bg_assistant_msg};
    color: var(--lm-text-primary);
    border: 1px solid var(--lm-border);
    padding: 1rem 1.25rem;
    border-radius: 16px 16px 16px 4px;
    box-shadow: var(--lm-shadow);
    margin: 0.35rem 0;
    line-height: 1.6;
}}

.lm-citation-card {{
    background: var(--lm-bg-card);
    border: 1px solid var(--lm-border);
    border-left: 4px solid var(--lm-accent);
    border-radius: 10px;
    padding: 0.75rem 0.95rem;
    margin-top: 0.45rem;
    font-size: 0.86rem;
    color: var(--lm-text-primary);
}}

/* Primary & Secondary Buttons */
.stButton > button {{
    border-radius: 10px !important;
    border: 1px solid var(--lm-border) !important;
    background-color: {secondary_btn_bg} !important;
    color: {secondary_btn_text} !important;
    font-weight: 600 !important;
    transition: all 0.18s ease !important;
}}

.stButton > button[kind="primary"] {{
    background: linear-gradient(135deg, var(--lm-accent) 0%, var(--lm-accent-hover) 100%) !important;
    color: #FFFFFF !important;
    border-color: transparent !important;
    box-shadow: 0 4px 12px rgba(37, 99, 235, 0.22);
}}

.stButton > button[kind="primary"] p,
.stButton > button[kind="primary"] span {{
    color: #FFFFFF !important;
}}

.stButton > button:disabled {{
    opacity: 0.55 !important;
}}

.stButton > button:hover:not(:disabled) {{
    transform: translateY(-1px);
    border-color: var(--lm-accent) !important;
}}

/* Responsive adjustments */
@media (max-width: 768px) {{
    .main .block-container {{
        padding-left: 0.85rem;
        padding-right: 0.85rem;
        padding-top: 1rem;
    }}
    .lm-hero-banner {{
        padding: 1.2rem 1.1rem;
    }}
}}
</style>
"""
