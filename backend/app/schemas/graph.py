"""Knowledge Graph schemas."""

from typing import List, Literal, Optional

from pydantic import BaseModel, Field

RelationshipType = Literal[
    "shared_tag",
    "explicit_reference",
    "shared_source",
    "semantic_similarity",
]


class GraphNodeResponse(BaseModel):
    id: str
    knowledge_item_id: str
    label: str
    node_type: str
    tags: List[str] = Field(default_factory=list)


class GraphEdgeResponse(BaseModel):
    id: str
    source: str
    target: str
    relationship_type: RelationshipType
    confidence: float
    evidence: Optional[str] = None


class GraphResponse(BaseModel):
    nodes: List[GraphNodeResponse]
    edges: List[GraphEdgeResponse]
    relationship_counts: dict[str, int] = Field(default_factory=dict)
