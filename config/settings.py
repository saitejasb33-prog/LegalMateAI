"""Central configuration and runtime settings persistence for LegalMateAI."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
import secrets
from typing import Dict, List, Optional

from dotenv import dotenv_values, load_dotenv, set_key, unset_key

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"
CONFIG_DIR = BASE_DIR / "config"
RUNTIME_SETTINGS_PATH = Path(
    os.getenv("LEGALMATE_RUNTIME_SETTINGS_PATH") or (CONFIG_DIR / ".runtime_settings.json")
)

DATA_DIR = Path(os.getenv("LEGALMATE_DATA_DIR") or (BASE_DIR / "data"))
RAW_DOCS_DIR = DATA_DIR / "raw_docs"
DEFAULT_CORPUS_DIR = BASE_DIR / "default_corpus"
PROCESSED_DIR = DATA_DIR / "processed"
CONVERSATIONS_DIR = DATA_DIR / "conversations"
AUTH_DIR = DATA_DIR / "auth"
AUTH_DB_PATH = AUTH_DIR / "users.db"
USERS_DATA_DIR = DATA_DIR / "users"
BACKEND_SECRETS_DIR = BASE_DIR / "backend" / "secrets"
DEFAULT_GROK_KEY_PATH = BACKEND_SECRETS_DIR / "grok.key"
CHROMA_DIR = Path(os.getenv("LEGALMATE_CHROMA_DIR") or (BASE_DIR / "chroma_db"))
CLAUSES_INDEX_PATH = PROCESSED_DIR / "clauses_index.json"
DOCUMENTS_REGISTRY_PATH = PROCESSED_DIR / "documents_registry.json"

LEGAL_CATEGORIES: Dict[str, Dict[str, str]] = {
    "consumer_protection": {
        "label": "Consumer Rights",
        "short_label": "Consumer Protection",
        "description": "Consumer protection provisions, refunds, defective goods, and unfair trade practices.",
        "icon": "shopping-bag",
    },
    "tenant_rental": {
        "label": "Tenant Rights",
        "short_label": "Tenant / Rental",
        "description": "Tenancy legislation, security deposit rules, eviction notice rules, and rental agreements.",
        "icon": "home",
    },
    "student_grievance": {
        "label": "Student Grievances",
        "short_label": "Student Grievance",
        "description": "Student grievance redressal regulations, fee refunds, and original document retention rules.",
        "icon": "graduation-cap",
    },
    "workplace_leave": {
        "label": "Workplace Leave",
        "short_label": "Workplace Leave",
        "description": "Workplace leave policies, medical/maternity leave, casual/earned leave entitlements.",
        "icon": "briefcase",
    },
}

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
SUPPORTED_GEMINI_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-3.6-flash",
    "gemini-3.7-flash",
    "gemini-3.1-flash-lite",
]
DEPRECATED_GEMINI_MODELS = {
    "gemini-2.5-flash",
    "gemini-2.5-pro",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash",
}
DEFAULT_OLLAMA_URL = "http://localhost:11434"
DEFAULT_EMBEDDING_MODEL = "all-MiniLM-L6-v2"


def ensure_directories() -> None:
    """Create all required local data and storage directories if missing."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    for cat in LEGAL_CATEGORIES:
        (RAW_DOCS_DIR / cat).mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    CONVERSATIONS_DIR.mkdir(parents=True, exist_ok=True)
    AUTH_DIR.mkdir(parents=True, exist_ok=True)
    USERS_DATA_DIR.mkdir(parents=True, exist_ok=True)
    CHROMA_DIR.mkdir(parents=True, exist_ok=True)


@dataclass
class AppSettings:
    """Mutable runtime settings persisted locally (excluding secret API keys)."""

    provider_mode: str = "automatic"  # automatic | gemini | ollama
    gemini_model: str = DEFAULT_GEMINI_MODEL
    ollama_base_url: str = DEFAULT_OLLAMA_URL
    ollama_model: str = ""
    embedding_model: str = DEFAULT_EMBEDDING_MODEL
    similarity_threshold: float = 0.32
    top_k: int = 5
    max_upload_mb: int = 25
    theme: str = "light"  # light | dark
    onboarding_completed: bool = False
    gemini_key_validated: bool = False
    allow_cloud_doc_context: bool = True
    extra: Dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "AppSettings":
        valid_fields = {f.name for f in cls.__dataclass_fields__.values()}
        filtered = {k: v for k, v in data.items() if k in valid_fields}
        return cls(**filtered)


class SettingsManager:
    """Manages loading and saving server-side settings and API secrets safely."""

    def __init__(
        self,
        env_path: Path = ENV_PATH,
        runtime_path: Path = RUNTIME_SETTINGS_PATH,
        grok_key_path: Optional[Path] = None,
    ) -> None:
        self.env_path = env_path
        self.runtime_path = runtime_path
        self.grok_key_path = (
            grok_key_path
            if grok_key_path is not None
            else (DEFAULT_GROK_KEY_PATH if env_path == ENV_PATH else env_path.parent / "grok.key")
        )
        ensure_directories()
        if self.env_path.exists():
            load_dotenv(self.env_path, override=False)

    def load_settings(self) -> AppSettings:
        """Load persisted settings merged with environment defaults."""
        if self.env_path.exists():
            load_dotenv(self.env_path, override=False)

        data: dict = {}
        if self.runtime_path.exists():
            try:
                data = json.loads(self.runtime_path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                data = {}

        # Environment fallbacks when runtime setting is not explicitly stored
        env_vals = dotenv_values(self.env_path) if self.env_path.exists() else {}
        if "provider_mode" not in data:
            mode = os.getenv("AI_PROVIDER_MODE") or env_vals.get("AI_PROVIDER_MODE")
            if mode in {"automatic", "gemini", "ollama"}:
                data["provider_mode"] = mode
        if "gemini_model" not in data:
            gm = os.getenv("GEMINI_MODEL") or env_vals.get("GEMINI_MODEL")
            if gm:
                data["gemini_model"] = gm
        if "ollama_base_url" not in data:
            ou = os.getenv("OLLAMA_BASE_URL") or env_vals.get("OLLAMA_BASE_URL")
            if ou:
                data["ollama_base_url"] = ou
        if "ollama_model" not in data:
            om = os.getenv("OLLAMA_MODEL") or env_vals.get("OLLAMA_MODEL")
            if om:
                data["ollama_model"] = om
        if "embedding_model" not in data:
            em = os.getenv("EMBEDDING_MODEL") or env_vals.get("EMBEDDING_MODEL")
            if em:
                data["embedding_model"] = em
        if "theme" not in data:
            th = os.getenv("APP_THEME") or env_vals.get("APP_THEME")
            if th in {"light", "dark"}:
                data["theme"] = th

        if data.get("gemini_model") in DEPRECATED_GEMINI_MODELS:
            data["gemini_model"] = DEFAULT_GEMINI_MODEL

        return AppSettings.from_dict(data)

    def save_settings(self, settings: AppSettings) -> None:
        """Persist non-secret runtime settings locally."""
        self.runtime_path.parent.mkdir(parents=True, exist_ok=True)
        self.runtime_path.write_text(
            json.dumps(settings.to_dict(), indent=2),
            encoding="utf-8",
        )

    def get_gemini_api_key(self) -> str:
        """Retrieve the Gemini API key from environment or local .env (server-side only)."""
        if self.env_path.exists():
            vals = dotenv_values(self.env_path)
            env_key = vals.get("GEMINI_API_KEY") or ""
            if env_key and env_key != "your_gemini_api_key_here":
                return env_key.strip()
        os_key = os.getenv("GEMINI_API_KEY", "").strip()
        if os_key and os_key != "your_gemini_api_key_here":
            return os_key
        return ""

    def set_gemini_api_key(self, api_key: str) -> None:
        """Persist the Gemini API key to local .env and update process environment."""
        cleaned = api_key.strip()
        if not cleaned:
            self.clear_gemini_api_key()
            return
        if not self.env_path.exists():
            self.env_path.write_text("", encoding="utf-8")
        set_key(str(self.env_path), "GEMINI_API_KEY", cleaned)
        os.environ["GEMINI_API_KEY"] = cleaned

    def clear_gemini_api_key(self) -> None:
        """Remove stored Gemini API key from .env and process environment."""
        if self.env_path.exists():
            unset_key(str(self.env_path), "GEMINI_API_KEY")
        os.environ.pop("GEMINI_API_KEY", None)

    def has_valid_initial_config(self) -> bool:
        """Return True if first-run onboarding was completed and at least one provider is configured."""
        settings = self.load_settings()
        if not settings.onboarding_completed:
            return False
        has_gemini = bool(self.get_gemini_api_key())
        has_ollama = bool(settings.ollama_model)
        return has_gemini or has_ollama

    @staticmethod
    def mask_api_key(api_key: Optional[str]) -> str:
        """Return a safe masked representation of an API key for UI status display."""
        if not api_key:
            return "Not configured"
        if len(api_key) <= 8:
            return "••••••••"
        return f"{api_key[:4]}••••{api_key[-4:]}"

    def get_auth_secret(self) -> str:
        """Return or auto-generate a server-side session signing secret in .env."""
        if self.env_path.exists():
            vals = dotenv_values(self.env_path)
            existing = (vals.get("AUTH_SECRET_KEY") or "").strip()
            if existing and existing != "replace_with_random_secret_key":
                return existing
        env_secret = os.getenv("AUTH_SECRET_KEY", "").strip()
        if env_secret and env_secret != "replace_with_random_secret_key":
            return env_secret
        generated = secrets.token_urlsafe(32)
        if not self.env_path.exists():
            self.env_path.write_text("", encoding="utf-8")
        set_key(str(self.env_path), "AUTH_SECRET_KEY", generated)
        os.environ["AUTH_SECRET_KEY"] = generated
        return generated

    def get_google_oauth_config(self) -> Dict[str, object]:
        """Inspect Google OAuth environment configuration without exposing secrets."""
        vals = dotenv_values(self.env_path) if self.env_path.exists() else {}
        client_id = (os.getenv("GOOGLE_CLIENT_ID") or vals.get("GOOGLE_CLIENT_ID") or "").strip()
        client_secret = (os.getenv("GOOGLE_CLIENT_SECRET") or vals.get("GOOGLE_CLIENT_SECRET") or "").strip()
        redirect_uri = (
            os.getenv("GOOGLE_REDIRECT_URI")
            or vals.get("GOOGLE_REDIRECT_URI")
            or "http://localhost:8000/api/auth/google/callback"
        ).strip()

        placeholder_ids = {"", "your_google_oauth_client_id", "your_google_client_id_here"}
        placeholder_secrets = {"", "your_google_oauth_client_secret", "your_google_client_secret_here"}

        missing: List[str] = []
        if client_id in placeholder_ids:
            missing.append("GOOGLE_CLIENT_ID")
        if client_secret in placeholder_secrets:
            missing.append("GOOGLE_CLIENT_SECRET")

        return {
            "configured": len(missing) == 0,
            "client_id": "" if client_id in placeholder_ids else client_id,
            "client_secret": "" if client_secret in placeholder_secrets else client_secret,
            "redirect_uri": redirect_uri,
            "missing_env_vars": missing,
        }

    def get_default_grok_config(self) -> Dict[str, str]:
        """Load server-side default Grok fallback credentials (never exposed to frontend)."""
        api_key = ""
        if self.grok_key_path.exists():
            try:
                api_key = self.grok_key_path.read_text(encoding="utf-8").strip()
            except OSError:
                api_key = ""

        vals = dotenv_values(self.env_path) if self.env_path.exists() else {}
        if not api_key:
            env_key = (vals.get("GROK_API_KEY") or "").strip()
            if env_key and env_key != "your_grok_api_key_here":
                api_key = env_key
        if not api_key and self.env_path == ENV_PATH:
            os_key = os.getenv("GROK_API_KEY", "").strip()
            if os_key and os_key != "your_grok_api_key_here":
                api_key = os_key

        base_url = (vals.get("GROK_BASE_URL") or os.getenv("GROK_BASE_URL") or "").strip()
        model = (vals.get("GROK_MODEL") or os.getenv("GROK_MODEL") or "").strip()
        return {
            "api_key": api_key,
            "base_url": base_url,
            "model": model,
        }
