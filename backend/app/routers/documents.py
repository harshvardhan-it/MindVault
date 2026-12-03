"""Document upload and metadata API routes."""

from typing import Any, Optional

from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from pymongo import DESCENDING
from pymongo.database import Database

from app.config import Settings, get_settings
from app.database import DOCUMENTS_COL, get_database
from app.schemas.knowledge import DocumentUploadResponse
from app.services.auth_service import get_current_user
from app.services.knowledge_service import upload_document_item

router = APIRouter(prefix="/api/documents", tags=["Documents"])


@router.post("/upload", response_model=DocumentUploadResponse, status_code=status.HTTP_201_CREATED)
def upload_document(
    file: UploadFile = File(...),
    title: Optional[str] = Form(default=None),
    tags: str = Form(default=""),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
    settings: Settings = Depends(get_settings),
) -> DocumentUploadResponse:
    parsed_tags = [t.strip() for t in tags.split(",") if t.strip()] if tags else []
    return upload_document_item(
        db=db,
        user_id=current_user["_id"],
        upload=file,
        tags_raw=parsed_tags,
        title_override=title,
        settings=settings,
    )


@router.get("")
def list_documents(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> list[dict[str, Any]]:
    docs = db[DOCUMENTS_COL].find({"user_id": current_user["_id"]}).sort("created_at", DESCENDING).limit(100)
    return [
        {
            "id": str(d["_id"]),
            "knowledge_item_id": str(d["knowledge_item_id"]) if d.get("knowledge_item_id") else None,
            "filename": d["filename"],
            "content_type": d["content_type"],
            "file_size": d["file_size"],
            "processing_status": d["processing_status"],
            "error_message": d.get("error_message"),
            "created_at": d["created_at"],
        }
        for d in docs
    ]
