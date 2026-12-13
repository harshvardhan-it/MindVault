"""Deterministic Knowledge Graph computation and persistence service."""

import math
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from pymongo.database import Database

from app.database import DOCUMENT_CHUNKS_COL, GRAPH_EDGES_COL, GRAPH_NODES_COL, KNOWLEDGE_ITEMS_COL
from app.schemas.graph import GraphEdgeResponse, GraphNodeResponse, GraphResponse


def _cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def _mean_vector(vectors: list[list[float]]) -> list[float]:
    if not vectors:
        return []
    dim = len(vectors[0])
    sums = [0.0] * dim
    for vec in vectors:
        if len(vec) != dim:
            continue
        for i, val in enumerate(vec):
            sums[i] += val
    count = len(vectors)
    return [s / count for s in sums]


def rebuild_user_graph(db: Database, user_id: ObjectId) -> GraphResponse:
    """Recompute nodes and genuine relationship edges for the user's saved knowledge."""
    items = list(db[KNOWLEDGE_ITEMS_COL].find({"user_id": user_id}))
    now = datetime.now(timezone.utc)

    db[GRAPH_EDGES_COL].delete_many({"user_id": user_id})
    db[GRAPH_NODES_COL].delete_many({"user_id": user_id})

    if not items:
        return GraphResponse(nodes=[], edges=[], relationship_counts={})

    node_records: list[dict[str, Any]] = []
    node_id_by_item: dict[ObjectId, ObjectId] = {}
    for item in items:
        node_oid = ObjectId()
        node_id_by_item[item["_id"]] = node_oid
        node_records.append(
            {
                "_id": node_oid,
                "user_id": user_id,
                "knowledge_item_id": item["_id"],
                "label": item["title"],
                "node_type": item["type"],
                "tags": item.get("tags", []),
                "updated_at": now,
            }
        )
    db[GRAPH_NODES_COL].insert_many(node_records)

    # Fetch stored embeddings to compute genuine semantic similarity edges when available
    chunk_vecs_by_item: dict[ObjectId, list[list[float]]] = defaultdict(list)
    for chunk in db[DOCUMENT_CHUNKS_COL].find(
        {"user_id": user_id, "embedding": {"$ne": None}},
        {"knowledge_item_id": 1, "embedding": 1},
    ):
        vec = chunk.get("embedding")
        if isinstance(vec, list) and vec:
            chunk_vecs_by_item[chunk["knowledge_item_id"]].append(vec)

    centroid_by_item: dict[ObjectId, list[float]] = {
        kid: _mean_vector(vecs) for kid, vecs in chunk_vecs_by_item.items() if vecs
    }

    edges: list[dict[str, Any]] = []
    edge_keys: set[tuple[ObjectId, ObjectId, str]] = set()

    def add_edge(
        item_a: ObjectId,
        item_b: ObjectId,
        rel_type: str,
        confidence: float,
        evidence: str,
    ) -> None:
        n1, n2 = node_id_by_item[item_a], node_id_by_item[item_b]
        ordered = (n1, n2) if str(n1) < str(n2) else (n2, n1)
        key = (ordered[0], ordered[1], rel_type)
        if key in edge_keys:
            return
        edge_keys.add(key)
        edges.append(
            {
                "_id": ObjectId(),
                "user_id": user_id,
                "source_node_id": ordered[0],
                "target_node_id": ordered[1],
                "relationship_type": rel_type,
                "confidence": round(confidence, 3),
                "evidence": evidence,
                "updated_at": now,
            }
        )

    # 1. Shared tags, shared source collection, and explicit references
    for i in range(len(items)):
        a = items[i]
        tags_a = set(a.get("tags", []))
        content_a_lower = a.get("content", "").lower()
        col_a = (a.get("source") or {}).get("collection_key")
        url_a = ((a.get("source") or {}).get("url") or "").strip().lower()
        title_a_lower = a["title"].strip().lower()

        for j in range(i + 1, len(items)):
            b = items[j]
            tags_b = set(b.get("tags", []))
            common_tags = sorted(tags_a & tags_b)
            if common_tags:
                union_size = len(tags_a | tags_b) or 1
                conf = min(0.98, 0.5 + 0.5 * (len(common_tags) / union_size))
                add_edge(
                    a["_id"],
                    b["_id"],
                    "shared_tag",
                    conf,
                    f"Shared tags: {', '.join(common_tags[:4])}",
                )

            col_b = (b.get("source") or {}).get("collection_key")
            if col_a and col_b and col_a == col_b:
                add_edge(
                    a["_id"],
                    b["_id"],
                    "shared_source",
                    0.85,
                    f"Same collection: {col_a}",
                )

            content_b_lower = b.get("content", "").lower()
            url_b = ((b.get("source") or {}).get("url") or "").strip().lower()
            title_b_lower = b["title"].strip().lower()

            explicit_hit = False
            if len(title_b_lower) >= 4 and f"[[{title_b_lower}]]" in content_a_lower:
                explicit_hit = True
            elif len(title_a_lower) >= 4 and f"[[{title_a_lower}]]" in content_b_lower:
                explicit_hit = True
            elif url_b and url_b in content_a_lower:
                explicit_hit = True
            elif url_a and url_a in content_b_lower:
                explicit_hit = True

            if explicit_hit:
                add_edge(
                    a["_id"],
                    b["_id"],
                    "explicit_reference",
                    0.95,
                    "Direct [[title]] or URL reference",
                )

    # 2. Semantic similarity edges (threshold 0.60, top-3 per node).
    # 0.60 was chosen from real vault data: same-subject notes cluster at
    # 0.60-0.70 cosine, unrelated items fall to 0.45 or below.
    semantic_candidates: dict[ObjectId, list[tuple[float, ObjectId]]] = defaultdict(list)
    embedded_ids = list(centroid_by_item.keys())
    for i in range(len(embedded_ids)):
        id_a = embedded_ids[i]
        for j in range(i + 1, len(embedded_ids)):
            id_b = embedded_ids[j]
            sim = _cosine_similarity(centroid_by_item[id_a], centroid_by_item[id_b])
            if sim >= 0.60:
                semantic_candidates[id_a].append((sim, id_b))
                semantic_candidates[id_b].append((sim, id_a))

    for id_a, neighbors in semantic_candidates.items():
        neighbors.sort(key=lambda pair: pair[0], reverse=True)
        for sim, id_b in neighbors[:3]:
            add_edge(
                id_a,
                id_b,
                "semantic_similarity",
                sim,
                f"Cosine similarity {sim:.2f}",
            )

    if edges:
        db[GRAPH_EDGES_COL].insert_many(edges)

    return _format_graph_response(node_records, edges)


def get_user_graph(db: Database, user_id: ObjectId, relationship_type: str | None = None) -> GraphResponse:
    """Return stored graph for user, building it automatically if items exist and nodes are missing."""
    item_count = db[KNOWLEDGE_ITEMS_COL].count_documents({"user_id": user_id})
    node_count = db[GRAPH_NODES_COL].count_documents({"user_id": user_id})
    if item_count > 0 and node_count != item_count:
        graph = rebuild_user_graph(db, user_id)
    else:
        nodes = list(db[GRAPH_NODES_COL].find({"user_id": user_id}))
        edges = list(db[GRAPH_EDGES_COL].find({"user_id": user_id}))
        graph = _format_graph_response(nodes, edges)

    if relationship_type:
        filtered_edges = [e for e in graph.edges if e.relationship_type == relationship_type]
        return GraphResponse(
            nodes=graph.nodes,
            edges=filtered_edges,
            relationship_counts=graph.relationship_counts,
        )
    return graph


def _format_graph_response(nodes: list[dict[str, Any]], edges: list[dict[str, Any]]) -> GraphResponse:
    counts: dict[str, int] = defaultdict(int)
    edge_responses = []
    for edge in edges:
        rel = edge["relationship_type"]
        counts[rel] += 1
        edge_responses.append(
            GraphEdgeResponse(
                id=str(edge["_id"]),
                source=str(edge["source_node_id"]),
                target=str(edge["target_node_id"]),
                relationship_type=rel,
                confidence=float(edge["confidence"]),
                evidence=edge.get("evidence"),
            )
        )

    node_responses = [
        GraphNodeResponse(
            id=str(n["_id"]),
            knowledge_item_id=str(n["knowledge_item_id"]),
            label=n["label"],
            node_type=n["node_type"],
            tags=n.get("tags", []),
        )
        for n in nodes
    ]

    return GraphResponse(
        nodes=node_responses,
        edges=edge_responses,
        relationship_counts=dict(counts),
    )
