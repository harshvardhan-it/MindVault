# MindVault — Testing, QA & Live Deployment Verification

## 1. Execution Summary

| Suite | Command | Environment / Scope | Result |
|---|---|---|---|
| Backend API & Security (`Pytest`) | `cd backend; .venv\Scripts\python.exe -m pytest -v` | FastAPI `TestClient` + `mongomock` + mocked external `httpx` responses for NVIDIA & OAuth | **13 passed, 0 failed** (~10s) |
| Frontend UI & Flows (`Vitest`) | `cd frontend; npm test` | `jsdom` + `@testing-library/react` + mocked `fetch` | **3 passed, 0 failed** (3.76s) |
| Frontend Type Check & Production Bundle | `cd frontend; npm run build` | `tsc -b && vite build` | **Succeeded** (`dist/index.html`, CSS `8.88 kB`, JS `772.23 kB` in 6.26s) |

## 2. Backend Test Coverage (`backend/tests/`)

1. **`test_auth_and_isolation.py`**
   - `test_health_endpoint`: Verifies `/health` returns `status: ok` and database status.
   - `test_register_login_and_me`: Verifies registration, duplicate email rejection (`409`), bad password rejection (`401`), login JWT issuance, `/api/auth/me` access, and invalid/missing JWT rejection (`401`).
   - `test_user_data_isolation`: Confirms User B cannot list, read, edit, reindex, or delete User A's knowledge items (`404`).
2. **`test_knowledge_and_documents.py`**
   - `test_note_crud_and_cascade_delete`: Verifies note creation, tag normalization, `indexed_no_vector` status when NVIDIA key is absent, updates, and cascade deletion of `document_chunks`.
   - `test_pdf_and_docx_upload_and_validation`: Generates real PDF (`PyMuPDF`) and DOCX (`python-docx`) binaries; verifies extraction, rejects `.exe` (`400`) and empty files (`400`), sanitizes path-traversal filenames (`../../etc/...`), and verifies cascade deletion of `documents` records.
   - `test_web_link_ssrf_blocking_and_extraction`: Confirms `http://127.0.0.1:8000`, `http://localhost:5173`, `http://169.254.169.254`, and `ftp://` URLs are rejected (`400`); verifies valid link creation with mocked extractor.
3. **`test_nvidia_search_and_rag.py`**
   - `test_chunk_text_respects_token_safety_bounds`: Confirms chunking stays within `<= 280` words and `<= 1500` chars per chunk for `nvidia/nv-embedqa-e5-v5` (512-token cap).
   - `test_embedding_service_handles_errors_without_leaking_key`: Verifies `input_type="query"` and `truncate="END"` payload, and confirms `401` errors never leak `NVIDIA_API_KEY`.
   - `test_search_honestly_reports_keyword_fallback_when_atlas_unavailable`: Verifies `search_mode="keyword_fallback"`, `vector_search_available=False`, and explicit `notice` on non-Atlas deployments.
   - `test_rag_empty_vault_and_grounded_nvidia_answer`: Verifies honest empty-vault behavior (`grounded=False`, zero fabricated sources), grounded NVIDIA RAG answer with `[Source 1]` citation, and conversation persistence.
4. **`test_graph_and_integrations.py`**
   - `test_knowledge_graph_real_relationships_and_empty_state`: Verifies empty graph on empty vault, real `shared_tag` and `explicit_reference` (`[[Title]]`) edges, and zero spurious edges on unrelated notes.
   - `test_integrations_honest_config_and_encrypted_oauth_flow`: Verifies `configuration_required` status when env vars are missing, `503` on unconfigured `/connect`, signed JWT OAuth state, Fernet-encrypted token persistence in MongoDB (no plaintext token stored), GitHub repo sync into `knowledge_items`, and clean disconnect.
5. **`test_embedding_service_truncates_and_renormalizes`**
   - Confirms an over-dimensional embedding is truncated to the configured index size and re-normalized to unit length, so vectors always match the Atlas index.

## 3. Frontend Test Coverage (`frontend/src/test/App.test.tsx`)

1. Unauthenticated redirect to `/auth` and toggling between Sign In and Create Account.
2. Authenticated Home page rendering, live vault search execution, navigation to AI Assistant, and grounded `[Source 1]` citation rendering.
3. Integrations page rendering `Configuration required` state and missing env vars with disabled connect button when backend reports unconfigured OAuth.

This suite is hermetic: app startup does not open a real connection in the `test` environment, and every test injects a `mongomock` database, so results no longer depend on MongoDB Atlas being reachable.

## 4. External Verifications

NVIDIA NIM inference is verified locally (`scripts/live_check.py`: embedding OK at 1024 dims after truncation, chat OK) with `nvidia/nemotron-3.5-embed-1b` and `nvidia/nemotron-3.5-bolt-e4b`, and in the live deployment.

### Live Deployment Verification — 2026-12-04

- Backend `https://mindvault-api-app.onrender.com/api/health` returns `{"status":"ok","app":"MindVault","database_connected":true,"nvidia_configured":true}`.
- CORS preflight and GET with `Origin: https://mindvault-web-app.onrender.com` return 200 and the matching `Access-Control-Allow-Origin`.
- Frontend `https://mindvault-web-app.onrender.com/`, `/add`, and `/assistant` return 200 HTML; the SPA rewrite works and the built JS references the new backend.
- Full E2E with a fresh test user: register 201, login 200, `/api/auth/me` 200, note 201, assistant ask 200 with `grounded: true`, `search_mode: hybrid_vector`, one matching source, and an answer containing `[Source 1]`. The note and conversation were cleaned up; the temporary test account remains in the deployment.

Remaining limitations: the live deployment does not configure OAuth provider credentials (GitHub/Google/LinkedIn show `configuration_required` until client IDs/redirect URIs are added); raw uploaded file binaries are ephemeral on the free Render web service (extracted text and vector chunks persist in Atlas); LinkedIn standard apps only expose OpenID Connect identity.
