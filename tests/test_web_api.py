"""Tests for FastAPI auth, per-user isolation, Consumer Rights portal, and chat streaming."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from backend.auth_service import AuthService
from backend.provider_base import ProviderHealth, ProviderResponse
from backend.user_service import UserWorkspaceManager
from backend.web_api import create_app
from config.settings import AppSettings, SettingsManager
from rag.vector_store import VectorStore


class _FakeLLM:
    provider_name = "ollama"

    def health_check(self) -> ProviderHealth:
        return ProviderHealth(provider="ollama", available=True, message="OK", models=["qwen3:4b"])

    def generate(self, prompt, system_prompt="", history=None, model=None, temperature=0.3) -> ProviderResponse:
        return ProviderResponse(text="Test response from AI.", provider="ollama", model="qwen3:4b")

    def stream_generate(self, prompt, system_prompt="", history=None, model=None, temperature=0.3):
        yield "Test response "
        yield "from AI."


def _make_pdf_bytes(tmp_path: Path, name: str, lines: list[str]) -> bytes:
    path = tmp_path / name
    c = canvas.Canvas(str(path), pagesize=letter)
    y = 740
    for line in lines:
        c.drawString(60, y, line)
        y -= 18
    c.showPage()
    c.save()
    return path.read_bytes()


def _build_test_client(tmp_path: Path) -> TestClient:
    sm = SettingsManager(env_path=tmp_path / ".env", runtime_path=tmp_path / "rt.json")
    sm.save_settings(AppSettings(provider_mode="ollama", ollama_model="qwen3:4b", similarity_threshold=0.2))
    auth = AuthService(db_path=tmp_path / "users.db", users_dir=tmp_path / "users", settings_manager=sm)
    ws = UserWorkspaceManager(auth_service=auth, settings_manager=sm)
    ws.vector_store = VectorStore(persist_dir=tmp_path / "chroma")
    app = create_app(settings_manager=sm, auth_service=auth, workspace_manager=ws)
    return TestClient(app)


def test_auth_lifecycle_and_google_oauth_status(tmp_path: Path) -> None:
    client = _build_test_client(tmp_path)

    # Unauthenticated protected route must return 401
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/dashboard").status_code == 401

    # Google OAuth reports unconfigured honestly
    g_status = client.get("/api/auth/google/status").json()
    assert g_status["configured"] is False
    assert "GOOGLE_CLIENT_ID" in g_status["missing_env_vars"]

    # Register + login + profile update + password reset
    reg = client.post(
        "/api/auth/register",
        json={
            "full_name": "Priya Verma",
            "email": "priya@example.com",
            "password": "Password123!",
            "confirm_password": "Password123!",
        },
    )
    assert reg.status_code == 200
    assert reg.json()["user"]["full_name"] == "Priya Verma"

    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["user"]["email"] == "priya@example.com"

    upd = client.put("/api/profile", json={"full_name": "Priya S. Verma"})
    assert upd.status_code == 200
    assert upd.json()["user"]["full_name"] == "Priya S. Verma"

    # Logout clears cookie
    client.post("/api/auth/logout")
    assert client.get("/api/auth/me").status_code == 401

    # Password reset flow (dev token when SMTP unconfigured)
    rst_req = client.post("/api/auth/password-reset/request", json={"email": "priya@example.com"})
    assert rst_req.status_code == 200
    token = rst_req.json()["dev_reset_token"]
    assert token

    rst_ok = client.post(
        "/api/auth/password-reset/confirm",
        json={"token": token, "new_password": "NewPassword123!", "confirm_password": "NewPassword123!"},
    )
    assert rst_ok.status_code == 200

    # Login with new password succeeds
    login_res = client.post(
        "/api/auth/login",
        json={"email": "priya@example.com", "password": "NewPassword123!", "remember_me": True},
    )
    assert login_res.status_code == 200


def test_user_isolation_documents_portal_and_streaming_chat(tmp_path: Path) -> None:
    sm = SettingsManager(env_path=tmp_path / ".env", runtime_path=tmp_path / "rt.json")
    sm.save_settings(AppSettings(provider_mode="ollama", ollama_model="qwen3:4b", similarity_threshold=0.2))
    auth = AuthService(db_path=tmp_path / "users.db", users_dir=tmp_path / "users", settings_manager=sm)
    ws = UserWorkspaceManager(auth_service=auth, settings_manager=sm)
    ws.vector_store = VectorStore(persist_dir=tmp_path / "chroma")
    app = create_app(settings_manager=sm, auth_service=auth, workspace_manager=ws)

    client_a = TestClient(app)
    client_b = TestClient(app)

    client_a.post(
        "/api/auth/register",
        json={
            "full_name": "User Alpha",
            "email": "alpha@example.com",
            "password": "Password123!",
            "confirm_password": "Password123!",
        },
    )
    client_b.post(
        "/api/auth/register",
        json={
            "full_name": "User Beta",
            "email": "beta@example.com",
            "password": "Password123!",
            "confirm_password": "Password123!",
        },
    )

    # User A uploads a Consumer Protection PDF
    pdf_bytes = _make_pdf_bytes(
        tmp_path,
        "consumer_safety.pdf",
        [
            "Section 5. Right to Safety and Defective Goods.",
            "Consumers have the right to protection against hazardous defective appliances and may demand a full refund.",
        ],
    )
    up = client_a.post(
        "/api/documents/upload",
        data={"category": "consumer_protection", "is_verified": "true", "verification_note": "Test Act"},
        files={"file": ("consumer_safety.pdf", pdf_bytes, "application/pdf")},
    )
    assert up.status_code == 200

    # User A's Consumer Rights Portal sees the verified provision; User B does NOT
    portal_a = client_a.get("/api/consumer-rights/portal").json()
    portal_b = client_b.get("/api/consumer-rights/portal").json()
    assert portal_a["corpus_status"]["indexed_documents"] == 1
    assert portal_b["corpus_status"]["indexed_documents"] == 0
    assert any(t["has_document_provisions"] for t in portal_a["topics"])
    assert all(not t["has_document_provisions"] for t in portal_b["topics"])

    # User A creates a conversation & streams a general + legal response
    with patch("backend.chat_engine.ChatEngine.resolve_provider", return_value=(_FakeLLM(), "qwen3:4b", False)):
        sse_res = client_a.post(
            "/api/chat/stream",
            json={"message": "What are my rights for hazardous defective appliances?"},
        )
        assert sse_res.status_code == 200
        assert "event: done" in sse_res.text
        assert "consumer_safety.pdf" in sse_res.text

    # User B has 0 conversations and 0 documents
    dash_b = client_b.get("/api/dashboard").json()
    assert dash_b["total_conversations"] == 0
    assert dash_b["total_documents"] == 0

    # User A sees recent_documents in dashboard and all 4 domain portals respond cleanly
    dash_a = client_a.get("/api/dashboard").json()
    assert len(dash_a["recent_documents"]) == 1
    assert dash_a["recent_documents"][0]["filename"] == "consumer_safety.pdf"

    for cat in ("consumer_protection", "tenant_rental", "student_grievance", "workplace_leave"):
        p_res = client_a.get(f"/api/domains/{cat}/portal")
        assert p_res.status_code == 200
        assert p_res.json()["category"] == cat
        assert len(p_res.json()["topics"]) >= 4


def test_shared_system_default_corpus_accessible_to_all_users_and_readonly(tmp_path: Path) -> None:
    sys_raw = tmp_path / "sys_raw_docs"
    (sys_raw / "consumer_protection").mkdir(parents=True, exist_ok=True)
    default_pdf = _make_pdf_bytes(
        tmp_path,
        "default_consumer_act.pdf",
        [
            "Section 2(9). Consumer Rights.",
            "Every consumer has the right to be protected against hazardous goods, the right to be informed of quality and price, and the right to seek redressal against unfair trade practices.",
        ],
    )
    (sys_raw / "consumer_protection" / "default_consumer_act.pdf").write_bytes(default_pdf)

    sm = SettingsManager(env_path=tmp_path / ".env", runtime_path=tmp_path / "rt.json")
    sm.save_settings(AppSettings(provider_mode="ollama", ollama_model="qwen3:4b", similarity_threshold=0.2))
    auth = AuthService(db_path=tmp_path / "users.db", users_dir=tmp_path / "users", settings_manager=sm)
    ws = UserWorkspaceManager(
        auth_service=auth,
        settings_manager=sm,
        system_raw_docs_dir=sys_raw,
        system_registry_path=tmp_path / "sys_processed" / "documents_registry.json",
        system_clauses_index_path=tmp_path / "sys_processed" / "clauses_index.json",
    )
    ws.vector_store = VectorStore(persist_dir=tmp_path / "chroma")
    app = create_app(settings_manager=sm, auth_service=auth, workspace_manager=ws)

    anon_portal = TestClient(app).get("/api/consumer-rights/portal").json()
    assert anon_portal["corpus_status"]["indexed_documents"] == 1
    assert anon_portal["corpus_status"]["system_default_documents"] == 1

    fresh_user = TestClient(app)
    fresh_user.post(
        "/api/auth/register",
        json={
            "full_name": "Fresh User",
            "email": "fresh@example.com",
            "password": "Password123!",
            "confirm_password": "Password123!",
        },
    )

    docs_res = fresh_user.get("/api/documents").json()
    assert len(docs_res["documents"]) == 1
    sys_doc = docs_res["documents"][0]
    assert sys_doc["is_system_default"] is True
    assert sys_doc["source_status"] == "verified_official"
    sys_doc_id = sys_doc["doc_id"]

    # Clauses of shared default document are inspectable, while modifications are forbidden (403)
    assert fresh_user.get(f"/api/documents/{sys_doc_id}/clauses").status_code == 200
    assert fresh_user.delete(f"/api/documents/{sys_doc_id}").status_code == 403
    assert fresh_user.post(f"/api/documents/{sys_doc_id}/reindex").status_code == 403
    assert (
        fresh_user.post(
            f"/api/documents/{sys_doc_id}/verify",
            json={"is_verified": False, "verification_note": "override"},
        ).status_code
        == 403
    )

    # Fresh user can ask in chat without uploading anything and receive grounded citation from default PDF
    with patch("backend.chat_engine.ChatEngine.resolve_provider", return_value=(_FakeLLM(), "qwen3:4b", False)):
        chat_res = fresh_user.post(
            "/api/chat/stream",
            json={"message": "What are my consumer rights against unfair trade practices?"},
        )
        assert chat_res.status_code == 200
        assert "event: done" in chat_res.text
        assert "default_consumer_act.pdf" in chat_res.text
