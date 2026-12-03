"""Secure user authentication, session tokens, Google OAuth 2.0, and per-user isolation."""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import smtplib
import sqlite3
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path
from typing import Dict, Optional, Tuple
from urllib.parse import urlencode

import bcrypt
import httpx
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from config.settings import AUTH_DB_PATH, SettingsManager, USERS_DATA_DIR

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")


class AuthError(RuntimeError):
    """Raised when authentication, registration, or token verification fails."""


@dataclass
class UserProfile:
    """Public-safe authenticated user record (never includes password hashes)."""

    id: str
    full_name: str
    email: str
    auth_provider: str  # "email" | "google"
    avatar_url: str
    created_at: str
    updated_at: str

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class UserPreferences:
    """Per-user appearance and chat preferences persisted in isolated user folder."""

    theme: str = "light"  # light | dark
    animations_enabled: bool = True
    reduced_motion: bool = False
    default_provider_mode: str = "automatic"  # automatic | gemini | ollama
    preferred_language: str = "Auto-detect"

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "UserPreferences":
        valid = {f.name for f in cls.__dataclass_fields__.values()}
        return cls(**{k: v for k, v in data.items() if k in valid})


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _utc_iso(dt: Optional[datetime] = None) -> str:
    return (dt or _utc_now()).isoformat()


class AuthService:
    """SQLite + bcrypt + signed-token authentication with real Google OAuth 2.0 support."""

    SESSION_SALT = "legalmate-session-v1"
    OAUTH_STATE_SALT = "legalmate-oauth-state-v1"

    def __init__(
        self,
        db_path: Path = AUTH_DB_PATH,
        users_dir: Path = USERS_DATA_DIR,
        settings_manager: Optional[SettingsManager] = None,
    ) -> None:
        self.db_path = Path(db_path)
        self.users_dir = Path(users_dir)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.users_dir.mkdir(parents=True, exist_ok=True)
        self.settings_manager = settings_manager or SettingsManager()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    full_name TEXT NOT NULL,
                    email TEXT NOT NULL UNIQUE,
                    password_hash TEXT,
                    auth_provider TEXT NOT NULL DEFAULT 'email',
                    google_sub TEXT,
                    avatar_url TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS password_resets (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    token_hash TEXT NOT NULL,
                    expires_at TEXT NOT NULL,
                    used INTEGER NOT NULL DEFAULT 0,
                    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
                )
                """
            )
            conn.commit()

    def _serializer(self, salt: str) -> URLSafeTimedSerializer:
        secret = self.settings_manager.get_auth_secret()
        return URLSafeTimedSerializer(secret_key=secret, salt=salt)

    @staticmethod
    def _normalize_email(email: str) -> str:
        return (email or "").strip().lower()

    @staticmethod
    def _validate_email(email: str) -> str:
        norm = AuthService._normalize_email(email)
        if not _EMAIL_RE.match(norm):
            raise AuthError("Please enter a valid email address.")
        return norm

    @staticmethod
    def _validate_password(password: str) -> None:
        if not password or len(password) < 8:
            raise AuthError("Password must be at least 8 characters long.")

    @staticmethod
    def _hash_password(password: str) -> str:
        return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

    @staticmethod
    def _verify_password(password: str, stored_hash: Optional[str]) -> bool:
        if not stored_hash:
            return False
        try:
            return bcrypt.checkpw(password.encode("utf-8"), stored_hash.encode("utf-8"))
        except Exception:
            return False

    @staticmethod
    def _row_to_profile(row: sqlite3.Row) -> UserProfile:
        return UserProfile(
            id=row["id"],
            full_name=row["full_name"],
            email=row["email"],
            auth_provider=row["auth_provider"],
            avatar_url=row["avatar_url"] or "",
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def register_email_user(
        self,
        full_name: str,
        email: str,
        password: str,
        confirm_password: str,
    ) -> UserProfile:
        """Register a new user with email and password validation."""
        name = " ".join((full_name or "").split())
        if len(name) < 2:
            raise AuthError("Full name must be at least 2 characters.")
        norm_email = self._validate_email(email)
        self._validate_password(password)
        if password != confirm_password:
            raise AuthError("Passwords do not match.")

        now = _utc_iso()
        user_id = f"usr_{uuid.uuid4().hex[:12]}"
        pw_hash = self._hash_password(password)

        try:
            with self._connect() as conn:
                conn.execute(
                    """
                    INSERT INTO users (id, full_name, email, password_hash, auth_provider, avatar_url, created_at, updated_at)
                    VALUES (?, ?, ?, ?, 'email', '', ?, ?)
                    """,
                    (user_id, name, norm_email, pw_hash, now, now),
                )
                conn.commit()
        except sqlite3.IntegrityError as exc:
            raise AuthError("An account with this email already exists.") from exc

        self.ensure_user_workspace(user_id)
        return self.get_user_by_id(user_id)  # type: ignore[return-value]

    def authenticate_email(self, email: str, password: str) -> UserProfile:
        """Verify email and password credentials."""
        norm_email = self._validate_email(email)
        if not password:
            raise AuthError("Password is required.")

        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE email = ?",
                (norm_email,),
            ).fetchone()

        if row is None:
            raise AuthError("Invalid email or password.")
        if row["auth_provider"] == "google" and not row["password_hash"]:
            raise AuthError(
                "This account was created with Google Sign-In. Use 'Continue with Google' to sign in."
            )
        if not self._verify_password(password, row["password_hash"]):
            raise AuthError("Invalid email or password.")

        self.ensure_user_workspace(row["id"])
        return self._row_to_profile(row)

    def create_session_token(self, user_id: str, remember_me: bool = False) -> Tuple[str, int]:
        """Issue signed session token and max_age seconds."""
        max_age = 30 * 24 * 3600 if remember_me else 24 * 3600
        token = self._serializer(self.SESSION_SALT).dumps({"uid": user_id, "rem": bool(remember_me)})
        return (token, max_age)

    def verify_session_token(self, token: Optional[str]) -> Optional[UserProfile]:
        """Validate session token and return the UserProfile if active."""
        if not token:
            return None
        try:
            data = self._serializer(self.SESSION_SALT).loads(token, max_age=30 * 24 * 3600)
            uid = data.get("uid")
            if not uid:
                return None
            return self.get_user_by_id(uid)
        except (BadSignature, SignatureExpired):
            return None

    def get_user_by_id(self, user_id: str) -> Optional[UserProfile]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return self._row_to_profile(row) if row else None

    def update_profile(
        self,
        user_id: str,
        full_name: str,
        avatar_url: Optional[str] = None,
    ) -> UserProfile:
        """Update authenticated user's full name and optional avatar URL."""
        name = " ".join((full_name or "").split())
        if len(name) < 2:
            raise AuthError("Full name must be at least 2 characters.")
        now = _utc_iso()
        with self._connect() as conn:
            if avatar_url is not None:
                conn.execute(
                    "UPDATE users SET full_name = ?, avatar_url = ?, updated_at = ? WHERE id = ?",
                    (name, avatar_url.strip(), now, user_id),
                )
            else:
                conn.execute(
                    "UPDATE users SET full_name = ?, updated_at = ? WHERE id = ?",
                    (name, now, user_id),
                )
            conn.commit()
        updated = self.get_user_by_id(user_id)
        if not updated:
            raise AuthError("User account not found.")
        return updated

    def change_password(
        self,
        user_id: str,
        current_password: str,
        new_password: str,
        confirm_password: str,
    ) -> None:
        """Verify current password (or allow setting initial password for OAuth users) and update hash."""
        self._validate_password(new_password)
        if new_password != confirm_password:
            raise AuthError("New passwords do not match.")

        with self._connect() as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            if row is None:
                raise AuthError("User account not found.")
            if row["password_hash"] and not self._verify_password(current_password, row["password_hash"]):
                raise AuthError("Current password is incorrect.")
            new_hash = self._hash_password(new_password)
            conn.execute(
                "UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?",
                (new_hash, _utc_iso(), user_id),
            )
            conn.commit()

    def request_password_reset(self, email: str) -> Dict[str, object]:
        """Generate a 15-minute password reset token and send via SMTP if configured."""
        norm_email = self._validate_email(email)
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM users WHERE email = ?", (norm_email,)).fetchone()

        if row is None:
            return {
                "accepted": True,
                "email_sent": False,
                "message": "If an account exists for that email, reset instructions have been prepared.",
                "dev_reset_token": None,
            }

        raw_token = secrets.token_urlsafe(24)
        token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
        expires_at = _utc_iso(_utc_now() + timedelta(minutes=15))

        with self._connect() as conn:
            conn.execute(
                "INSERT INTO password_resets (id, user_id, token_hash, expires_at, used) VALUES (?, ?, ?, ?, 0)",
                (f"rst_{uuid.uuid4().hex[:10]}", row["id"], token_hash, expires_at),
            )
            conn.commit()

        smtp_host = os.getenv("SMTP_HOST", "").strip()
        smtp_user = os.getenv("SMTP_USER", "").strip()
        smtp_pass = os.getenv("SMTP_PASSWORD", "").strip()
        smtp_port = int(os.getenv("SMTP_PORT", "587") or 587)
        smtp_from = os.getenv("SMTP_FROM", smtp_user).strip() or "noreply@legalmate.local"

        if smtp_host and smtp_user and smtp_pass:
            try:
                msg = EmailMessage()
                msg["Subject"] = "LegalMateAI Password Reset"
                msg["From"] = smtp_from
                msg["To"] = norm_email
                msg.set_content(
                    f"Use this verification token within 15 minutes to reset your LegalMateAI password:\n\n{raw_token}"
                )
                with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as server:
                    server.starttls()
                    server.login(smtp_user, smtp_pass)
                    server.send_message(msg)
                return {
                    "accepted": True,
                    "email_sent": True,
                    "message": "Password reset instructions were sent to your email.",
                    "dev_reset_token": None,
                }
            except Exception as exc:
                return {
                    "accepted": False,
                    "email_sent": False,
                    "message": f"SMTP email delivery failed: {exc}",
                    "dev_reset_token": None,
                }

        is_dev = os.getenv("APP_ENV", "development").lower() == "development"
        return {
            "accepted": True,
            "email_sent": False,
            "message": (
                "SMTP email delivery is not configured (set SMTP_HOST, SMTP_USER, SMTP_PASSWORD in .env). "
                + ("Use the local development reset token below to complete reset." if is_dev else "")
            ),
            "dev_reset_token": raw_token if is_dev else None,
        }

    def confirm_password_reset(self, token: str, new_password: str, confirm_password: str) -> None:
        """Consume a valid password reset token and update user's password."""
        self._validate_password(new_password)
        if new_password != confirm_password:
            raise AuthError("Passwords do not match.")
        cleaned = (token or "").strip()
        if not cleaned:
            raise AuthError("Reset token is required.")

        token_hash = hashlib.sha256(cleaned.encode("utf-8")).hexdigest()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM password_resets WHERE token_hash = ? AND used = 0",
                (token_hash,),
            ).fetchone()
            if row is None:
                raise AuthError("Invalid or already used reset token.")
            expires = datetime.fromisoformat(row["expires_at"])
            if _utc_now() > expires:
                raise AuthError("This reset token has expired. Request a new one.")

            new_hash = self._hash_password(new_password)
            conn.execute(
                "UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?",
                (new_hash, _utc_iso(), row["user_id"]),
            )
            conn.execute("UPDATE password_resets SET used = 1 WHERE id = ?", (row["id"],))
            conn.commit()

    # --- Real Google OAuth 2.0 ---
    def get_google_oauth_url(self) -> str:
        """Build signed state + Google Authorization Code URL when OAuth is configured."""
        cfg = self.settings_manager.get_google_oauth_config()
        if not cfg["configured"]:
            missing = ", ".join(cfg["missing_env_vars"])  # type: ignore[arg-type]
            raise AuthError(
                f"Google OAuth is not configured. Missing environment variable(s): {missing}. "
                "Add them to .env and configure the authorized redirect URI in Google Cloud Console."
            )
        state = self._serializer(self.OAUTH_STATE_SALT).dumps({"nonce": secrets.token_hex(8)})
        params = {
            "client_id": cfg["client_id"],
            "redirect_uri": cfg["redirect_uri"],
            "response_type": "code",
            "scope": "openid email profile",
            "access_type": "offline",
            "prompt": "select_account",
            "state": state,
        }
        return f"https://accounts.google.com/o/oauth2/v2/auth?{urlencode(params)}"

    def handle_google_callback(self, code: str, state: str) -> UserProfile:
        """Exchange authorization code with Google OAuth 2.0 and sign in / create verified user."""
        try:
            self._serializer(self.OAUTH_STATE_SALT).loads(state, max_age=600)
        except (BadSignature, SignatureExpired) as exc:
            raise AuthError("Invalid or expired OAuth state parameter.") from exc

        cfg = self.settings_manager.get_google_oauth_config()
        if not cfg["configured"]:
            raise AuthError("Google OAuth credentials are missing on the server.")

        try:
            with httpx.Client(timeout=15.0) as client:
                tok_resp = client.post(
                    "https://oauth2.googleapis.com/token",
                    data={
                        "code": code,
                        "client_id": cfg["client_id"],
                        "client_secret": cfg["client_secret"],
                        "redirect_uri": cfg["redirect_uri"],
                        "grant_type": "authorization_code",
                    },
                )
                tok_resp.raise_for_status()
                access_token = tok_resp.json().get("access_token")
                if not access_token:
                    raise AuthError("Google token endpoint did not return an access token.")

                user_resp = client.get(
                    "https://www.googleapis.com/oauth2/v3/userinfo",
                    headers={"Authorization": f"Bearer {access_token}"},
                )
                user_resp.raise_for_status()
                info = user_resp.json()
        except AuthError:
            raise
        except Exception as exc:
            raise AuthError(f"Google OAuth exchange failed: {exc}") from exc

        email = self._validate_email(info.get("email", ""))
        full_name = (info.get("name") or email.split("@")[0]).strip()
        avatar_url = (info.get("picture") or "").strip()
        google_sub = (info.get("sub") or "").strip()
        now = _utc_iso()

        with self._connect() as conn:
            existing = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
            if existing:
                conn.execute(
                    "UPDATE users SET full_name = ?, avatar_url = ?, google_sub = ?, updated_at = ? WHERE id = ?",
                    (full_name, avatar_url or existing["avatar_url"], google_sub, now, existing["id"]),
                )
                conn.commit()
                uid = existing["id"]
            else:
                uid = f"usr_{uuid.uuid4().hex[:12]}"
                conn.execute(
                    """
                    INSERT INTO users (id, full_name, email, password_hash, auth_provider, google_sub, avatar_url, created_at, updated_at)
                    VALUES (?, ?, ?, NULL, 'google', ?, ?, ?, ?)
                    """,
                    (uid, full_name, email, google_sub, avatar_url, now, now),
                )
                conn.commit()

        self.ensure_user_workspace(uid)
        return self.get_user_by_id(uid)  # type: ignore[return-value]

    # --- Per-User Isolation Helpers ---
    def get_user_dir(self, user_id: str) -> Path:
        safe = "".join(ch for ch in user_id if ch.isalnum() or ch in ("-", "_"))
        if not safe:
            raise ValueError("Invalid user ID.")
        path = self.users_dir / safe
        path.mkdir(parents=True, exist_ok=True)
        return path

    def ensure_user_workspace(self, user_id: str) -> Path:
        root = self.get_user_dir(user_id)
        (root / "conversations").mkdir(parents=True, exist_ok=True)
        (root / "raw_docs").mkdir(parents=True, exist_ok=True)
        (root / "processed").mkdir(parents=True, exist_ok=True)
        return root

    def get_user_preferences(self, user_id: str) -> UserPreferences:
        pref_path = self.get_user_dir(user_id) / "preferences.json"
        if not pref_path.exists():
            return UserPreferences()
        try:
            data = json.loads(pref_path.read_text(encoding="utf-8"))
            return UserPreferences.from_dict(data)
        except (json.JSONDecodeError, OSError):
            return UserPreferences()

    def save_user_preferences(self, user_id: str, prefs: UserPreferences) -> UserPreferences:
        pref_path = self.get_user_dir(user_id) / "preferences.json"
        pref_path.write_text(json.dumps(prefs.to_dict(), indent=2), encoding="utf-8")
        return prefs
