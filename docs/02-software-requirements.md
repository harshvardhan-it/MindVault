# MindVault — Phase 2: Software Requirements Specification (SRS)

## 1. Introduction

This document specifies the functional, non-functional, security, and interface requirements for **MindVault**. Every requirement maps to verifiable backend endpoints, database invariants, and frontend user journeys.

## 2. Functional Requirements

### FR-01: User Authentication & Isolation
- **FR-01.1:** Users can register with `name`, `email`, and `password` (minimum 8 characters). Duplicate emails return `409 Conflict`.
- **FR-01.2:** Passwords are hashed using a strong one-way algorithm (`bcrypt` / `passlib` or `argon2`/`bcrypt` directly) before storage; plaintext passwords are never logged or stored.
- **FR-01.3:** Users can log in with email and password and receive a signed JWT access token (`HS256`, configurable expiry).
- **FR-01.4:** Users can log out (client clears session token; backend provides `/api/auth/logout` endpoint and optional token invalidation check).
- **FR-01.5:** Every protected API endpoint extracts the authenticated user via `Depends(get_current_user)` and filters every database query by `user_id`. Cross-user reads, edits, or deletions return `404` or `403`.

### FR-02: Knowledge Collection
- **FR-02.A — Quick Notes:**
  - Create, read, update, and delete notes with `title`, `content`, `tags` (list of normalized strings), and optional `collection` label.
  - Trigger chunking and embedding generation upon create/update.
- **FR-02.B — Document Upload:**
  - Accept `.pdf` and `.docx` files via `multipart/form-data`.
  - Validate file extension, MIME type, and file size (max 15 MB configurable).
  - Sanitize filenames to prevent path traversal; store files only inside the configured upload root using generated UUID filenames.
  - Extract text via PyMuPDF (`fitz`) for PDFs and `python-docx` for DOCX files.
  - Track `processing_status`: `pending`, `processing`, `indexed`, `indexed_no_vector` (if NVIDIA key missing/failed), or `failed` (with clear `error_message`).
- **FR-02.C — Web Links:**
  - Accept valid `http://` or `https://` URLs with optional user note/tags.
  - Validate against SSRF (reject localhost, loopback, link-local, and private IP ranges).
  - Fetch page with strict timeout and size cap; extract title and readable body text using HTML parsing.
  - Clearly record and display extraction errors (e.g., blocked by site, timeout, non-HTML content) without faking content.
- **FR-02.D — External Integrations:**
  - Import authorized items from connected providers (e.g., GitHub repository READMEs/starred repos, Google Drive docs/PDFs) into `knowledge_items` with provenance `source` metadata.

### FR-03: Knowledge Management Library
- **FR-03.1:** Paginated listing of user knowledge items (`page`, `page_size`).
- **FR-03.2:** Filter by `type` (`note`, `document`, `link`, `github`, `google_drive`, `linkedin`), `tag`, and `processing_status`.
- **FR-03.3:** Sort by `created_at` or `updated_at` (`asc` / `desc`).
- **FR-03.4:** Full item detail view showing content, tags, source URL/file metadata, processing status, chunk count, and re-index action.
- **FR-03.5:** Deleting a knowledge item cascades cleanly to its `documents` record, uploaded file (if any), `document_chunks`, `graph_nodes`, and connected `graph_edges`.

### FR-04: Intelligent Semantic & Hybrid Search
- **FR-04.1:** Split item content into overlapping chunks bounded safely within `nv-embedqa-e5-v5`'s 512-token limit (~320 words per chunk, ~50-word overlap).
- **FR-04.2:** Generate passage embeddings (`input_type="passage"`) using `NVIDIA_EMBEDDING_MODEL` and store `embedding` (1024 floats), `embedding_model`, and `embedding_version` on each `document_chunks` document.
- **FR-04.3:** Skip redundant re-embedding when content hash is unchanged; clean up old chunks before writing new ones on content updates.
- **FR-04.4:** Semantic search endpoint accepts natural-language `query`, generates a query embedding (`input_type="query"`), and executes MongoDB Atlas `$vectorSearch` filtered by `user_id`.
- **FR-04.5:** Provide explicit `search_mode` metadata in responses (`"hybrid_vector"`, `"vector_only"`, `"keyword_fallback"`, or `"unavailable"`) and an explicit warning when Atlas Vector Search or NVIDIA embeddings are unavailable—never silently masquerading substring matching as semantic search.
- **FR-04.6:** Combine vector similarity results with keyword relevance scoring (hybrid RRF / weighted merge) when both are available.

### FR-05: Grounded AI Assistant (RAG)
- **FR-05.1:** Accept a user question and optional `conversation_id`.
- **FR-05.2:** Authenticate user and retrieve top-k relevant `document_chunks` belonging strictly to `user_id`.
- **FR-05.3:** If the user has no indexed knowledge or no chunks meet a minimum relevance threshold, return an honest response stating insufficient knowledge in the vault (without fabricating facts or citations).
- **FR-05.4:** Construct a grounded prompt with numbered source excerpts (`[Source 1]`, `[Source 2]`) and explicit instructions against prompt injection and hallucinated citations.
- **FR-05.5:** Call `NVIDIA_CHAT_MODEL` at `https://integrate.api.nvidia.com/v1/chat/completions` with configurable timeout and clean error handling.
- **FR-05.6:** Persist user prompt, assistant response, and verified `sources` (`knowledge_item_id`, `title`, `type`, `excerpt`, `score`) in `conversations`.
- **FR-05.7:** Support listing, viewing, and deleting past conversations.

### FR-06: Knowledge Graph
- **FR-06.1:** Nodes correspond 1-to-1 with real `knowledge_items` owned by the user (`label`, `node_type`, `tags`, `knowledge_item_id`).
- **FR-06.2:** Edges are generated strictly from real, inspectable signals:
  - `shared_tag`: Items sharing one or more normalized tags.
  - `explicit_reference`: Items referencing another item's title (`[[Title]]`) or URL.
  - `shared_source`: Items imported from the same integration collection/repo/folder.
  - `semantic_similarity`: Cosine similarity between item-level embeddings above a strict threshold (e.g. `>= 0.78`), capped to top-N neighbors per node so the graph never becomes a hairball.
- **FR-06.3:** Users can search nodes, filter by relationship type, click nodes to inspect details and jump to the source item, and trigger a graph rebuild.
- **FR-06.4:** Empty vaults show a helpful empty state with zero synthetic nodes.

### FR-07: External Integrations
- **FR-07.1:** Support GitHub, Google Drive, and LinkedIn OAuth 2.0 flows via backend endpoints (`/api/integrations/{provider}/connect`, `/callback`, `/sync`, `/disconnect`, `/status`).
- **FR-07.2:** Encrypt stored OAuth access/refresh tokens at rest on the backend using symmetric encryption (`Fernet` derived from `TOKEN_ENCRYPTION_KEY` / `JWT_SECRET_KEY`). Never return tokens to the frontend.
- **FR-07.3:** When provider OAuth credentials (`CLIENT_ID` / `CLIENT_SECRET`) are not configured in backend environment variables, return status `configuration_required` with setup instructions—never simulate a connection.
- **FR-07.4:** Handle expired/revoked tokens gracefully by updating `connection_status` to `error` or `expired` and prompting re-authorization.

### FR-08: Settings & System Status
- **FR-08.1:** View and update user profile (`name`) and UI preferences (e.g., default search mode, theme/density preferences stored per user).
- **FR-08.2:** View connected integration statuses and trigger disconnect.
- **FR-08.3:** View safe AI provider & Vector Search configuration status (e.g., whether `NVIDIA_API_KEY` is configured, active model IDs, database connectivity—never exposing actual keys).
- **FR-08.4:** Account logout.

## 3. Non-Functional Requirements

- **Security:** Input validation via Pydantic v2; CORS restricted to `FRONTEND_ORIGIN`; rate limiting on auth and AI endpoints; zero secrets in frontend bundle or git history; SSRF protection on URL fetcher; filename sanitization on uploads.
- **Reliability:** Graceful degradation with clear user messages when MongoDB or NVIDIA API is unreachable or rate-limited.
- **Performance:** Pagination on list endpoints; indexed MongoDB queries; embedding caching via content hashes so unchanged items aren't re-embedded.
- **Maintainability:** Modular FastAPI routers/services and clean React service layer with TypeScript interfaces matching backend schemas.
- **Usability:** Editorial, calm visual hierarchy matching the MindVault palette (`#F8F7F2`, `#FFFFFF`, `#202722`, `#173D32`, `#D7F36B`), responsive across desktop, tablet, and mobile.
