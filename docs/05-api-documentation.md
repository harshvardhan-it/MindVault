# MindVault — Phase 5: API Documentation

FastAPI automatically serves live interactive Swagger UI at `/docs` and OpenAPI JSON at `/openapi.json`.

All endpoints except `/health`, `/api/health`, `/api/auth/register`, `/api/auth/login`, and `/api/integrations/{provider}/callback` require:

`Authorization: Bearer <jwt_access_token>`

## 1. System & Health
- `GET /health` and `GET /api/health` — Returns `{ status, app, database_connected, nvidia_configured }`.

## 2. Authentication (`/api/auth`)
- `POST /api/auth/register` — Register user (`name`, `email`, `password`). Returns `{ access_token, token_type, user }`.
- `POST /api/auth/login` — Authenticate user. Returns `{ access_token, token_type, user }`.
- `POST /api/auth/logout` — Authenticated logout acknowledgement.
- `GET /api/auth/me` — Return current authenticated user profile and preferences.

## 3. Knowledge Items (`/api/knowledge`)
- `GET /api/knowledge` — Paginated list with filters `type`, `tag`, `q`, `sort_by`, `sort_order`, `page`, `page_size`.
- `POST /api/knowledge/notes` — Create a note (`title`, `content`, `tags`) and index chunks.
- `POST /api/knowledge/links` — Validate public HTTP(S) URL (SSRF-protected), extract text, save and index.
- `GET /api/knowledge/{item_id}` — Fetch single item owned by current user.
- `PUT /api/knowledge/{item_id}` — Update `title`, `content`, or `tags`; re-indexes only when content changes.
- `POST /api/knowledge/{item_id}/reindex` — Force re-chunking and embedding generation.
- `DELETE /api/knowledge/{item_id}` — Cascade delete item, document file/metadata, chunks, and graph nodes/edges.

## 4. Documents (`/api/documents`)
- `POST /api/documents/upload` — Multipart upload (`file`, optional `title`, comma-separated `tags`). Supports `.pdf` and `.docx` up to `MAX_UPLOAD_SIZE_MB`.
- `GET /api/documents` — List uploaded document metadata for the authenticated user.

## 5. Search (`/api/search`)
- `GET /api/search?q=...&mode=hybrid|vector|keyword&type=...&limit=10`
  - Returns `search_mode` (`hybrid_vector`, `vector_only`, `keyword_fallback`, `unavailable`), `vector_search_available`, `nvidia_embeddings_available`, optional `notice`, and ranked `results`.

## 6. AI Assistant (`/api/assistant`)
- `POST /api/assistant/ask` — Body `{ question, conversation_id? }`. Retrieves user-scoped chunks, calls NVIDIA chat model with grounded citations, and persists conversation turn.
- `GET /api/assistant/conversations` — List user's conversations.
- `GET /api/assistant/conversations/{conversation_id}` — Full message thread with source citations.
- `DELETE /api/assistant/conversations/{conversation_id}` — Delete conversation.

## 7. Knowledge Graph (`/api/graph`)
- `GET /api/graph?relationship_type=...` — Retrieve user's graph nodes and edges.
- `POST /api/graph/rebuild` — Recompute deterministic nodes and edges (`shared_tag`, `explicit_reference`, `shared_source`, `semantic_similarity`).

## 8. Integrations (`/api/integrations`)
- `GET /api/integrations` — Status for `github`, `google_drive`, `linkedin` (`not_connected`, `connected`, `expired`, `error`, `configuration_required`).
- `POST /api/integrations/{provider}/connect` — Generate official OAuth 2.0 authorization URL with signed JWT state.
- `GET /api/integrations/{provider}/callback` — Exchange OAuth code for tokens, encrypt with Fernet, redirect to frontend.
- `POST /api/integrations/{provider}/sync` — Sync authorized repositories/documents/profile into `knowledge_items`.
- `DELETE /api/integrations/{provider}` — Remove stored integration credentials.

## 9. Settings (`/api/settings`)
- `GET /api/settings` — Profile, connected providers, and safe AI/MongoDB capability flags.
- `PATCH /api/settings/profile` — Update user `name` and `preferences`.
