"""Semantic (MongoDB Atlas Vector Search) and hybrid keyword retrieval service."""

import logging
import re
from collections import defaultdict
from typing import Any, Literal, Optional

from bson import ObjectId
from pymongo.database import Database

from app.config import Settings
from app.database import DOCUMENT_CHUNKS_COL, KNOWLEDGE_ITEMS_COL, db_manager
from app.schemas.search import SearchHit, SearchResponse
from app.services.embedding_service import EmbeddingService, NvidiaAPIError

logger = logging.getLogger(__name__)


def _keyword_score_chunks(
    db: Database,
    user_id: ObjectId,
    query: str,
    item_type: Optional[str] = None,
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Score chunks owned by user_id using token overlap on title/tags/chunk_text."""
    tokens = [t.lower() for t in re.findall(r"[A-Za-z0-9_+-]{2,}", query)]
    if not tokens:
        return []

    chunk_filter: dict[str, Any] = {"user_id": user_id}
    if item_type:
        chunk_filter["metadata.type"] = item_type

    candidates = list(db[DOCUMENT_CHUNKS_COL].find(chunk_filter))
    scored: list[dict[str, Any]] = []
    for chunk in candidates:
        text_lower = chunk.get("chunk_text", "").lower()
        meta = chunk.get("metadata") or {}
        title_lower = str(meta.get("title", "")).lower()
        tags_lower = " ".join(meta.get("tags", [])).lower()

        hits = 0.0
        for tok in tokens:
            if tok in title_lower:
                hits += 2.0
            if tok in tags_lower:
                hits += 1.5
            if tok in text_lower:
                hits += 1.0

        if hits > 0:
            score = min(1.0, hits / (len(tokens) * 2.5))
            scored.append(
                {
                    "knowledge_item_id": chunk["knowledge_item_id"],
                    "chunk_text": chunk.get("chunk_text", ""),
                    "score": round(score, 4),
                    "metadata": meta,
                }
            )

    scored.sort(key=lambda r: r["score"], reverse=True)
    return scored[:limit]


def _atlas_vector_search(
    db: Database,
    user_id: ObjectId,
    query_vector: list[float],
    settings: Settings,
    item_type: Optional[str] = None,
    limit: int = 15,
) -> tuple[list[dict[str, Any]], Optional[str]]:
    """Run MongoDB Atlas $vectorSearch strictly filtered by user_id."""
    vector_filter: dict[str, Any] = {"user_id": user_id}
    if item_type:
        vector_filter["metadata.type"] = item_type

    pipeline: list[dict[str, Any]] = [
        {
            "$vectorSearch": {
                "index": settings.mongodb_vector_index_name,
                "path": "embedding",
                "queryVector": query_vector,
                "numCandidates": max(60, limit * 6),
                "limit": limit,
                "filter": vector_filter,
            }
        },
        {
            "$project": {
                "_id": 1,
                "knowledge_item_id": 1,
                "chunk_text": 1,
                "metadata": 1,
                "score": {"$meta": "vectorSearchScore"},
            }
        },
    ]

    try:
        rows = list(db[DOCUMENT_CHUNKS_COL].aggregate(pipeline))
        return rows, None
    except Exception as exc:
        logger.info("Atlas $vectorSearch unavailable in current DB deployment: %s", exc)
        return [], (
            "MongoDB Atlas Vector Search is unavailable on the active database deployment. "
            "Configure an Atlas cluster with the 'vector_index' search index for true vector similarity."
        )


def search_knowledge(
    db: Database,
    user_id: ObjectId,
    query: str,
    settings: Settings,
    mode: Literal["hybrid", "vector", "keyword"] = "hybrid",
    item_type: Optional[str] = None,
    limit: int = 10,
    embedding_service: Optional[EmbeddingService] = None,
) -> SearchResponse:
    """Execute user-isolated semantic, keyword, or hybrid search with honest capability reporting."""
    clean_query = query.strip()
    if not clean_query:
        return SearchResponse(
            query=query,
            search_mode="unavailable",
            vector_search_available=False,
            nvidia_embeddings_available=settings.nvidia_configured,
            notice="Enter a search query.",
            results=[],
        )

    vector_rows: list[dict[str, Any]] = []
    vector_available = False
    notices: list[str] = []

    if mode in ("hybrid", "vector"):
        if not settings.nvidia_configured:
            notices.append(
                "NVIDIA_API_KEY is not configured; semantic embeddings are unavailable."
            )
        else:
            embedder = embedding_service or EmbeddingService(settings=settings)
            try:
                query_vec = embedder.generate_embeddings([clean_query], input_type="query")[0]
                vector_rows, vector_err = _atlas_vector_search(
                    db, user_id, query_vec, settings, item_type=item_type, limit=limit * 2
                )
                if vector_err is None:
                    vector_available = True
                else:
                    notices.append(vector_err)
            except NvidiaAPIError as exc:
                notices.append(f"Semantic query embedding failed: {exc.user_message}")

    keyword_rows: list[dict[str, Any]] = []
    if mode in ("hybrid", "keyword") or (mode == "vector" and not vector_available):
        keyword_rows = _keyword_score_chunks(
            db, user_id, clean_query, item_type=item_type, limit=limit * 2
        )

    # Determine honest search_mode reported to caller
    if vector_available and mode == "hybrid":
        reported_mode: Literal["hybrid_vector", "vector_only", "keyword_fallback", "unavailable"] = "hybrid_vector"
    elif vector_available and mode == "vector":
        reported_mode = "vector_only"
    elif mode == "keyword" or keyword_rows or not vector_available:
        reported_mode = "keyword_fallback"
        if mode != "keyword" and not notices:
            notices.append("Showing keyword matches because vector search is unavailable.")
    else:
        reported_mode = "unavailable"

    # Merge via Reciprocal Rank Fusion (or direct rank) keyed by knowledge_item_id
    combined: dict[ObjectId, dict[str, Any]] = {}
    rrf_scores: dict[ObjectId, float] = defaultdict(float)
    matched_sources: dict[ObjectId, set[str]] = defaultdict(set)

    for rank, row in enumerate(vector_rows, start=1):
        kid = row["knowledge_item_id"]
        rrf_scores[kid] += 1.0 / (40 + rank)
        matched_sources[kid].add("vector")
        if kid not in combined or float(row.get("score", 0)) > float(combined[kid].get("raw_score", 0)):
            combined[kid] = {
                "chunk_text": row.get("chunk_text", ""),
                "raw_score": float(row.get("score", 0.0)),
            }

    for rank, row in enumerate(keyword_rows, start=1):
        kid = row["knowledge_item_id"]
        weight = 0.7 if vector_available else 1.0
        rrf_scores[kid] += weight / (40 + rank)
        matched_sources[kid].add("keyword")
        if kid not in combined:
            combined[kid] = {
                "chunk_text": row.get("chunk_text", ""),
                "raw_score": float(row.get("score", 0.0)),
            }

    if not combined:
        return SearchResponse(
            query=clean_query,
            search_mode=reported_mode,
            vector_search_available=vector_available,
            nvidia_embeddings_available=settings.nvidia_configured,
            notice=" ".join(notices) if notices else None,
            results=[],
        )

    item_ids = list(combined.keys())
    items_by_id = {
        doc["_id"]: doc
        for doc in db[KNOWLEDGE_ITEMS_COL].find({"_id": {"$in": item_ids}, "user_id": user_id})
    }

    ranked_ids = sorted(
        [kid for kid in item_ids if kid in items_by_id],
        key=lambda kid: rrf_scores[kid],
        reverse=True,
    )[:limit]

    hits: list[SearchHit] = []
    for kid in ranked_ids:
        item_doc = items_by_id[kid]
        sources_set = matched_sources[kid]
        matched_by: Literal["hybrid", "vector", "keyword"]
        if "vector" in sources_set and "keyword" in sources_set:
            matched_by = "hybrid"
        elif "vector" in sources_set:
            matched_by = "vector"
        else:
            matched_by = "keyword"

        excerpt = combined[kid]["chunk_text"][:320].strip()
        display_score = round(combined[kid]["raw_score"] if vector_available else min(1.0, combined[kid]["raw_score"]), 4)
        hits.append(
            SearchHit(
                knowledge_item_id=str(kid),
                title=item_doc["title"],
                type=item_doc["type"],
                tags=item_doc.get("tags", []),
                excerpt=excerpt,
                score=display_score,
                matched_by=matched_by,
                created_at=item_doc["created_at"],
            )
        )

    return SearchResponse(
        query=clean_query,
        search_mode=reported_mode,
        vector_search_available=vector_available,
        nvidia_embeddings_available=settings.nvidia_configured,
        notice=" ".join(notices) if notices else None,
        results=hits,
    )
