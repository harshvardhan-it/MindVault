# MindVault

**MindVault** is an AI-powered Personal Knowledge Management & Intelligence System designed to collect, store, understand, connect, search, and reason over your personal knowledge.

`COLLECT -> STORE -> UNDERSTAND -> CONNECT -> SEARCH -> ANSWER`

## About

MindVault turns your personal notes, PDFs, DOCX files, and web pages into a searchable, connected knowledge base. MongoDB Atlas Vector Search powers semantic retrieval; hybrid keyword + vector search ranks the results; and the NVIDIA assistant answers only from retrieved chunks with `[Source N]` citations. The frontend is React 19 + TypeScript; the backend is FastAPI; data is isolated per user. Optional GitHub, Google Drive, and LinkedIn OAuth integrations are implemented with explicit `configuration_required` states when credentials are not configured.

## Status

Live on Render (project `MindVault App` / Production):
- Frontend: https://mindvault-web-app.onrender.com
- Backend API: https://mindvault-api-app.onrender.com
- Backend health: `{"status":"ok","app":"MindVault","database_connected":true,"nvidia_configured":true}`
- Verified 2026-12-04: CORS with the frontend origin, SPA routes `/`, `/add`, `/assistant`, and a full register/login/note/assistant E2E (`grounded: true`, `hybrid_vector`, one matching source, `[Source 1]`). Test note and conversation were cleaned up.

Live services:
- `mindvault-api-app` — Free web service, root `backend`, health `/health`
- `mindvault-web-app` — Free static site, root `frontend`, publish `dist`, SPA rewrite `/* -> /index.html`

Local checks:
- Backend: **13/13 pytest** (~10s) — auth/isolation, documents, search/RAG, graph/integrations, and embedding dimension handling.
- Frontend: **3/3 Vitest**, TypeScript check, and production build.

Details: [docs/07-testing-report.md](docs/07-testing-report.md).

## Key Features

- **Private Knowledge Vault (JWT + MongoDB Atlas):** Secure registration, login, and strict per-user data isolation.
- **Multi-Source Capture:** Write markdown/text notes, upload PDF (`PyMuPDF`) and DOCX (`python-docx`) documents, and extract readable web pages safely with SSRF protections.
- **NVIDIA NIM AI Integration:**
  - Embeddings via `nvidia/nemotron-3.5-embed-1b` (2048-dim native, truncated and re-normalized to the 1024-dim Atlas index; `passage` / `query` `input_type`).
  - Grounded chat synthesis via `nvidia/nemotron-3.5-bolt-e4b`.
- **Semantic & Hybrid Search:** MongoDB Atlas `$vectorSearch` combined with keyword scoring via Reciprocal Rank Fusion (RRF), plus honest capability reporting if Atlas Vector Search is not configured.
- **Grounded AI Research Assistant:** Answers questions strictly from your retrieved chunks with clickable `[Source N]` citations, conversation history, and prompt-injection guards.
- **Interactive Knowledge Graph (`Cytoscape.js`):** Real connections built from shared tags, explicit `[[Title]]` / URL references, shared collections, and cosine similarity (`>= 0.78`).
- **Official OAuth 2.0 Integrations:** Architecture and importers for GitHub, Google Drive, and LinkedIn (encrypted tokens with Fernet; honest `configuration_required` states when credentials are unset).

## Technology Stack

- **Frontend:** React, TypeScript, Vite, React Router, Cytoscape.js, custom CSS
- **Backend:** Python 3.11, FastAPI, Pydantic, PyMongo, PyMuPDF, python-docx, BeautifulSoup4, httpx
- **Database:** MongoDB Atlas (+ Atlas Vector Search)
- **AI Provider:** NVIDIA NIM API (`https://integrate.api.nvidia.com/v1`)
- **Deployment:** Render project `MindVault App` (Production) — static site for the frontend, web service for the backend

## Local Development

### 1. Backend Setup

```bash
cd backend

python -m venv .venv

.\.venv\Scripts\Activate.ps1

pip install -r requirements.txt

# One-time: create backend/.env from the example.
# Windows PowerShell:
Copy-Item ..\.env.example .env
# macOS/Linux/Git Bash:
# cp ../.env.example .env

# Edit .env and set MONGODB_URI, JWT_SECRET_KEY, and NVIDIA_API_KEY.
# Do not rerun the Copy-Item/cp line after editing; it overwrites your values.

uvicorn app.main:app --reload --port 8000
```

Interactive OpenAPI documentation is available at `http://localhost:8000/docs`.

### 2. Frontend Setup

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

Open `http://localhost:5173`.

## Running Tests

```bash
# Backend (Pytest + mongomock)
cd backend
.venv\Scripts\python.exe -m pytest -v

# Frontend (Vitest + React Testing Library + Vite production build)
cd frontend
npm test
npm run build
```

### Live NVIDIA check (optional)

Requires `NVIDIA_API_KEY` in `backend/.env`:

```bash
cd backend
.venv\Scripts\python.exe scripts/live_check.py
```

It prints the configured models, the returned embedding dimension (must match your Atlas index size), and whether chat responds. It does not touch MongoDB.

## Documentation

- [01 — Project Planning & Feasibility](docs/01-project-planning.md)
- [02 — Software Requirements Specification](docs/02-software-requirements.md)
- [03 — System Architecture & UI/UX](docs/03-system-architecture.md)
- [04 — Database Design](docs/04-database-design.md)
- [05 — API Documentation](docs/05-api-documentation.md)
- [06 — Implementation Progress](docs/06-implementation-progress.md)
- [07 — Testing Report](docs/07-testing-report.md)
- [08 — Deployment Guide](docs/08-deployment-guide.md)

## Known Limitations

- **MongoDB Atlas Vector Search:** True `$vectorSearch` requires a MongoDB Atlas cluster with the `vector_index` search index created on `document_chunks`. Non-Atlas deployments fall back to keyword search and display an explicit notice.
- **NVIDIA API Allowance:** Embedding and chat features require a valid `NVIDIA_API_KEY` from `build.nvidia.com` and are subject to NVIDIA API account rate limits.
- **LinkedIn API Restrictions:** Standard LinkedIn OAuth apps support OpenID Connect (`openid`, `profile`, `email`) only; general post/feed imports require approved enterprise LinkedIn Partner products.
- **Render Ephemeral Filesystem:** Uploaded raw PDF/DOCX binaries stored locally on Render Web Service free instances are reset on redeploy; extracted text and vector chunks remain persisted in MongoDB Atlas.
