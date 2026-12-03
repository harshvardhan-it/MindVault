# MindVault — Phase 8: Deployment Guide (MongoDB Atlas + Render)

## 1. MongoDB Atlas Setup

1. Create a MongoDB Atlas cluster (M0 Free Tier or higher).
2. Under **Database Access**, create a dedicated database user with read/write permissions to the `mindvault` database.
3. Under **Network Access**, allow Render's outbound IPs (or `0.0.0.0/0` if using dynamic Render outbound IPs, paired with strong database credentials).
4. Copy the `mongodb+srv://...` connection string for `MONGODB_URI`.
5. Create the Atlas Vector Search index on `mindvault.document_chunks`:
   - **Index Name:** `vector_index`
   - **Definition:**
   ```json
   {
     "fields": [
       {
         "type": "vector",
         "path": "embedding",
         "numDimensions": 1024,
         "similarity": "cosine"
       },
       {
         "type": "filter",
         "path": "user_id"
       },
       {
         "type": "filter",
         "path": "metadata.type"
       }
     ]
   }
   ```

## 2. NVIDIA NIM API Setup

1. Sign in to [build.nvidia.com](https://build.nvidia.com) and generate an API key (`nvapi-...`).
2. Verify access to:
   - Embedding model: `nvidia/nemotron-3.5-embed-1b` (2048-dim native; the app truncates to the 1024-dim Atlas index and re-normalizes)
   - Chat model: `nvidia/nemotron-3.5-bolt-e4b`

   > The older `nv-embedqa-e5-v5` / `llama-3.3-70b-instruct` models were retired by NVIDIA in Aug 2026 and return HTTP 410. If you see that error, update these two names.

## 3. Deploy to Render (Blueprint or Manual)

A ready-to-use `render.yaml` Blueprint is included at the repository root.

### Option A: Render Blueprint
1. Push this repository to GitHub.
2. In the Render dashboard, select **New -> Blueprint** and connect your GitHub repo.
3. Supply the prompted secret environment variables (`MONGODB_URI`, `NVIDIA_API_KEY`, `FRONTEND_ORIGIN`, `VITE_API_URL`).

### Option B: Manual Render Setup
- **Backend Web Service (`mindvault-api`):**
  - Root Directory: `backend`
  - Build Command: `pip install -r requirements.txt`
  - Start Command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
  - Health Check Path: `/health`
  - Required Environment Variables:
    - `MONGODB_URI`
    - `MONGODB_DATABASE=mindvault`
    - `MONGODB_VECTOR_INDEX_NAME=vector_index`
    - `JWT_SECRET_KEY` (strong random value)
    - `NVIDIA_API_KEY`
    - `NVIDIA_CHAT_MODEL=nvidia/nemotron-3.5-bolt-e4b`
    - `NVIDIA_EMBEDDING_MODEL=nvidia/nemotron-3.5-embed-1b`
    - `FRONTEND_ORIGIN=https://<your-static-site>.onrender.com`
- **Frontend Static Site (`mindvault-web`):**
  - Root Directory: `frontend`
  - Build Command: `npm ci && npm run build`
  - Publish Directory: `dist`
  - Rewrite Rule: `/* -> /index.html` (also provided in `frontend/public/_redirects`)
  - Environment Variable:
    - `VITE_API_URL=https://<your-backend-service>.onrender.com`

### Two-pass deploy order (the two sides need each other's URL)

1. Create the Atlas cluster and the `vector_index` (section 1).
2. Deploy the **backend** with `MONGODB_URI`, `NVIDIA_API_KEY`, and `JWT_SECRET_KEY`. Leave `FRONTEND_ORIGIN` at its default for now — the frontend doesn't exist yet, so CORS can't be correct anyway.
3. Copy the backend's URL (e.g. `https://mindvault-api.onrender.com`).
4. Deploy the **frontend** with `VITE_API_URL` set to that backend URL. The build intentionally fails if this is empty, so it can't silently ship pointing at `localhost`.
5. Copy the frontend's URL, set `FRONTEND_ORIGIN` on the backend to it, and redeploy the backend. CORS now matches the real origin.
6. Run the production checklist below.

If you use the Blueprint, both services are created together; set the two cross-references afterwards and trigger a redeploy of both. Changing `VITE_API_URL` requires a frontend rebuild because the value is baked in at build time.

## 4. Optional OAuth Integration Variables

Configure only the providers you intend to enable:
- **GitHub:** `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`, `GITHUB_REDIRECT_URI=https://<backend>/api/integrations/github/callback`
- **Google Drive:** `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI=https://<backend>/api/integrations/google_drive/callback`
- **LinkedIn:** `LINKEDIN_CLIENT_ID`, `LINKEDIN_CLIENT_SECRET`, `LINKEDIN_REDIRECT_URI=https://<backend>/api/integrations/linkedin/callback`

## 5. Production Verification Checklist

1. Visit `https://<backend>/health` -> confirm `database_connected: true` and `nvidia_configured: true`.
2. Open the Render Static Site -> register an account, sign in, create a note, and upload a PDF.
3. Verify `processing_status` reaches `Vector indexed`.
4. Run a natural-language search and confirm `search_mode` is `hybrid_vector`.
5. Ask a question in AI Assistant and verify `[Source 1]` links open the saved item.
6. Open Knowledge Graph and verify nodes/edges match real items.
7. Log out, log back in, and verify persistence.
