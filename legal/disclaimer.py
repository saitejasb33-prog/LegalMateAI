"""Official LegalMateAI legal information disclaimer."""

LEGAL_DISCLAIMER_TEXT = (
    "LegalMateAI provides general legal information and awareness for educational purposes. "
    "It does not provide professional legal advice or replace a qualified lawyer."
)


def get_disclaimer_markdown(compact: bool = False) -> str:
    """Return formatted disclaimer text for UI banners or response footers."""
    if compact:
        return f"*{LEGAL_DISCLAIMER_TEXT}*"
    return f"> **Disclaimer:** {LEGAL_DISCLAIMER_TEXT}"
