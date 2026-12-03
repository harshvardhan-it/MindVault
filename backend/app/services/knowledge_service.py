"""Knowledge item CRUD, indexing, and cascading deletion service."""

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from bson import ObjectId
from fastapi import HTTPException, UploadFile, status
from pymongo import ASCENDING, DESCENDING
from pymongo.database import Database

from app.config import Settings
from app.database import (
    DOCUMENT_CHUNKS_COL,
    DOCUMENTS_COL,
    GRAPH_EDGES_COL,
    GRAPH_NODES_COL,
    KNOWLEDGE_ITEMS_COL,
)
from app.schemas.knowledge import (
    DocumentUploadResponse,
    KnowledgeItemResponse,
    KnowledgeListResponse,
    KnowledgeSource,
    KnowledgeType,
    LinkCreateRequest,
    NoteCreateRequest,
    NoteUpdateRequest,
)
from app.services.document_service import (
    extract_text_from_file,
    fetch_web_link_content,
    validate_and_save_upload,
)
from app.services.embedding_service import EmbeddingService, NvidiaAPIError, chunk_text, compute_content_hash
from app.utils.validators import normalize_tags, parse_object_id

logger = logging.getLogger(__name__)


def _build_summary(content: str, max_len: int = 220) -> str:
    compact = " ".join((content or "").split())
    if len(compact) <= max_len:
        return compact
    return compact[: max_len - 3].rstrip() + "..."


def serialize_knowledge_item(doc: dict[str, Any]) -> KnowledgeItemResponse:
    source_raw = doc.get("source") or {}
    source = KnowledgeSource(
        url=source_raw.get("url"),
        provider=source_raw.get("provider"),
        external_id=source_raw.get("external_id"),
        collection_key=source_raw.get("collection_key"),
        document_id=str(source_raw["document_id"]) if source_raw.get("document_id") else None,
        filename=source_raw.get("filename"),
    )
    return KnowledgeItemResponse(
        id=str(doc["_id"]),
        title=doc["title"],
        content=doc["content"],
        summary=doc.get("summary") or _build_summary(doc["content"]),
        type=doc["type"],
        tags=doc.get("tags", []),
        source=source,
        processing_status=doc.get("processing_status", "pending"),
        processing_error=doc.get("processing_error"),
        chunk_count=int(doc.get("chunk_count", 0)),
        created_at=doc["created_at"],
        updated_at=doc["updated_at"],
    )


def index_knowledge_item(
    db: Database,
    item_doc: dict[str, Any],
    settings: Settings,
    embedding_service: Optional[EmbeddingService] = None,
    force_reindex: bool = False,
) -> dict[str, Any]:
    """Chunk item text and generate NVIDIA embeddings, storing chunks cleanly in MongoDB."""
    item_id: ObjectId = item_doc["_id"]
    user_id: ObjectId = item_doc["user_id"]
    content_hash = compute_content_hash(item_doc["title"], item_doc["content"])

    existing_chunks = db[DOCUMENT_CHUNKS_COL].count_documents(
        {"user_id": user_id, "knowledge_item_id": item_id}
    )
    if (
        not force_reindex
        and item_doc.get("content_hash") == content_hash
        and item_doc.get("processing_status") == "indexed"
        and existing_chunks > 0
    ):
        return item_doc

    # Remove previous chunks before re-indexing to avoid duplicates
    db[DOCUMENT_CHUNKS_COL].delete_many({"user_id": user_id, "knowledge_item_id": item_id})

    text_for_embedding = f"{item_doc['title']}\n\n{item_doc['content']}".strip()
    chunks = chunk_text(text_for_embedding)
    if not chunks:
        db[KNOWLEDGE_ITEMS_COL].update_one(
            {"_id": item_id, "user_id": user_id},
            {
                "$set": {
                    "content_hash": content_hash,
                    "processing_status": "failed",
                    "processing_error": "No indexable text content found.",
                    "chunk_count": 0,
                    "updated_at": datetime.now(timezone.utc),
                }
            },
        )
        return db[KNOWLEDGE_ITEMS_COL].find_one({"_id": item_id})  # type: ignore[return-value]

    embedder = embedding_service or EmbeddingService(settings=settings)
    now = datetime.now(timezone.utc)
    document_id = (item_doc.get("source") or {}).get("document_id")

    try:
        vectors = embedder.generate_embeddings(chunks, input_type="passage")
        chunk_records = []
        for idx, (chunk_str, vec) in enumerate(zip(chunks, vectors)):
            chunk_records.append(
                {
                    "user_id": user_id,
                    "knowledge_item_id": item_id,
                    "document_id": document_id,
                    "chunk_text": chunk_str,
                    "chunk_index": idx,
                    "embedding": vec,
                    "embedding_model": settings.nvidia_embedding_model,
                    "embedding_version": settings.nvidia_embedding_version,
                    "metadata": {
                        "title": item_doc["title"],
                        "type": item_doc["type"],
                        "tags": item_doc.get("tags", []),
                    },
                    "created_at": now,
                }
            )
        if chunk_records:
            db[DOCUMENT_CHUNKS_COL].insert_many(chunk_records)

        status_val = "indexed"
        error_val = None
    except NvidiaAPIError as exc:
        logger.warning("Embedding skipped/failed for item %s: %s", item_id, exc.user_message)
        # Still persist text-only chunks without embeddings so keyword search works honestly,
        # while marking status clearly as indexed_no_vector.
        chunk_records = [
            {
                "user_id": user_id,
                "knowledge_item_id": item_id,
                "document_id": document_id,
                "chunk_text": chunk_str,
                "chunk_index": idx,
                "embedding": None,
                "embedding_model": None,
                "embedding_version": None,
                "metadata": {
                    "title": item_doc["title"],
                    "type": item_doc["type"],
                    "tags": item_doc.get("tags", []),
                },
                "created_at": now,
            }
            for idx, chunk_str in enumerate(chunks)
        ]
        if chunk_records:
            db[DOCUMENT_CHUNKS_COL].insert_many(chunk_records)
        status_val = "indexed_no_vector"
        error_val = exc.user_message

    db[KNOWLEDGE_ITEMS_COL].update_one(
        {"_id": item_id, "user_id": user_id},
        {
            "$set": {
                "content_hash": content_hash,
                "processing_status": status_val,
                "processing_error": error_val,
                "chunk_count": len(chunks),
                "updated_at": now,
            }
        },
    )
    if document_id:
        db[DOCUMENTS_COL].update_one(
            {"_id": document_id, "user_id": user_id},
            {"$set": {"processing_status": status_val, "error_message": error_val}},
        )

    return db[KNOWLEDGE_ITEMS_COL].find_one({"_id": item_id})  # type: ignore[return-value]


def create_note(
    db: Database,
    user_id: ObjectId,
    payload: NoteCreateRequest,
    settings: Settings,
    embedding_service: Optional[EmbeddingService] = None,
) -> KnowledgeItemResponse:
    now = datetime.now(timezone.utc)
    title = payload.title.strip()
    content = payload.content.strip()
    tags = normalize_tags(payload.tags)

    doc: dict[str, Any] = {
        "user_id": user_id,
        "title": title,
        "content": content,
        "summary": _build_summary(content),
        "type": "note",
        "tags": tags,
        "source": {},
        "content_hash": compute_content_hash(title, content),
        "processing_status": "processing",
        "processing_error": None,
        "chunk_count": 0,
        "created_at": now,
        "updated_at": now,
    }
    res = db[KNOWLEDGE_ITEMS_COL].insert_one(doc)
    doc["_id"] = res.inserted_id
    indexed_doc = index_knowledge_item(db, doc, settings, embedding_service=embedding_service, force_reindex=True)
    return serialize_knowledge_item(indexed_doc)


def create_link_item(
    db: Database,
    user_id: ObjectId,
    payload: LinkCreateRequest,
    settings: Settings,
    embedding_service: Optional[EmbeddingService] = None,
    resolve_dns: bool = True,
) -> KnowledgeItemResponse:
    now = datetime.now(timezone.utc)
    extracted_title, extracted_text = fetch_web_link_content(payload.url, resolve_dns=resolve_dns)
    title = (payload.title or "").strip() or extracted_title
    notes_part = (payload.notes or "").strip()
    full_content = f"{notes_part}\n\n---\nExtracted from {payload.url}:\n{extracted_text}".strip() if notes_part else extracted_text
    tags = normalize_tags(payload.tags)

    doc: dict[str, Any] = {
        "user_id": user_id,
        "title": title[:200],
        "content": full_content,
        "summary": _build_summary(full_content),
        "type": "link",
        "tags": tags,
        "source": {"url": payload.url.strip()},
        "content_hash": compute_content_hash(title, full_content),
        "processing_status": "processing",
        "processing_error": None,
        "chunk_count": 0,
        "created_at": now,
        "updated_at": now,
    }
    res = db[KNOWLEDGE_ITEMS_COL].insert_one(doc)
    doc["_id"] = res.inserted_id
    indexed_doc = index_knowledge_item(db, doc, settings, embedding_service=embedding_service, force_reindex=True)
    return serialize_knowledge_item(indexed_doc)


def upload_document_item(
    db: Database,
    user_id: ObjectId,
    upload: UploadFile,
    tags_raw: list[str],
    title_override: Optional[str],
    settings: Settings,
    embedding_service: Optional[EmbeddingService] = None,
) -> DocumentUploadResponse:
    original_name, content_type, file_size, dest_path, stored_name = validate_and_save_upload(upload, settings)
    ext = Path(original_name).suffix.lower()
    now = datetime.now(timezone.utc)

    try:
        extracted_text = extract_text_from_file(dest_path, ext)
    except Exception as exc:
        # Clean up invalid/unreadable upload file and report failure honestly
        if dest_path.exists():
            dest_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Document could not be processed: {exc}",
        ) from exc

    doc_record = {
        "user_id": user_id,
        "knowledge_item_id": None,
        "filename": original_name,
        "content_type": content_type,
        "file_size": file_size,
        "storage_location": stored_name,
        "processing_status": "processing",
        "error_message": None,
        "created_at": now,
    }
    doc_res = db[DOCUMENTS_COL].insert_one(doc_record)
    document_id = doc_res.inserted_id

    title = (title_override or "").strip() or Path(original_name).stem.replace("_", " ").strip() or original_name
    tags = normalize_tags(tags_raw)

    item_doc: dict[str, Any] = {
        "user_id": user_id,
        "title": title[:200],
        "content": extracted_text,
        "summary": _build_summary(extracted_text),
        "type": "document",
        "tags": tags,
        "source": {
            "document_id": document_id,
            "filename": original_name,
        },
        "content_hash": compute_content_hash(title, extracted_text),
        "processing_status": "processing",
        "processing_error": None,
        "chunk_count": 0,
        "created_at": now,
        "updated_at": now,
    }
    item_res = db[KNOWLEDGE_ITEMS_COL].insert_one(item_doc)
    item_doc["_id"] = item_res.inserted_id
    db[DOCUMENTS_COL].update_one({"_id": document_id}, {"$set": {"knowledge_item_id": item_res.inserted_id}})

    indexed_doc = index_knowledge_item(db, item_doc, settings, embedding_service=embedding_service, force_reindex=True)
    return DocumentUploadResponse(
        item=serialize_knowledge_item(indexed_doc),
        document_id=str(document_id),
        filename=original_name,
        file_size=file_size,
    )


def list_knowledge_items(
    db: Database,
    user_id: ObjectId,
    item_type: Optional[KnowledgeType] = None,
    tag: Optional[str] = None,
    q: Optional[str] = None,
    sort_by: str = "created_at",
    sort_order: str = "desc",
    page: int = 1,
    page_size: int = 20,
) -> KnowledgeListResponse:
    query: dict[str, Any] = {"user_id": user_id}
    if item_type:
        query["type"] = item_type
    if tag:
        query["tags"] = tag.strip().lower()
    if q and q.strip():
        escaped = q.strip()
        query["$or"] = [
            {"title": {"$regex": escaped, "$options": "i"}},
            {"content": {"$regex": escaped, "$options": "i"}},
            {"tags": {"$regex": escaped, "$options": "i"}},
        ]

    sort_field = "updated_at" if sort_by == "updated_at" else "created_at"
    direction = ASCENDING if sort_order == "asc" else DESCENDING
    skip = (max(1, page) - 1) * page_size

    total = db[KNOWLEDGE_ITEMS_COL].count_documents(query)
    cursor = (
        db[KNOWLEDGE_ITEMS_COL]
        .find(query)
        .sort(sort_field, direction)
        .skip(skip)
        .limit(page_size)
    )
    items = [serialize_knowledge_item(doc) for doc in cursor]

    # Collect distinct tags for filter UI scoped strictly to this user
    available_tags = sorted(
        {
            t
            for doc in db[KNOWLEDGE_ITEMS_COL].find({"user_id": user_id}, {"tags": 1})
            for t in doc.get("tags", [])
        }
    )

    return KnowledgeListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        available_tags=available_tags,
    )


def get_knowledge_item(db: Database, user_id: ObjectId, item_id_str: str) -> KnowledgeItemResponse:
    item_id = parse_object_id(item_id_str, "knowledge item id")
    doc = db[KNOWLEDGE_ITEMS_COL].find_one({"_id": item_id, "user_id": user_id})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Knowledge item not found.")
    return serialize_knowledge_item(doc)


def update_knowledge_item(
    db: Database,
    user_id: ObjectId,
    item_id_str: str,
    payload: NoteUpdateRequest,
    settings: Settings,
    embedding_service: Optional[EmbeddingService] = None,
) -> KnowledgeItemResponse:
    item_id = parse_object_id(item_id_str, "knowledge item id")
    existing = db[KNOWLEDGE_ITEMS_COL].find_one({"_id": item_id, "user_id": user_id})
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Knowledge item not found.")

    updates: dict[str, Any] = {"updated_at": datetime.now(timezone.utc)}
    if payload.title is not None:
        updates["title"] = payload.title.strip()
    if payload.content is not None:
        updates["content"] = payload.content.strip()
        updates["summary"] = _build_summary(updates["content"])
    if payload.tags is not None:
        updates["tags"] = normalize_tags(payload.tags)

    new_title = updates.get("title", existing["title"])
    new_content = updates.get("content", existing["content"])
    new_hash = compute_content_hash(new_title, new_content)
    content_changed = new_hash != existing.get("content_hash")

    db[KNOWLEDGE_ITEMS_COL].update_one({"_id": item_id, "user_id": user_id}, {"$set": updates})
    updated_doc = db[KNOWLEDGE_ITEMS_COL].find_one({"_id": item_id, "user_id": user_id})
    assert updated_doc is not None

    if content_changed:
        updated_doc = index_knowledge_item(
            db, updated_doc, settings, embedding_service=embedding_service, force_reindex=True
        )
    elif payload.tags is not None:
        db[DOCUMENT_CHUNKS_COL].update_many(
            {"user_id": user_id, "knowledge_item_id": item_id},
            {"$set": {"metadata.tags": updated_doc.get("tags", [])}},
        )

    return serialize_knowledge_item(updated_doc)


def reindex_knowledge_item(
    db: Database,
    user_id: ObjectId,
    item_id_str: str,
    settings: Settings,
    embedding_service: Optional[EmbeddingService] = None,
) -> KnowledgeItemResponse:
    item_id = parse_object_id(item_id_str, "knowledge item id")
    doc = db[KNOWLEDGE_ITEMS_COL].find_one({"_id": item_id, "user_id": user_id})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Knowledge item not found.")
    updated = index_knowledge_item(
        db, doc, settings, embedding_service=embedding_service, force_reindex=True
    )
    return serialize_knowledge_item(updated)


def delete_knowledge_item(
    db: Database,
    user_id: ObjectId,
    item_id_str: str,
    settings: Settings,
) -> None:
    item_id = parse_object_id(item_id_str, "knowledge item id")
    existing = db[KNOWLEDGE_ITEMS_COL].find_one({"_id": item_id, "user_id": user_id})
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Knowledge item not found.")

    # Cascade delete document files & document metadata
    doc_records = list(db[DOCUMENTS_COL].find({"user_id": user_id, "knowledge_item_id": item_id}))
    for doc_rec in doc_records:
        storage_loc = doc_rec.get("storage_location")
        if storage_loc:
            target = (settings.upload_path / storage_loc).resolve()
            if target.parent == settings.upload_path.resolve() and target.exists():
                target.unlink(missing_ok=True)
    db[DOCUMENTS_COL].delete_many({"user_id": user_id, "knowledge_item_id": item_id})

    # Cascade delete chunks
    db[DOCUMENT_CHUNKS_COL].delete_many({"user_id": user_id, "knowledge_item_id": item_id})

    # Cascade delete graph nodes and attached edges
    node_docs = list(db[GRAPH_NODES_COL].find({"user_id": user_id, "knowledge_item_id": item_id}))
    if node_docs:
        node_ids = [n["_id"] for n in node_docs]
        db[GRAPH_EDGES_COL].delete_many(
            {
                "user_id": user_id,
                "$or": [{"source_node_id": {"$in": node_ids}}, {"target_node_id": {"$in": node_ids}}],
            }
        )
        db[GRAPH_NODES_COL].delete_many({"user_id": user_id, "knowledge_item_id": item_id})

    db[KNOWLEDGE_ITEMS_COL].delete_one({"_id": item_id, "user_id": user_id})
