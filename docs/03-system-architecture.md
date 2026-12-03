# MindVault — Phase 3: System Architecture & UI/UX Design

## 1. High-Level Architecture

MindVault uses a clean monolithic client-server architecture deployed on Render, backed by MongoDB Atlas and NVIDIA NIM APIs:

```text
+---------------------------------------------------------------+
|                User Browser (Desktop / Mobile)                |
+---------------------------------------------------------------+
                                |
                                | HTTPS
                                v
+---------------------------------------------------------------+
|       React + TypeScript + Vite SPA (Render Static Site)      |
|  Pages: Home | Library | Add | Assistant | Graph | Integrations|
+---------------------------------------------------------------+
                                |
                                | HTTPS REST + JSON / Multipart
                                v
+---------------------------------------------------------------+
|         FastAPI Backend Monolith (Render Web Service)         |
|  Routers -> Services -> Utils (Auth, RAG, Graph, OAuth, Docs) |
+---------------------------------------------------------------+
         |                      |                       |
         v                      v                       v
+-----------------+   +-------------------+   +-------------------+
|  MongoDB Atlas  |   |  NVIDIA NIM API   |   | OAuth 2.0 APIs    |
|  Data + Vector  |   | Chat + Embeddings |   | GitHub / Google / |
|  Search Index   |   |  (integrate.api)  |   | LinkedIn          |
+-----------------+   +-------------------+   +-------------------+
```

## 2. Backend Module Layout

```text
backend/
  app/
    main.py                 # FastAPI app factory, CORS, lifespan, exception handlers
    config.py               # Pydantic BaseSettings loading environment variables
    database.py             # PyMongo client, DB handle, index initialization, health check
    models/                 # Internal DB document builders & collection constants
    schemas/                # Pydantic request/response contracts
    routers/
      auth.py               # /api/auth/* (register, login, logout, me)
      knowledge.py          # /api/knowledge/* (CRUD, filter, paginate, reindex)
      documents.py          # /api/documents/* (upload, status, delete)
      search.py             # /api/search (semantic, keyword, hybrid)
      assistant.py          # /api/assistant/* (ask, conversations list/get/delete)
      graph.py              # /api/graph (get graph, rebuild graph)
      integrations.py       # /api/integrations/* (status, connect, callback, sync, disconnect)
      settings.py           # /api/settings/* (profile, preferences, system capabilities)
    services/
      auth_service.py
      knowledge_service.py
      document_service.py   # PyMuPDF + python-docx + safe web link extraction
      embedding_service.py  # Chunking + NVIDIA nv-embedqa-e5-v5 client
      search_service.py     # Atlas $vectorSearch + keyword + hybrid RRF merge
      ai_service.py         # RAG orchestration + NVIDIA chat completions + citations
      graph_service.py      # Deterministic relationship computation
      integration_service.py# Official OAuth 2.0 + encrypted tokens + API importers
    utils/
      security.py           # bcrypt hashing, JWT encode/decode, Fernet token encryption
      validators.py         # SSRF URL check, filename sanitization, ObjectId validation
      rate_limit.py         # Lightweight in-memory sliding-window limiter for auth/AI
  tests/
  requirements.txt
  .env.example
```

## 3. Frontend Module Layout

```text
frontend/
  src/
    components/             # Reusable editorial UI primitives (AppShell, TagBadge, StatusPill, SourceCard, ConfirmModal)
    pages/                  # AuthPage, HomePage, LibraryPage, ItemDetailPage, AddKnowledgePage, AssistantPage, GraphPage, IntegrationsPage, SettingsPage
    context/                # AuthContext (JWT session & current user)
    hooks/                  # Debounce, async status helpers
    services/               # apiClient + domain API modules (auth, knowledge, search, assistant, graph, integrations, settings)
    types/                  # Strict TypeScript interfaces matching backend schemas
    utils/                  # Date formatting, safe error extraction
    styles/                 # tokens.css, global.css, editorial components
    App.tsx
    main.tsx
  index.html
  package.json
  vite.config.ts
```

## 4. Key Request Flows

### 4.1 Knowledge Ingestion & Indexing Flow
1. User creates a note, uploads a PDF/DOCX, or submits a URL.
2. Backend validates ownership, payload size, file type, or URL safety (SSRF guard).
3. Text is extracted cleanly; `knowledge_items` (and `documents` if uploaded) record is persisted with `content_hash`.
4. `embedding_service` splits text into ~320-word overlapping chunks (safely within `nvidia/nv-embedqa-e5-v5`'s 512-token cap) and requests `input_type="passage"` embeddings with `truncate="END"`.
5. `document_chunks` are persisted with `user_id`, `knowledge_item_id`, `embedding`, `embedding_model`, and `embedding_version`.
6. If NVIDIA API is unconfigured or unreachable, the item is saved with `processing_status="indexed_no_vector"` and an explicit `processing_error` so the user can retry later—never silently pretending embeddings exist.

### 4.2 Semantic Search & RAG Flow
1. Query enters `/api/search` or `/api/assistant/ask`.
2. Backend verifies JWT and extracts `user_id`.
3. `embedding_service` requests `input_type="query"` embedding for the user's question.
4. `search_service` attempts MongoDB Atlas `$vectorSearch` pre-filtered by `user_id` (`numCandidates=100, limit=15`).
   - If the deployment supports `$vectorSearch`, vector candidates are merged with keyword search candidates via Reciprocal Rank Fusion (RRF) and returned with `search_mode="hybrid_vector"`.
   - If `$vectorSearch` is unavailable (e.g., non-Atlas MongoDB or missing index), `search_service` logs the limitation, explicitly sets `search_mode="keyword_fallback"` and `vector_search_available=false` with a clear `notice` field so the UI never misrepresents keyword search as semantic search.
5. For RAG (`/api/assistant/ask`), top chunks are formatted with `[Source N]` tags inside strict `<retrieved_knowledge>` delimiters, sent to `NVIDIA_CHAT_MODEL`, and the returned answer is paired with verified source metadata persisted to `conversations`.

### 4.3 Knowledge Graph Flow
1. `graph_service.rebuild_graph(user_id)` reads all `knowledge_items` and representative chunk embeddings for `user_id`.
2. Creates one `graph_nodes` entry per `knowledge_item`.
3. Computes four deterministic edge types:
   - `shared_tag`: shared normalized tags (`confidence` scaled by overlap ratio).
   - `explicit_reference`: `[[Item Title]]` wiki-link or exact source URL mention inside content.
   - `shared_source`: same integration repo/folder origin.
   - `semantic_similarity`: item centroid cosine similarity `>= 0.78`, keeping at most top 3 semantic neighbors per node to prevent clutter.
4. Persists `graph_nodes` and `graph_edges` atomically per user and renders via Cytoscape.js.

## 5. UI/UX Editorial System (Phase 5 Specification)

- **Color Tokens:**
  - `--bg-canvas`: `#F8F7F2` (warm paper)
  - `--bg-surface`: `#FFFFFF`
  - `--bg-muted`: `#E8EEE6` (muted sage)
  - `--text-primary`: `#202722`
  - `--text-secondary`: `#777D75`
  - `--brand-forest`: `#173D32`
  - `--accent-lime`: `#D7F36B` (used selectively on primary focus cues and active highlights)
  - `--border-subtle`: `#E5E7DF`
  - `--status-error`: `#B83A42`
- **Typography:** `Manrope` for headings (compact scale, tight tracking), `Inter` / system sans-serif for body text (`65ch` comfortable reading width).
- **Layout:** Fixed compact sidebar (`232px` on desktop, collapsible drawer on mobile) + calm editorial main workspace. Zero fake metrics or decorative charts.
