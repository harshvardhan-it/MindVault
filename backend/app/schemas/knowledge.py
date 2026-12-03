"""Knowledge items, notes, links, and documents schemas."""

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

KnowledgeType = Literal["note", "document", "link", "github", "google_drive", "linkedin"]
ProcessingStatus = Literal["pending", "processing", "indexed", "indexed_no_vector", "failed"]


class KnowledgeSource(BaseModel):
    url: Optional[str] = None
    provider: Optional[str] = None
    external_id: Optional[str] = None
    collection_key: Optional[str] = None
    document_id: Optional[str] = None
    filename: Optional[str] = None


class NoteCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1, max_length=150000)
    tags: List[str] = Field(default_factory=list, max_length=25)


class NoteUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    content: Optional[str] = Field(default=None, min_length=1, max_length=150000)
    tags: Optional[List[str]] = Field(default=None, max_length=25)


class LinkCreateRequest(BaseModel):
    url: str = Field(min_length=8, max_length=2048)
    title: Optional[str] = Field(default=None, max_length=200)
    notes: Optional[str] = Field(default=None, max_length=20000)
    tags: List[str] = Field(default_factory=list, max_length=25)


class KnowledgeItemResponse(BaseModel):
    id: str
    title: str
    content: str
    summary: str
    type: KnowledgeType
    tags: List[str]
    source: KnowledgeSource
    processing_status: ProcessingStatus
    processing_error: Optional[str] = None
    chunk_count: int = 0
    created_at: datetime
    updated_at: datetime


class KnowledgeListResponse(BaseModel):
    items: List[KnowledgeItemResponse]
    total: int
    page: int
    page_size: int
    available_tags: List[str] = Field(default_factory=list)


class DocumentUploadResponse(BaseModel):
    item: KnowledgeItemResponse
    document_id: str
    filename: str
    file_size: int
