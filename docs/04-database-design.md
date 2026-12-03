# MindVault — Phase 4: Database Design (MongoDB Atlas)

MongoDB Atlas is the single persistent database for MindVault. Every user-owned collection enforces `user_id` isolation at the query and index layers.

## 1. Collections & Schemas

### 1.1 `users`
```json
{
  "_id": "ObjectId",
  "name": "string",
  "email": "string (lowercase, unique)",
  "password_hash": "string (bcrypt)",
  "preferences": {
    "default_search_mode": "hybrid | keyword",
    "compact_library": false
  },
  "created_at": "datetime (UTC)",
  "updated_at": "datetime (UTC)"
}
```
- **Indexes:** `{ "email": 1 }` (unique).

### 1.2 `knowledge_items`
Central canonical record for every piece of saved knowledge (note, document, web link, or imported integration item).
```json
{
  "_id": "ObjectId",
  "user_id": "ObjectId (ref users._id)",
  "title": "string",
  "content": "string (extracted or authored text)",
  "summary": "string (short excerpt)",
  "type": "note | document | link | github | google_drive | linkedin",
  "tags": ["string (lowercase trimmed)"],
  "source": {
    "url": "string | null",
    "provider": "string | null",
    "external_id": "string | null",
    "collection_key": "string | null",
    "document_id": "ObjectId | null"
  },
  "content_hash": "string (sha256 of title + content)",
  "processing_status": "pending | processing | indexed | indexed_no_vector | failed",
  "processing_error": "string | null",
  "chunk_count": "int",
  "created_at": "datetime (UTC)",
  "updated_at": "datetime (UTC)"
}
```
- **Indexes:**
  - `{ "user_id": 1, "created_at": -1 }`
  - `{ "user_id": 1, "type": 1, "created_at": -1 }`
  - `{ "user_id": 1, "tags": 1 }`
  - `{ "user_id": 1, "source.provider": 1, "source.external_id": 1 }`
  - Text index: `{ "title": "text", "content": "text", "tags": "text" }` for keyword/hybrid retrieval.

### 1.3 `documents`
Stores uploaded file metadata separately from extracted chunks. Raw binary files are stored on disk under `UPLOAD_DIR` (never as unbounded blobs inside MongoDB records).
```json
{
  "_id": "ObjectId",
  "user_id": "ObjectId",
  "knowledge_item_id": "ObjectId",
  "filename": "string (original sanitized name)",
  "content_type": "string",
  "file_size": "int (bytes)",
  "storage_location": "string (relative safe uuid filename)",
  "processing_status": "pending | processing | indexed | indexed_no_vector | failed",
  "error_message": "string | null",
  "created_at": "datetime (UTC)"
}
```
- **Indexes:** `{ "user_id": 1, "created_at": -1 }`, `{ "knowledge_item_id": 1 }`.

### 1.4 `document_chunks`
Stores chunked text and NVIDIA 1024-dimensional embeddings for semantic retrieval.
```json
{
  "_id": "ObjectId",
  "user_id": "ObjectId",
  "knowledge_item_id": "ObjectId",
  "document_id": "ObjectId | null",
  "chunk_text": "string",
  "chunk_index": "int",
  "embedding": ["float (1024 elements)"],
  "embedding_model": "string (e.g. nvidia/nv-embedqa-e5-v5)",
  "embedding_version": "string (e.g. v1)",
  "metadata": {
    "title": "string",
    "type": "string",
    "tags": ["string"]
  },
  "created_at": "datetime (UTC)"
}
```
- **Standard Indexes:** `{ "user_id": 1, "knowledge_item_id": 1, "chunk_index": 1 }`
- **Atlas Vector Search Index (`vector_index`):**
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

### 1.5 `conversations`
```json
{
  "_id": "ObjectId",
  "user_id": "ObjectId",
  "title": "string",
  "messages": [
    {
      "role": "user | assistant",
      "content": "string",
      "sources": [
        {
          "knowledge_item_id": "string",
          "title": "string",
          "type": "string",
          "excerpt": "string",
          "score": "float"
        }
      ],
      "created_at": "datetime (UTC)"
    }
  ],
  "created_at": "datetime (UTC)",
  "updated_at": "datetime (UTC)"
}
```
- **Indexes:** `{ "user_id": 1, "updated_at": -1 }`.

### 1.6 `graph_nodes` & `graph_edges`
- **`graph_nodes`:** `{ _id, user_id, knowledge_item_id, label, node_type, tags, updated_at }`
  - Indexes: `{ "user_id": 1, "knowledge_item_id": 1 }` (unique per user).
- **`graph_edges`:** `{ _id, user_id, source_node_id, target_node_id, relationship_type, confidence, evidence, updated_at }`
  - Indexes: `{ "user_id": 1, "relationship_type": 1 }`, `{ "user_id": 1, "source_node_id": 1, "target_node_id": 1 }`.

### 1.7 `integrations`
```json
{
  "_id": "ObjectId",
  "user_id": "ObjectId",
  "provider": "github | google_drive | linkedin",
  "provider_account_id": "string | null",
  "account_label": "string | null",
  "encrypted_tokens": "string (Fernet encrypted JSON) | null",
  "connection_status": "not_connected | connected | expired | error",
  "last_sync_at": "datetime | null",
  "last_error": "string | null",
  "created_at": "datetime (UTC)",
  "updated_at": "datetime (UTC)"
}
```
- **Indexes:** `{ "user_id": 1, "provider": 1 }` (unique).

## 2. Deletion & Update Consistency

- Updating a `knowledge_item`'s title or content recalculates `content_hash`. Only if changed does the backend purge existing `document_chunks` for that `knowledge_item_id` and re-generate chunks/embeddings, preventing duplicate or stale chunks.
- Deleting a `knowledge_item` deletes:
  1. Matching `document_chunks` (`knowledge_item_id`, `user_id`)
  2. Matching `documents` and the physical file in `UPLOAD_DIR`
  3. Matching `graph_nodes` and any `graph_edges` referencing that node
  4. The `knowledge_items` document itself
