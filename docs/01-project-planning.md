# MindVault — Phase 1: Project Planning & Feasibility Analysis

> **Update (Dec 2026):** the model names in this planning doc reflect the original design. NVIDIA retired `nv-embedqa-e5-v5` and `llama-3.3-70b-instruct` in Aug 2026; the app now uses `nvidia/nemotron-3.5-embed-1b` and `nvidia/nemotron-3.5-bolt-e4b` (see README and docs/08).

## 1. Project Overview

**MindVault** is an AI-powered Personal Knowledge Management (PKM) and intelligence system designed to collect, store, understand, connect, search, and reason over a user's scattered personal knowledge.

Users accumulate valuable knowledge across PDFs, DOCX files, personal notes, web articles, GitHub repositories, Google Drive files, and professional resources. MindVault unifies these sources into a single private workspace powered by semantic vector retrieval, grounded Retrieval-Augmented Generation (RAG), and an interactive knowledge graph.

Core workflow:

`COLLECT -> STORE -> UNDERSTAND -> CONNECT -> SEARCH -> ANSWER`

## 2. Problem Statement

Personal knowledge is fragmented across cloud drives, local folders, browser bookmarks, note apps, and developer platforms. Standard file managers and keyword search fail when users forget exact phrasing, while generic AI chatbots lack private user context and fabricate citations. Users need a single, private, source-grounded workspace that preserves provenance and reveals relationships across their knowledge.

## 3. Proposed Solution

A monolithic web application built with React + TypeScript (frontend), FastAPI + Python (backend), MongoDB Atlas (storage + Vector Search), and NVIDIA NIM APIs (embeddings and grounded chat completions), visualized with Cytoscape.js for knowledge relationships and deployed on Render.

## 4. Project Objectives

1. Provide secure, isolated multi-user personal knowledge spaces using JWT authentication and salted password hashing.
2. Support multi-source knowledge ingestion: quick notes, PDF/DOCX uploads, web link extraction, and official OAuth 2.0 integrations (GitHub, Google Drive, and scoped LinkedIn where API access permits).
3. Index extracted content into token-bounded chunks with real NVIDIA vector embeddings stored in MongoDB Atlas.
4. Deliver natural-language semantic search and hybrid retrieval strictly scoped to the authenticated user.
5. Provide an AI Assistant grounded exclusively in retrieved user chunks with clickable source citations and honest uncertainty handling.
6. Construct a genuine Knowledge Graph derived from shared tags, explicit references, shared source collections, and verified semantic similarity.
7. Maintain a calm, editorial, human-crafted UI free of fabricated metrics or placeholder interactions.

## 5. Target Users

- **Software Engineers & Researchers:** Managing technical papers, architecture notes, bookmarks, and GitHub repositories.
- **Students & Lifelong Learners:** Organizing lecture PDFs, reading notes, and study topics.
- **Knowledge Workers & Writers:** Synthesizing articles, documents, and notes into connected ideas.

## 6. Scope: MVP vs. Future Enhancements

### MVP Scope (Current Delivery)
- JWT authentication (register, login, logout, protected routes, user isolation).
- Quick Notes CRUD with tags and markdown/plain text content.
- Document upload & text extraction for PDF (`PyMuPDF`) and DOCX (`python-docx`) with validation and size caps.
- Web link saving with safe server-side HTTP fetch and readable text extraction (respecting SSRF protections and clearly reporting failures).
- NVIDIA NIM integration (`nvidia/nv-embedqa-e5-v5` embeddings and `meta/llama-3.3-70b-instruct` chat, configurable via env).
- MongoDB Atlas storage + `$vectorSearch` index definition + hybrid keyword fallback awareness (explicitly reporting if Vector Search index is unavailable rather than faking semantic search).
- Grounded RAG AI Assistant with conversation history and verifiable source links.
- Cytoscape.js Knowledge Graph computed from actual shared tags, explicit `[[Title]]` / URL references, and embedding similarity thresholds.
- Official OAuth 2.0 architecture for GitHub, Google Drive, and LinkedIn (live sync when credentials are configured; honest `configuration_required` state otherwise).
- Settings page (profile, connected accounts, AI configuration status, preferences).
- Automated backend (Pytest) and frontend (Vitest) test suites + Render deployment configuration.

### Future Enhancements (Post-MVP)
- Asynchronous worker queue for massive batch imports (only if synchronous/BackgroundTasks proves insufficient).
- XLSX/CSV extraction (`openpyxl`), OCR for scanned PDFs, and audio/video transcription.
- Browser extension for one-click web clipping.
- Scheduled background re-sync for GitHub and Google Drive.
- Collaborative shared vaults.

## 7. Functional & Non-Functional Summary

- **Functional:** Auth (FR-01), Collection (FR-02), Knowledge Library Management (FR-03), Semantic Search (FR-04), Grounded AI Assistant (FR-05), Knowledge Graph (FR-06), External Integrations (FR-07), Settings (FR-08). (Detailed in `docs/02-software-requirements.md`.)
- **Non-Functional:** Strict user data isolation (`user_id` scoping on every query), sub-second library queries via indexes, API timeouts and safe error messages (no leaked secrets/stack traces), SSRF/path-traversal prevention on uploads and link extraction, responsive layout across desktop/tablet/mobile.

## 8. Technical Feasibility

| Component | Technology | Feasibility & Notes |
|---|---|---|
| Frontend | React 19, TypeScript, Vite, React Router | Mature, fast static build suitable for Render Static Site. |
| Backend | Python 3.11, FastAPI, Pydantic, PyMongo | Single-process async/sync hybrid; clean OpenAPI docs; minimal overhead. |
| Database | MongoDB Atlas | Supports document storage, standard B-tree/text indexes, and `$vectorSearch` on 1024-dim float vectors. Requires Atlas cluster + Search Index setup for `$vectorSearch`. |
| AI Models | NVIDIA NIM (`integrate.api.nvidia.com/v1`) | OpenAI-compatible REST API. `nvidia/nv-embedqa-e5-v5` outputs fixed 1024-dim vectors (max 512 tokens, requires `input_type`: `query`/`passage`). Chat via `meta/llama-3.3-70b-instruct`. |
| Doc Parsing | PyMuPDF (`fitz`), `python-docx` | Fast, local, zero external service dependency. |
| Graph | Cytoscape.js | Client-side interactive canvas/SVG graph with zoom, pan, filtering, and click events. |
| Deployment | Render Static Site + Render Web Service | Free/starter tiers support Vite static hosting and `uvicorn` web services via `render.yaml`. |

## 9. Development Milestones

1. **M1 — Project Foundation:** Repo structure, FastAPI app, Vite/React app, MongoDB connection, `/health`, CORS, `.env.example`, Git setup.
2. **M2 — Authentication:** Password hashing, JWT tokens, register/login/me/logout, protected frontend routes, user isolation tests.
3. **M3 — Knowledge Management:** Notes CRUD, PDF/DOCX upload & extraction, web link capture, library filtering/sorting/pagination.
4. **M4 — NVIDIA AI Integration:** NVIDIA NIM client (`httpx`) for embeddings and chat, timeout/rate-limit handling, model catalog validation, config status endpoint.
5. **M5 — Semantic Search:** Token-safe chunking, embedding persistence, MongoDB Vector Search pipeline + explicit availability status, hybrid retrieval, re-indexing on edit.
6. **M6 — AI Assistant & RAG:** Top-k user-scoped chunk retrieval, prompt injection guardrails, grounded NVIDIA response generation, citation linking, conversation persistence.
7. **M7 — Knowledge Graph:** Deterministic node/edge generation (shared tags, explicit references, cosine similarity), Cytoscape.js UI with search/filter/inspector.
8. **M8 — External Integrations:** GitHub OAuth + repo/README/star/issue import, Google Drive OAuth + Docs/PDF import, LinkedIn OAuth (strictly OpenID/profile scope honesty), encrypted token storage, disconnect/revoke.
9. **M9 — UI Polish, QA & Deployment:** Responsive polish, accessibility, Pytest + Vitest + security verification, documentation, Render blueprint.

## 10. Risks, Constraints & Mitigations

| Risk / Limitation | Impact | Mitigation |
|---|---|---|
| MongoDB Atlas Vector Search requires an Atlas cluster and explicit index creation | `$vectorSearch` cannot run on plain local MongoDB without Atlas Search | Provide exact Atlas Vector Search JSON index definition, auto-detect index availability, and surface honest status instead of faking semantic search. |
| NVIDIA API rate limits / token limits (`nv-embedqa-e5-v5` 512-token limit) | Large chunks fail or API returns 429 | Enforce conservative chunk sizes (~350 words / ~420 tokens with overlap), pass `truncate="END"`, implement bounded retries with backoff. |
| LinkedIn API product restrictions | General user posts/feed are not available to standard self-serve apps | Request only official OpenID (`openid`, `profile`, `email`) scopes when configured and clearly document LinkedIn API product limitations in UI & docs. |
| Render ephemeral filesystem | Uploaded files on local disk reset across Render redeploys | Keep extracted text + chunks in MongoDB, store raw upload metadata cleanly, and make upload directory configurable while noting ephemeral disk limitation on Render free tier. |
| Prompt injection via untrusted PDFs/web pages | Malicious instructions inside documents could hijack assistant answers | Wrap retrieved context in strict delimiter tags and instruct the LLM to treat retrieved passages solely as untrusted reference data. |
