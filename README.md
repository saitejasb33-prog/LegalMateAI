# LegalMateAI — Legal Rights and Consumer Awareness SaaS

> **Know Your Rights. Own Your Future.**  
> *Know Your Rights. Understand the Law. Make Informed Decisions.*

**Course:** CSE276 — Artificial Intelligence Foundations (Academic Session 2026–27)

---

## Overview

**LegalMateAI** is a full-stack, multi-page, multilingual AI SaaS platform for legal rights and consumer awareness. It preserves the complete Python AI & RAG backend (**Google Gemini API**, **local Ollama models**, **Automatic fallback**, **hybrid P1–P6 intent routing**, **PyPDF clause-level chunking**, **Sentence Transformers + ChromaDB**, **strict citation verification**, and **case-specific refusal guardrails**) while upgrading the user experience to a modern **React + Vite + Tailwind CSS + Framer Motion** web application powered by **FastAPI**.

---

## Key Features

- **Secure Authentication & Per-User Isolation:**
  - Email/Password Sign-Up and Login (`bcrypt` hashing + signed `HttpOnly` session cookies).
  - Remember-Me session persistence and Forgot Password / Password Reset flow (SMTP or local dev token).
  - Real **Google OAuth 2.0** integration (`GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`) with honest configuration status reporting when credentials are unset.
  - Strict isolation of conversations, uploaded PDFs, vector retrieval, and user preferences per authenticated user.
- **Public Homepage (`/`):** Cinematic midnight-navy & electric-blue/violet landing experience with animated Law/Justice/AI visual, 8 platform capability cards, 3-step workflow, 4 legal domain cards, and disclaimer footer.
- **Authenticated Dashboard (`/dashboard`):** Collapsible sidebar, quick search, live provider health notifications, real conversation & document metrics, quick actions, and recent conversation resumption.
- **Redesigned AI Chatbot (`/chat`):** Real-time SSE token streaming, Markdown + code formatting, expandable metadata-verified citation cards, copy/regenerate/clear controls, multiline auto-resizing composer, direct PDF attachment, and domain/provider selectors.
- **Consumer Rights Reading Portal (`/consumer-rights`):** Dedicated learning portal covering all 6 Core Consumer Rights + practical consumer guides, clearly separating general educational explanations from document-verified provisions pulled from ChromaDB.
- **Document Library (`/library`):** Upload, categorize (`Consumer Rights`, `Tenant Rights`, `Student Grievances`, `Workplace Leave`), verify/unverify, inspect extracted clauses, re-index, and delete PDFs.
- **Profile & Settings (`/profile`, `/settings`):** Edit profile, change password, configure Gemini API keys, test Ollama & discover models, switch Light/Dark theme, toggle reduced motion, and manage chat/RAG preferences.

---

## Architecture

```text
LegalMateAI/
├── app.py                        # Preserved Streamlit interface
├── requirements.txt              # Python dependencies (FastAPI, Uvicorn, RAG, Gemini, Streamlit)
├── .env.example                  # Placeholder environment configuration
├── .gitignore                    # Excludes secrets, auth DBs, vector DBs & node_modules
├── config/
│   └── settings.py               # Runtime settings, API secrets, OAuth & auth secret config
├── backend/
│   ├── web_api.py                # FastAPI server + SSE streaming + SPA static serving
│   ├── auth_service.py           # SQLite + bcrypt auth, password reset, Google OAuth 2.0
│   ├── user_service.py           # Per-user isolated memory, documents & ChatEngine factory
│   ├── api.py                    # Service facade for Streamlit compatibility
│   ├── chat_engine.py            # Unified Gemini/Ollama request pipeline
│   ├── gemini_client.py          # Official google-genai SDK adapter
│   ├── ollama_client.py          # Local Ollama HTTP adapter & model discovery
│   ├── intent_classifier.py      # Hybrid P1–P6 semantic + multilingual intent classifier
│   ├── query_router.py           # Priority routing plan builder
│   ├── conversation_memory.py    # Isolated JSON conversation persistence
│   ├── response_formatter.py     # Structured 6-part legal & general formatting
│   └── provider_base.py          # Unified provider protocol
├── rag/                          # PyPDF, clause chunker, SentenceTransformers, ChromaDB, citations
├── legal/                        # Disclaimer, ongoing-dispute guardrails, procedure & authority routing
├── web/                          # React + Vite + Tailwind CSS + Framer Motion frontend
│   ├── src/components/           # Navbar, WorkspaceShell, AmbientVisuals
│   ├── src/context/              # AuthContext (session, theme & motion preferences)
│   └── src/pages/                # Home, Auth, Dashboard, Chatbot, ConsumerRights, Library, Profile, Settings
└── tests/                        # pytest suite (22 unit, RAG, citation, UI & FastAPI tests)
```

---

## Setup & Running

### 1. Python Backend Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Frontend Setup & Production Build (`web/`)

```powershell
cd web
npm.cmd install
npm.cmd run build
cd ..
```

### 3. Environment Configuration (`.env`)

Copy `.env.example` to `.env`:

```powershell
Copy-Item .env.example .env
```

- **Google Gemini:** Add `GEMINI_API_KEY` or configure it inside **Settings → Google Gemini API** after signing in.
- **Google OAuth 2.0 (optional):** Create OAuth 2.0 Client credentials at [Google Cloud Console](https://console.cloud.google.com/apis/credentials), add authorized redirect URI `http://localhost:8000/api/auth/google/callback`, and set `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, and `GOOGLE_REDIRECT_URI` in `.env`.
- **Ollama (optional local inference):** Start `ollama serve` and pull a chat model (e.g., `ollama pull qwen3:4b`).

### 4. Launch the Application

**Recommended (FastAPI + Compiled React SaaS UI on a single port):**
```powershell
.\.venv\Scripts\uvicorn.exe backend.web_api:app --host 127.0.0.1 --port 8000
```
Open **http://localhost:8000** in your browser.

**Development Mode (Hot-Reload React Vite on `:5173` + FastAPI on `:8000`):**
```powershell
# Terminal 1:
.\.venv\Scripts\uvicorn.exe backend.web_api:app --host 127.0.0.1 --port 8000 --reload
# Terminal 2:
cd web; npm.cmd run dev
```

*(The original Streamlit UI remains available via `streamlit run app.py`.)*

---

## Testing

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
