"""FastAPI backend server wrapping existing LegalMateAI services, RAG, and auth."""

from __future__ import annotations

import asyncio
import json
import os
import queue
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import (
    Cookie,
    Depends,
    FastAPI,
    File,
    Form,
    Header,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend.auth_service import AuthError, AuthService, UserPreferences, UserProfile
from backend.chat_engine import ProviderUnavailableError
from backend.domain_portals import DOMAIN_PORTALS
from backend.user_service import UserWorkspaceManager
from config.settings import (
    BASE_DIR,
    LEGAL_CATEGORIES,
    SUPPORTED_GEMINI_MODELS,
    SettingsManager,
)
from legal.disclaimer import LEGAL_DISCLAIMER_TEXT
from rag.pdf_processor import PDFProcessingError
from rag.retriever import LegalRetriever

SESSION_COOKIE_NAME = "legalmate_session"
WEB_DIST_DIR = BASE_DIR / "web" / "dist"

# Educational Consumer Rights portal metadata (never claims document-verified status without real indexed PDFs)
CONSUMER_RIGHTS_TOPICS = [
    {
        "id": "right-to-safety",
        "title": "Right to Safety",
        "icon": "shield",
        "summary": "Protection against goods, products, and services that are hazardous to life, health, or property.",
        "explanation": (
            "Consumers have the right to expect that products sold in the marketplace—such as electrical appliances, "
            "food items, medicines, and vehicles—meet mandatory safety standards and carry clear usage warnings."
        ),
        "examples": [
            "An electric kettle short-circuiting due to missing insulation or defective wiring.",
            "Packaged food or cosmetics sold past expiry or lacking mandatory safety labeling.",
        ],
        "why_it_matters": "Prevents physical harm, unsafe defects, and dangerous manufacturing shortcuts before injury occurs.",
        "keywords": "safety hazardous defective product injury appliance",
    },
    {
        "id": "right-to-information",
        "title": "Right to Information",
        "icon": "info",
        "summary": "Right to accurate, clear disclosures on quality, quantity, purity, price, and terms before buying.",
        "explanation": (
            "Sellers and platforms must clearly disclose total pricing, ingredients, warranty terms, return windows, "
            "and cancellation rules so consumers can make informed choices without hidden fees."
        ),
        "examples": [
            "Hidden checkout fees added only after payment authorization.",
            "Omitting crucial subscription auto-renewal or non-refundable conditions.",
        ],
        "why_it_matters": "Stops deceptive marketing, hidden charges, and misleading fine print.",
        "keywords": "information disclosure price label warranty misleading advertisement",
    },
    {
        "id": "right-to-choose",
        "title": "Right to Choose",
        "icon": "layers",
        "summary": "Freedom to select from competing goods and services at fair prices without coercive bundling.",
        "explanation": (
            "Consumers must not be forced into buying unwanted add-ons, extended warranties, or tied services "
            "as a condition for purchasing a primary product."
        ),
        "examples": [
            "A dealer refusing to sell a vehicle unless an optional accessory package is also purchased.",
            "An internet provider forcing bundled paid streaming plans.",
        ],
        "why_it_matters": "Preserves fair market competition and prevents monopolistic coercion.",
        "keywords": "choose bundle forced tie-in unfair trade practice",
    },
    {
        "id": "right-to-be-heard",
        "title": "Right to Be Heard",
        "icon": "message-square",
        "summary": "Right to voice complaints and have consumer grievances duly considered by sellers and forums.",
        "explanation": (
            "Businesses and e-commerce platforms should maintain accessible grievance channels where consumers can "
            "register complaints, obtain ticket numbers, and receive timely responses."
        ),
        "examples": [
            "Escalating an unresolved refund request to a platform's designated Grievance Officer.",
            "Submitting evidence of defective delivery to a consumer redressal authority.",
        ],
        "why_it_matters": "Ensures consumer complaints are documented, reviewed, and not silently dismissed.",
        "keywords": "heard grievance officer complaint escalation helpline",
    },
    {
        "id": "right-to-seek-redressal",
        "title": "Right to Seek Redressal",
        "icon": "scale",
        "summary": "Right to fair settlement, replacement, refund, or compensation against unfair trade practices.",
        "explanation": (
            "When a seller refuses a valid refund, delivers defective goods, or provides deficient service, consumers "
            "may seek remedies such as repair, replacement, refund, or compensation through designated commissions."
        ),
        "examples": [
            "Requesting a full refund for a damaged online order when replacement is refused.",
            "Filing a complaint with invoices and communication logs before a consumer commission.",
        ],
        "why_it_matters": "Provides enforceable remedies instead of leaving consumers with financial losses.",
        "keywords": "redressal refund replacement compensation commission complaint",
    },
    {
        "id": "right-to-awareness",
        "title": "Right to Consumer Awareness",
        "icon": "book-open",
        "summary": "Right to acquire the knowledge and skills needed to recognize rights and act effectively.",
        "explanation": (
            "Consumer awareness empowers people to retain receipts, verify official warranties, spot misleading ads, "
            "and approach the correct redressal forum confidently."
        ),
        "examples": [
            "Checking seller return policies and keeping digital order invoices before ordering.",
            "Recognizing dark patterns such as fake countdown timers or pre-checked add-ons.",
        ],
        "why_it_matters": "Informed consumers prevent disputes early and preserve evidence when escalation is needed.",
        "keywords": "awareness education receipt invoice dark patterns",
    },
]

CONSUMER_GUIDES = [
    {
        "id": "complaint-process",
        "title": "Consumer Complaint Process",
        "summary": "Practical steps: gather invoices & screenshots, notify the seller in writing, escalate to grievance officer, then approach the statutory forum if unresolved.",
    },
    {
        "id": "online-shopping-refunds",
        "title": "Online Shopping & Refund Awareness",
        "summary": "Verify cancellation windows, seller details, delivery inspection records, and payment dispute timelines with your bank or card issuer.",
    },
    {
        "id": "defective-products",
        "title": "Defective Products & Deficiency of Service",
        "summary": "Document defects with timestamped photos/videos, preserve warranty cards, and request repair, replacement, or refund in writing.",
    },
    {
        "id": "misleading-ads",
        "title": "Misleading Advertisements & Unfair Trade Practices",
        "summary": "Save screenshots of advertised claims vs. actual terms; false claims on price, quality, or certification may qualify as unfair practices.",
    },
    {
        "id": "dispute-redressal",
        "title": "Consumer Dispute Redressal Mechanisms",
        "summary": "Mediation cells, national helplines, and statutory consumer commissions handle verified complaints; check official portals for current filing rules.",
    },
]


# --- Module-Level Request Schemas ---
class RegisterBody(BaseModel):
    full_name: str
    email: str
    password: str
    confirm_password: str


class LoginBody(BaseModel):
    email: str
    password: str
    remember_me: bool = False


class ResetRequestBody(BaseModel):
    email: str


class ResetConfirmBody(BaseModel):
    token: str
    new_password: str
    confirm_password: str


class ProfileUpdateBody(BaseModel):
    full_name: str
    avatar_url: Optional[str] = None


class ChangePasswordBody(BaseModel):
    current_password: str = ""
    new_password: str
    confirm_password: str


class ConversationCreateBody(BaseModel):
    title: str = "New Conversation"
    category_focus: Optional[str] = None


class ChatRequestBody(BaseModel):
    conversation_id: Optional[str] = None
    message: str
    category_override: Optional[str] = None
    provider_mode_override: Optional[str] = None


class RegenerateBody(BaseModel):
    conversation_id: str
    category_override: Optional[str] = None
    provider_mode_override: Optional[str] = None


class SettingsUpdateBody(BaseModel):
    provider_mode: Optional[str] = None
    gemini_model: Optional[str] = None
    ollama_base_url: Optional[str] = None
    ollama_model: Optional[str] = None
    embedding_model: Optional[str] = None
    similarity_threshold: Optional[float] = None
    top_k: Optional[int] = None
    allow_cloud_doc_context: Optional[bool] = None
    theme: Optional[str] = None
    animations_enabled: Optional[bool] = None
    reduced_motion: Optional[bool] = None
    default_provider_mode: Optional[str] = None
    preferred_language: Optional[str] = None


class GeminiKeyBody(BaseModel):
    api_key: str


class OllamaTestBody(BaseModel):
    base_url: Optional[str] = None


class VerifyDocBody(BaseModel):
    is_verified: bool
    verification_note: str = ""


def create_app(
    settings_manager: Optional[SettingsManager] = None,
    auth_service: Optional[AuthService] = None,
    workspace_manager: Optional[UserWorkspaceManager] = None,
) -> FastAPI:
    sm = settings_manager or SettingsManager()
    auth = auth_service or AuthService(settings_manager=sm)
    ws = workspace_manager or UserWorkspaceManager(auth_service=auth, settings_manager=sm)
    ws.sync_system_corpus()

    app = FastAPI(title="LegalMateAI API", version="2.0.0")

    frontend_origin = os.getenv("FRONTEND_URL", "http://localhost:5173").rstrip("/")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[frontend_origin, "http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:8000"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def _extract_token(
        session_cookie: Optional[str] = Cookie(default=None, alias=SESSION_COOKIE_NAME),
        authorization: Optional[str] = Header(default=None),
    ) -> Optional[str]:
        if authorization and authorization.lower().startswith("bearer "):
            return authorization[7:].strip()
        return session_cookie

    def get_current_user(token: Optional[str] = Depends(_extract_token)) -> UserProfile:
        user = auth.verify_session_token(token)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required. Please sign in.",
            )
        return user

    def get_optional_user(token: Optional[str] = Depends(_extract_token)) -> Optional[UserProfile]:
        return auth.verify_session_token(token)

    is_cross_origin_https = frontend_origin.startswith("https://")

    def _set_session_cookie(response: Response, token: str, max_age: int) -> None:
        response.set_cookie(
            key=SESSION_COOKIE_NAME,
            value=token,
            max_age=max_age,
            httponly=True,
            samesite="none" if is_cross_origin_https else "lax",
            secure=is_cross_origin_https,
            path="/",
        )

    # --- Public Health & Meta ---
    @app.get("/api/health")
    def health() -> dict:
        return {"status": "ok", "service": "LegalMateAI"}

    @app.get("/api/meta")
    def meta() -> dict:
        return {
            "disclaimer": LEGAL_DISCLAIMER_TEXT,
            "categories": LEGAL_CATEGORIES,
            "supported_gemini_models": SUPPORTED_GEMINI_MODELS,
        }

    # --- Authentication Routes ---
    @app.get("/api/auth/google/status")
    def google_oauth_status(request: Request) -> dict:
        cfg = sm.get_google_oauth_config()
        base = str(request.base_url).rstrip("/")
        eff_redirect = (
            cfg["redirect_uri"]
            if os.getenv("GOOGLE_REDIRECT_URI")
            else f"{base}/api/auth/google/callback"
        )
        return {
            "configured": cfg["configured"],
            "missing_env_vars": cfg["missing_env_vars"],
            "redirect_uri": eff_redirect,
        }

    @app.get("/api/auth/google/start")
    def google_oauth_start(mode: str = Query(default="redirect")) -> Any:
        try:
            url = auth.get_google_oauth_url()
            if mode == "json":
                return {"url": url}
            return RedirectResponse(url=url)
        except AuthError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/auth/google/callback")
    def google_oauth_callback(code: Optional[str] = None, state: Optional[str] = None, error: Optional[str] = None) -> Response:
        target_base = os.getenv("FRONTEND_URL", "http://localhost:5173").rstrip("/")
        if not WEB_DIST_DIR.exists() and target_base == "":
            target_base = "http://localhost:5173"
        if error or not code or not state:
            msg = error or "Missing Google OAuth authorization code."
            return RedirectResponse(url=f"{target_base}/login?oauth_error={msg}")
        try:
            user = auth.handle_google_callback(code=code, state=state)
            token, max_age = auth.create_session_token(user.id, remember_me=True)
            resp = RedirectResponse(url=f"{target_base}/dashboard")
            _set_session_cookie(resp, token, max_age)
            return resp
        except AuthError as exc:
            return RedirectResponse(url=f"{target_base}/login?oauth_error={str(exc)}")

    @app.post("/api/auth/register")
    def register(body: RegisterBody, response: Response) -> dict:
        try:
            user = auth.register_email_user(
                full_name=body.full_name,
                email=body.email,
                password=body.password,
                confirm_password=body.confirm_password,
            )
            token, max_age = auth.create_session_token(user.id, remember_me=True)
            _set_session_cookie(response, token, max_age)
            prefs = auth.get_user_preferences(user.id)
            return {"user": user.to_dict(), "preferences": prefs.to_dict(), "token": token}
        except AuthError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/auth/login")
    def login(body: LoginBody, response: Response) -> dict:
        try:
            user = auth.authenticate_email(email=body.email, password=body.password)
            token, max_age = auth.create_session_token(user.id, remember_me=body.remember_me)
            _set_session_cookie(response, token, max_age)
            prefs = auth.get_user_preferences(user.id)
            return {"user": user.to_dict(), "preferences": prefs.to_dict(), "token": token}
        except AuthError as exc:
            raise HTTPException(status_code=401, detail=str(exc)) from exc

    @app.post("/api/auth/logout")
    def logout(response: Response) -> dict:
        response.delete_cookie(SESSION_COOKIE_NAME, path="/")
        return {"ok": True}

    @app.post("/api/auth/password-reset/request")
    def password_reset_request(body: ResetRequestBody) -> dict:
        try:
            return auth.request_password_reset(body.email)
        except AuthError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/auth/password-reset/confirm")
    def password_reset_confirm(body: ResetConfirmBody) -> dict:
        try:
            auth.confirm_password_reset(body.token, body.new_password, body.confirm_password)
            return {"ok": True, "message": "Password updated successfully. You may now sign in."}
        except AuthError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/auth/me")
    def auth_me(user: UserProfile = Depends(get_current_user)) -> dict:
        prefs = auth.get_user_preferences(user.id)
        return {"user": user.to_dict(), "preferences": prefs.to_dict()}

    @app.get("/api/auth/session")
    def auth_session(user: Optional[UserProfile] = Depends(get_optional_user)) -> dict:
        if not user:
            return {"authenticated": False, "user": None, "preferences": None}
        prefs = auth.get_user_preferences(user.id)
        return {"authenticated": True, "user": user.to_dict(), "preferences": prefs.to_dict()}

    # --- Profile ---
    @app.put("/api/profile")
    def update_profile(body: ProfileUpdateBody, user: UserProfile = Depends(get_current_user)) -> dict:
        try:
            updated = auth.update_profile(user.id, full_name=body.full_name, avatar_url=body.avatar_url)
            return {"user": updated.to_dict()}
        except AuthError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/profile/change-password")
    def change_password(body: ChangePasswordBody, user: UserProfile = Depends(get_current_user)) -> dict:
        try:
            auth.change_password(user.id, body.current_password, body.new_password, body.confirm_password)
            return {"ok": True, "message": "Password changed successfully."}
        except AuthError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    def _build_domain_portal_payload(category: str, user: Optional[UserProfile]) -> dict:
        if category == "consumer_protection":
            heading = "Know Your Consumer Rights"
            subtitle = "Understand your rights as a consumer and learn how to protect yourself."
            topics_src = CONSUMER_RIGHTS_TOPICS
            guides_src = CONSUMER_GUIDES
            empty_label = "Consumer Protection"
        elif category in DOMAIN_PORTALS:
            cfg = DOMAIN_PORTALS[category]
            heading = cfg["heading"]
            subtitle = cfg["subtitle"]
            topics_src = cfg["topics"]
            guides_src = cfg["guides"]
            empty_label = LEGAL_CATEGORIES[category]["label"]
        else:
            raise HTTPException(status_code=404, detail=f"Unknown legal domain: {category}")

        app_settings = sm.load_settings()
        effective_docs = [
            d
            for d in ws.list_effective_documents(user_id=user.id if user else None, category=category)
            if d["status"] == "indexed"
        ]
        total_docs_count = len(effective_docs)
        verified_docs_count = sum(1 for d in effective_docs if d["source_status"] == "verified_official")
        system_docs_count = sum(1 for d in effective_docs if d["is_system_default"])
        retriever: Optional[LegalRetriever] = None
        owner_filter: Optional[str] = None

        if total_docs_count > 0:
            retriever = LegalRetriever(
                vector_store=ws.vector_store,
                embedding_service=ws.embedding_service,
                similarity_threshold=app_settings.similarity_threshold,
                top_k=2,
            )
            owner_filter = user.id if user is not None else "system"

        enriched_topics = []
        for topic in topics_src:
            verified_provisions: List[dict] = []
            if retriever is not None:
                res = retriever.retrieve(
                    query=f"{topic['title']} {topic['keywords']}",
                    category=category,
                    top_k=2,
                    owner_id=owner_filter,
                )
                if res.sufficient_evidence:
                    for cl in res.clauses:
                        verified_provisions.append(
                            {
                                "filename": cl.filename,
                                "section_clause": cl.section_clause,
                                "page_number": cl.page_number,
                                "page_range": cl.page_range,
                                "source_status": cl.source_status,
                                "is_verified_official": cl.source_status == "verified_official",
                                "similarity": round(cl.similarity, 3),
                                "excerpt": cl.text[:320] + ("..." if len(cl.text) > 320 else ""),
                                "full_text": cl.text,
                            }
                        )
            enriched_topics.append(
                {
                    **topic,
                    "verified_provisions": verified_provisions,
                    "has_document_provisions": len(verified_provisions) > 0,
                }
            )

        return {
            "category": category,
            "heading": heading,
            "subtitle": subtitle,
            "disclaimer": LEGAL_DISCLAIMER_TEXT,
            "corpus_status": {
                "authenticated": user is not None,
                "indexed_documents": total_docs_count,
                "verified_official_documents": verified_docs_count,
                "system_default_documents": system_docs_count,
                "corpus_available": total_docs_count > 0,
                "note": (
                    f"{total_docs_count} {empty_label} PDF(s) indexed ({verified_docs_count} verified official, {system_docs_count} default shared)."
                    if total_docs_count > 0
                    else f"No {empty_label} source PDFs are indexed yet. General educational guidance is shown below without fabricating statutory citations."
                ),
            },
            "topics": enriched_topics,
            "guides": guides_src,
        }

    # --- Legal Domain Reading Portals ---
    @app.get("/api/consumer-rights/portal")
    def consumer_rights_portal(user: Optional[UserProfile] = Depends(get_optional_user)) -> dict:
        """Return educational Consumer Rights content paired ONLY with real verified corpus citations if present."""
        return _build_domain_portal_payload("consumer_protection", user)

    @app.get("/api/domains/{category}/portal")
    def domain_portal(category: str, user: Optional[UserProfile] = Depends(get_optional_user)) -> dict:
        """Return educational guidance + real corpus clauses for any supported legal domain."""
        return _build_domain_portal_payload(category, user)

    # --- Dashboard ---
    @app.get("/api/dashboard")
    def dashboard(user: UserProfile = Depends(get_current_user)) -> dict:
        summary = ws.get_dashboard_summary(user)
        engine = ws.get_chat_engine(user.id)
        statuses = engine.get_provider_statuses()
        return {
            "user": user.to_dict(),
            **summary,
            "providers": {
                k: {
                    "provider": v.provider,
                    "available": v.available,
                    "message": v.message,
                    "models": v.models,
                    "endpoint": v.endpoint,
                }
                for k, v in statuses.items()
            },
        }

    # --- Settings & Provider Configuration ---
    @app.get("/api/settings")
    def get_settings(user: UserProfile = Depends(get_current_user)) -> dict:
        s = sm.load_settings()
        prefs = auth.get_user_preferences(user.id)
        engine = ws.get_chat_engine(user.id)
        statuses = engine.get_provider_statuses()
        return {
            "ai_settings": {
                "provider_mode": s.provider_mode,
                "gemini_model": s.gemini_model,
                "gemini_configured": bool(sm.get_gemini_api_key()),
                "gemini_key_masked": sm.mask_api_key(sm.get_gemini_api_key()),
                "gemini_key_validated": s.gemini_key_validated,
                "ollama_base_url": s.ollama_base_url,
                "ollama_model": s.ollama_model,
                "embedding_model": s.embedding_model,
                "similarity_threshold": s.similarity_threshold,
                "top_k": s.top_k,
                "allow_cloud_doc_context": s.allow_cloud_doc_context,
            },
            "preferences": prefs.to_dict(),
            "providers": {
                k: {
                    "provider": v.provider,
                    "available": v.available,
                    "message": v.message,
                    "models": v.models,
                    "endpoint": v.endpoint,
                }
                for k, v in statuses.items()
            },
        }

    @app.put("/api/settings")
    def update_settings(body: SettingsUpdateBody, user: UserProfile = Depends(get_current_user)) -> dict:
        s = sm.load_settings()
        if body.provider_mode in {"automatic", "gemini", "ollama"}:
            s.provider_mode = body.provider_mode
        if body.gemini_model:
            s.gemini_model = body.gemini_model.strip()
        if body.ollama_base_url is not None:
            s.ollama_base_url = body.ollama_base_url.strip().rstrip("/")
        if body.ollama_model is not None:
            s.ollama_model = body.ollama_model.strip()
        if body.embedding_model:
            s.embedding_model = body.embedding_model.strip()
            ws.embedding_service.model_name = s.embedding_model
        if body.similarity_threshold is not None:
            s.similarity_threshold = max(0.1, min(0.9, float(body.similarity_threshold)))
        if body.top_k is not None:
            s.top_k = max(1, min(10, int(body.top_k)))
        if body.allow_cloud_doc_context is not None:
            s.allow_cloud_doc_context = body.allow_cloud_doc_context
        s.onboarding_completed = True
        sm.save_settings(s)

        prefs = auth.get_user_preferences(user.id)
        if body.theme in {"light", "dark"}:
            prefs.theme = body.theme
        if body.animations_enabled is not None:
            prefs.animations_enabled = body.animations_enabled
        if body.reduced_motion is not None:
            prefs.reduced_motion = body.reduced_motion
        if body.default_provider_mode in {"automatic", "gemini", "ollama"}:
            prefs.default_provider_mode = body.default_provider_mode
        if body.preferred_language is not None:
            prefs.preferred_language = body.preferred_language
        auth.save_user_preferences(user.id, prefs)

        return get_settings(user)

    @app.post("/api/settings/gemini-key")
    def set_gemini_key(body: GeminiKeyBody, user: UserProfile = Depends(get_current_user)) -> dict:
        engine = ws.get_chat_engine(user.id)
        health = engine.build_gemini_client().validate_api_key(body.api_key)
        if health.available:
            sm.set_gemini_api_key(body.api_key)
            s = sm.load_settings()
            s.gemini_key_validated = True
            s.onboarding_completed = True
            if health.models and s.gemini_model not in health.models:
                s.gemini_model = health.models[0]
            sm.save_settings(s)
        return {
            "available": health.available,
            "message": health.message,
            "models": health.models,
            "masked_key": sm.mask_api_key(sm.get_gemini_api_key()),
        }

    @app.delete("/api/settings/gemini-key")
    def remove_gemini_key(user: UserProfile = Depends(get_current_user)) -> dict:
        sm.clear_gemini_api_key()
        s = sm.load_settings()
        s.gemini_key_validated = False
        sm.save_settings(s)
        return {"ok": True, "masked_key": "Not configured"}

    @app.post("/api/settings/ollama/test")
    def test_ollama(body: OllamaTestBody, user: UserProfile = Depends(get_current_user)) -> dict:
        if body.base_url:
            s = sm.load_settings()
            s.ollama_base_url = body.base_url.strip().rstrip("/")
            sm.save_settings(s)
        engine = ws.get_chat_engine(user.id)
        health = engine.build_ollama_client().health_check()
        if health.available and health.models:
            s = sm.load_settings()
            if not s.ollama_model or s.ollama_model not in health.models:
                s.ollama_model = health.models[0]
                sm.save_settings(s)
        return {
            "available": health.available,
            "message": health.message,
            "models": health.models,
            "endpoint": health.endpoint,
        }

    # --- Conversations ---
    @app.get("/api/conversations")
    def list_conversations(user: UserProfile = Depends(get_current_user)) -> dict:
        mem = ws.get_memory_manager(user.id)
        convs = mem.list_conversations()
        return {
            "conversations": [
                {
                    "id": c.id,
                    "title": c.title,
                    "category_focus": c.category_focus,
                    "created_at": c.created_at,
                    "updated_at": c.updated_at,
                    "message_count": len(c.messages),
                }
                for c in convs
            ]
        }

    @app.post("/api/conversations")
    def create_conversation(body: ConversationCreateBody, user: UserProfile = Depends(get_current_user)) -> dict:
        mem = ws.get_memory_manager(user.id)
        conv = mem.create_conversation(title=body.title, category_focus=body.category_focus)
        return {"conversation": conv.to_dict()}

    @app.get("/api/conversations/{conv_id}")
    def get_conversation(conv_id: str, user: UserProfile = Depends(get_current_user)) -> dict:
        mem = ws.get_memory_manager(user.id)
        conv = mem.get_conversation(conv_id)
        if conv is None:
            raise HTTPException(status_code=404, detail="Conversation not found.")
        return {"conversation": conv.to_dict()}

    @app.post("/api/conversations/{conv_id}/clear")
    def clear_conversation(conv_id: str, user: UserProfile = Depends(get_current_user)) -> dict:
        mem = ws.get_memory_manager(user.id)
        conv = mem.clear_conversation(conv_id)
        if conv is None:
            raise HTTPException(status_code=404, detail="Conversation not found.")
        return {"conversation": conv.to_dict()}

    @app.delete("/api/conversations/{conv_id}")
    def delete_conversation(conv_id: str, user: UserProfile = Depends(get_current_user)) -> dict:
        mem = ws.get_memory_manager(user.id)
        deleted = mem.delete_conversation(conv_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Conversation not found.")
        return {"ok": True}

    @app.delete("/api/conversations")
    def delete_all_conversations(user: UserProfile = Depends(get_current_user)) -> dict:
        mem = ws.get_memory_manager(user.id)
        removed = mem.delete_all_conversations()
        return {"removed": removed}

    # --- Streaming AI Chat (preserving existing ChatEngine) ---
    def _sse_event(event_name: str, data: Any) -> str:
        return f"event: {event_name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"

    def _serialize_turn(res: Any, conv_id: str) -> dict:
        return {
            "conversation_id": conv_id,
            "answer": res.answer,
            "provider": res.provider,
            "model": res.model,
            "intent": res.intent,
            "routing_path": res.routing_path,
            "category": res.category,
            "language_hint": res.language_hint,
            "latency_ms": round(res.latency_ms, 1),
            "fallback_used": res.fallback_used,
            "is_ongoing_dispute_refusal": res.is_ongoing_dispute_refusal,
            "corpus_verified": res.corpus_verified,
            "warnings": res.warnings,
            "citations": [
                {
                    "citation_id": c.citation_id,
                    "doc_id": c.doc_id,
                    "filename": c.filename,
                    "section_clause": c.section_clause,
                    "page_number": c.page_number,
                    "page_range": c.page_range,
                    "heading": c.heading,
                    "excerpt": c.excerpt,
                    "full_text": c.full_text,
                    "source_status": c.source_status,
                    "metadata_complete": c.metadata_complete,
                    "similarity": round(c.similarity, 3),
                }
                for c in res.citations
            ],
        }

    @app.post("/api/chat/stream")
    async def chat_stream(body: ChatRequestBody, user: UserProfile = Depends(get_current_user)) -> StreamingResponse:
        mem = ws.get_memory_manager(user.id)
        conv_id = body.conversation_id
        if not conv_id or mem.get_conversation(conv_id) is None:
            conv = mem.create_conversation(title="New Conversation", category_focus=body.category_override)
            conv_id = conv.id

        prefs = auth.get_user_preferences(user.id)
        provider_override = body.provider_mode_override or prefs.default_provider_mode
        engine = ws.get_chat_engine(user.id)

        q: queue.Queue[Optional[str]] = queue.Queue()

        def worker() -> None:
            try:
                res = engine.process_message(
                    conversation_id=conv_id,  # type: ignore[arg-type]
                    user_query=body.message,
                    category_override=body.category_override,
                    persist_user_message=True,
                    stream_callback=lambda partial: q.put(_sse_event("chunk", {"text": partial})),
                    provider_mode_override=provider_override,
                )
                q.put(_sse_event("done", _serialize_turn(res, conv_id)))  # type: ignore[arg-type]
            except (ProviderUnavailableError, Exception) as exc:
                q.put(_sse_event("error", {"message": str(exc)}))
            finally:
                q.put(None)

        threading.Thread(target=worker, daemon=True).start()

        async def event_gen():
            while True:
                item = await asyncio.to_thread(q.get)
                if item is None:
                    break
                yield item

        return StreamingResponse(event_gen(), media_type="text/event-stream")

    @app.post("/api/chat/regenerate")
    async def chat_regenerate(body: RegenerateBody, user: UserProfile = Depends(get_current_user)) -> StreamingResponse:
        mem = ws.get_memory_manager(user.id)
        conv = mem.pop_last_assistant_message(body.conversation_id)
        if conv is None or not conv.messages:
            raise HTTPException(status_code=404, detail="No message to regenerate.")
        last_user = next((m for m in reversed(conv.messages) if m.role == "user"), None)
        if last_user is None:
            raise HTTPException(status_code=400, detail="No user prompt found to regenerate.")

        prefs = auth.get_user_preferences(user.id)
        provider_override = body.provider_mode_override or prefs.default_provider_mode
        engine = ws.get_chat_engine(user.id)
        q: queue.Queue[Optional[str]] = queue.Queue()

        def worker() -> None:
            try:
                res = engine.process_message(
                    conversation_id=body.conversation_id,
                    user_query=last_user.content,
                    category_override=body.category_override,
                    persist_user_message=False,
                    stream_callback=lambda partial: q.put(_sse_event("chunk", {"text": partial})),
                    provider_mode_override=provider_override,
                )
                q.put(_sse_event("done", _serialize_turn(res, body.conversation_id)))
            except Exception as exc:
                q.put(_sse_event("error", {"message": str(exc)}))
            finally:
                q.put(None)

        threading.Thread(target=worker, daemon=True).start()

        async def event_gen():
            while True:
                item = await asyncio.to_thread(q.get)
                if item is None:
                    break
                yield item

        return StreamingResponse(event_gen(), media_type="text/event-stream")

    # --- Document Library (Per-User Uploads + Shared System Defaults) ---
    @app.get("/api/documents")
    def list_documents(
        category: Optional[str] = None,
        user: UserProfile = Depends(get_current_user),
    ) -> dict:
        docs = ws.list_effective_documents(user_id=user.id, category=category)
        summary = ws.get_effective_category_summary(user_id=user.id)
        return {
            "documents": docs,
            "summary": summary,
        }

    @app.post("/api/documents/sync-defaults")
    def sync_default_corpus(user: UserProfile = Depends(get_current_user)) -> dict:
        del user
        stats = ws.sync_system_corpus()
        return {"ok": True, "stats": stats}

    @app.post("/api/documents/upload")
    async def upload_document(
        file: UploadFile = File(...),
        category: str = Form(...),
        is_verified: bool = Form(default=False),
        verification_note: str = Form(default=""),
        user: UserProfile = Depends(get_current_user),
    ) -> dict:
        dm = ws.get_document_manager(user.id)
        s = sm.load_settings()
        try:
            raw = await file.read()
            rec = dm.ingest_uploaded_bytes(
                data=raw,
                filename=file.filename or "document.pdf",
                category=category,
                is_verified=is_verified,
                verification_note=verification_note,
                max_mb=s.max_upload_mb,
            )
            return {"document": ws.serialize_document(rec, is_system_default=False)}
        except (PDFProcessingError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/documents/{doc_id}/clauses")
    def get_document_clauses(doc_id: str, user: UserProfile = Depends(get_current_user)) -> dict:
        dm = ws.get_document_manager(user.id)
        doc = dm.get_document(doc_id)
        is_system = False
        active_dm = dm
        if doc is None:
            sys_dm = ws.get_system_document_manager()
            doc = sys_dm.get_document(doc_id)
            if doc is not None:
                is_system = True
                active_dm = sys_dm
        if doc is None:
            raise HTTPException(status_code=404, detail="Document not found.")
        clauses = active_dm.get_document_clauses(doc_id)
        return {
            "document": ws.serialize_document(doc, is_system_default=is_system),
            "clauses": [
                {
                    "chunk_id": c.chunk_id,
                    "section_clause": c.section_clause,
                    "heading": c.heading,
                    "page_number": c.page_number,
                    "page_range": c.page_range,
                    "metadata_complete": c.metadata_complete,
                    "text": c.text,
                }
                for c in clauses
            ],
        }

    def _guard_not_system_doc(doc_id: str) -> None:
        if ws.get_system_document_manager().get_document(doc_id) is not None:
            raise HTTPException(
                status_code=403,
                detail="Default system corpus documents are shared across users and are read-only.",
            )

    @app.post("/api/documents/{doc_id}/reindex")
    def reindex_document(doc_id: str, user: UserProfile = Depends(get_current_user)) -> dict:
        _guard_not_system_doc(doc_id)
        dm = ws.get_document_manager(user.id)
        s = sm.load_settings()
        try:
            rec = dm.reindex_document(doc_id, max_mb=s.max_upload_mb)
            return {"document": ws.serialize_document(rec, is_system_default=False)}
        except (ValueError, FileNotFoundError, PDFProcessingError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/documents/{doc_id}/verify")
    def verify_document(doc_id: str, body: VerifyDocBody, user: UserProfile = Depends(get_current_user)) -> dict:
        _guard_not_system_doc(doc_id)
        dm = ws.get_document_manager(user.id)
        try:
            rec = dm.update_verification_status(
                doc_id=doc_id,
                is_verified=body.is_verified,
                verification_note=body.verification_note,
            )
            return {"document": ws.serialize_document(rec, is_system_default=False)}
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.delete("/api/documents/{doc_id}")
    def delete_document(doc_id: str, user: UserProfile = Depends(get_current_user)) -> dict:
        _guard_not_system_doc(doc_id)
        dm = ws.get_document_manager(user.id)
        if not dm.delete_document(doc_id, delete_file=True):
            raise HTTPException(status_code=404, detail="Document not found.")
        return {"ok": True}

    # --- Serve compiled React frontend if built ---
    if WEB_DIST_DIR.exists():
        assets_dir = WEB_DIST_DIR / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}")
        def serve_spa(full_path: str) -> Response:
            if full_path.startswith("api/"):
                return JSONResponse({"detail": "Not found"}, status_code=404)
            candidate = WEB_DIST_DIR / full_path
            if full_path and candidate.is_file():
                return FileResponse(str(candidate))
            return FileResponse(str(WEB_DIST_DIR / "index.html"))

    return app


app = create_app()
