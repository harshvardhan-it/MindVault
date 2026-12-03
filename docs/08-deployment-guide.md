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
   - Embedding model: `nvidia/nv-embedqa-e5-v5` (1024 dims)
   - Chat model: `meta/llama-3.3-70b-instruct`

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
    - `NVIDIA_CHAT_MODEL=meta/llama-3.3-70b-instruct`
    - `NVIDIA_EMBEDDING_MODEL=nvidia/nv-embedqa-e5-v5`
    - `FRONTEND_ORIGIN=https://<your-static-site>.onrender.com`
- **Frontend Static Site (`mindvault-web`):**
  - Root Directory: `frontend`
  - Build Command: `npm ci && npm run build`
  - Publish Directory: `dist`
  - Rewrite Rule: `/* -> /index.html` (also provided in `frontend/public/_redirects`)
  - Environment Variable:
    - `VITE_API_URL=https://<your-backend-service>.onrender.com`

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
