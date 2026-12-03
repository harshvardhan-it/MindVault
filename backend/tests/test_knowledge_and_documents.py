"""Tests for notes CRUD, PDF/DOCX extraction, link validation, and cascade deletion."""

import io
from typing import Any

import fitz
from docx import Document as DocxDocument
from fastapi.testclient import TestClient

from app.database import DOCUMENT_CHUNKS_COL, DOCUMENTS_COL
from tests.conftest import register_and_login


def _make_pdf_bytes(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def _make_docx_bytes(text: str) -> bytes:
    doc = DocxDocument()
    doc.add_paragraph(text)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_note_crud_and_cascade_delete(client: TestClient, mock_db: Any) -> None:
    headers = register_and_login(client, "Note User", "notes@example.com")

    created = client.post(
        "/api/knowledge/notes",
        headers=headers,
        json={
            "title": "Distributed Systems",
            "content": "Raft consensus guarantees leader election and log replication.",
            "tags": ["Systems", "  raft ", "systems"],
        },
    )
    assert created.status_code == 201
    item = created.json()
    assert item["tags"] == ["systems", "raft"]
    assert item["chunk_count"] >= 1
    # Without NVIDIA_API_KEY, status honestly reflects indexed_no_vector
    assert item["processing_status"] == "indexed_no_vector"

    # Update note
    updated = client.put(
        f"/api/knowledge/{item['id']}",
        headers=headers,
        json={"content": "Raft and Paxos are consensus protocols."},
    )
    assert updated.status_code == 200
    assert "Paxos" in updated.json()["content"]

    # Delete note cascades to chunks
    deleted = client.delete(f"/api/knowledge/{item['id']}", headers=headers)
    assert deleted.status_code == 200
    assert mock_db[DOCUMENT_CHUNKS_COL].count_documents({}) == 0


def test_pdf_and_docx_upload_and_validation(client: TestClient, mock_db: Any) -> None:
    headers = register_and_login(client, "Doc User", "docs@example.com")

    # Reject disallowed extension
    bad_ext = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400

    # Reject empty file
    empty_pdf = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"file": ("empty.pdf", b"", "application/pdf")},
    )
    assert empty_pdf.status_code == 400

    # Valid PDF upload with path traversal filename gets sanitized
    pdf_bytes = _make_pdf_bytes("MindVault PDF extraction test for retrieval.")
    pdf_resp = client.post(
        "/api/documents/upload",
        headers=headers,
        data={"tags": "research, pdf"},
        files={"file": ("../../etc/architecture_notes.pdf", pdf_bytes, "application/pdf")},
    )
    assert pdf_resp.status_code == 201, pdf_resp.text
    pdf_data = pdf_resp.json()
    assert "MindVault PDF extraction test" in pdf_data["item"]["content"]
    assert "/" not in pdf_data["filename"]
    assert "\\" not in pdf_data["filename"]

    # Valid DOCX upload
    docx_bytes = _make_docx_bytes("MindVault DOCX extraction test content.")
    docx_resp = client.post(
        "/api/documents/upload",
        headers=headers,
        files={
            "file": (
                "design.docx",
                docx_bytes,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert docx_resp.status_code == 201, docx_resp.text
    assert "MindVault DOCX extraction test" in docx_resp.json()["item"]["content"]

    # Deleting PDF item removes its documents metadata
    item_id = pdf_data["item"]["id"]
    client.delete(f"/api/knowledge/{item_id}", headers=headers)
    assert mock_db[DOCUMENTS_COL].count_documents({}) == 1


def test_web_link_ssrf_blocking_and_extraction(client: TestClient, monkeypatch: Any) -> None:
    headers = register_and_login(client, "Link User", "links@example.com")

    # SSRF localhost and metadata IPs must be rejected
    for bad_url in [
        "http://127.0.0.1:8000/secret",
        "http://localhost:5173",
        "http://169.254.169.254/latest/meta-data/",
        "ftp://example.com/file",
    ]:
        res = client.post("/api/knowledge/links", headers=headers, json={"url": bad_url})
        assert res.status_code == 400

    # Valid public link extraction (mocked HTTP fetch)
    monkeypatch.setattr(
        "app.services.knowledge_service.fetch_web_link_content",
        lambda url, resolve_dns=True: ("Vector Search Guide", "Dense embeddings capture semantic meaning."),
    )
    ok = client.post(
        "/api/knowledge/links",
        headers=headers,
        json={"url": "https://example.com/vector-search", "tags": ["ai", "search"]},
    )
    assert ok.status_code == 201
    assert ok.json()["title"] == "Vector Search Guide"
    assert ok.json()["source"]["url"] == "https://example.com/vector-search"
