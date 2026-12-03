"""Document upload extraction (PDF/DOCX) and safe web link text extraction."""

import logging
import uuid
from pathlib import Path
from typing import Tuple

import fitz  # PyMuPDF
import httpx
from bs4 import BeautifulSoup
from docx import Document as DocxDocument
from fastapi import HTTPException, UploadFile, status

from app.config import Settings
from app.utils.validators import sanitize_filename, validate_public_http_url

logger = logging.getLogger(__name__)

ALLOWED_EXTENSIONS = {".pdf", ".docx"}
ALLOWED_CONTENT_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/octet-stream",  # Some browsers send octet-stream for .docx
}


def validate_and_save_upload(upload: UploadFile, settings: Settings) -> Tuple[str, str, int, Path, str]:
    """Validate uploaded PDF/DOCX file, persist under UPLOAD_DIR, and return metadata."""
    original_name = sanitize_filename(upload.filename or "document")
    ext = Path(original_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file type. Only PDF (.pdf) and Word (.docx) files are allowed.",
        )

    content_type = (upload.content_type or "application/octet-stream").lower()
    if content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported content type '{content_type}'. Upload a PDF or DOCX file.",
        )

    raw_bytes = upload.file.read(settings.max_upload_bytes + 1)
    if len(raw_bytes) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if len(raw_bytes) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds the maximum limit of {settings.max_upload_size_mb} MB.",
        )

    stored_name = f"{uuid.uuid4().hex}{ext}"
    dest_path = (settings.upload_path / stored_name).resolve()
    if dest_path.parent != settings.upload_path.resolve():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid upload path.")

    dest_path.write_bytes(raw_bytes)
    return original_name, content_type, len(raw_bytes), dest_path, stored_name


def extract_text_from_file(file_path: Path, extension: str) -> str:
    """Extract readable text from a stored PDF or DOCX document."""
    ext = extension.lower()
    if ext == ".pdf":
        return _extract_pdf_text(file_path)
    if ext == ".docx":
        return _extract_docx_text(file_path)
    raise ValueError(f"Unsupported extension '{ext}' for text extraction.")


def _extract_pdf_text(file_path: Path) -> str:
    pages: list[str] = []
    with fitz.open(file_path) as doc:
        for page in doc:
            text = page.get_text("text").strip()
            if text:
                pages.append(text)
    extracted = "\n\n".join(pages).strip()
    if not extracted:
        raise ValueError("No extractable text found in PDF (it may be scanned or image-only).")
    return extracted


def _extract_docx_text(file_path: Path) -> str:
    doc = DocxDocument(str(file_path))
    parts: list[str] = []
    for para in doc.paragraphs:
        if para.text and para.text.strip():
            parts.append(para.text.strip())
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text and c.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    extracted = "\n".join(parts).strip()
    if not extracted:
        raise ValueError("No extractable text found in DOCX file.")
    return extracted


def fetch_web_link_content(raw_url: str, resolve_dns: bool = True) -> Tuple[str, str]:
    """Fetch public HTTP(S) page safely and extract title + readable text."""
    url = validate_public_http_url(raw_url, resolve_dns=resolve_dns)
    headers = {
        "User-Agent": "MindVault/1.0 (+personal-knowledge-fetcher)",
        "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9",
    }
    try:
        with httpx.Client(timeout=12.0, follow_redirects=True, max_redirects=4) as client:
            resp = client.get(url, headers=headers)
    except httpx.TimeoutException as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Timed out while fetching the web page.",
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Could not connect to the target URL.",
        ) from exc

    if resp.status_code >= 400:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Target site refused extraction (HTTP {resp.status_code}).",
        )

    content_type = resp.headers.get("content-type", "").lower()
    if "text/plain" in content_type or "text/markdown" in content_type:
        body = resp.text[:150000].strip()
        if not body:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="The page returned empty text content.",
            )
        return url, body

    if "html" not in content_type and content_type:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Cannot extract readable text from content type '{content_type}'.",
        )

    soup = BeautifulSoup(resp.text[:500000], "html.parser")
    for tag in soup(["script", "style", "noscript", "svg", "nav", "footer", "header"]):
        tag.decompose()

    title = (soup.title.string.strip() if soup.title and soup.title.string else "") or url
    main_node = soup.find("article") or soup.find("main") or soup.body or soup
    lines = [line.strip() for line in main_node.get_text(separator="\n").splitlines() if line.strip()]
    extracted_text = "\n".join(lines)[:150000].strip()
    if not extracted_text:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No readable article text could be extracted from this page (it may require JavaScript or authentication).",
        )
    return title[:200], extracted_text
