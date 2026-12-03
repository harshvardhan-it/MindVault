import { FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";
import { mindvaultApi } from "../services/mindvaultApi";
import { extractErrorMessage, parseTagsInput } from "../utils/format";

type AddMode = "note" | "document" | "link";

export function AddKnowledgePage() {
  const navigate = useNavigate();
  const [mode, setMode] = useState<AddMode>("note");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Note fields
  const [noteTitle, setNoteTitle] = useState("");
  const [noteContent, setNoteContent] = useState("");
  const [noteTags, setNoteTags] = useState("");

  // Document fields
  const [docFile, setDocFile] = useState<File | null>(null);
  const [docTitle, setDocTitle] = useState("");
  const [docTags, setDocTags] = useState("");

  // Link fields
  const [linkUrl, setLinkUrl] = useState("");
  const [linkTitle, setLinkTitle] = useState("");
  const [linkNotes, setLinkNotes] = useState("");
  const [linkTags, setLinkTags] = useState("");

  const handleNoteSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const created = await mindvaultApi.createNote({
        title: noteTitle.trim(),
        content: noteContent.trim(),
        tags: parseTagsInput(noteTags),
      });
      navigate(`/knowledge/${created.id}`);
    } catch (err) {
      setError(extractErrorMessage(err, "Failed to save note."));
    } finally {
      setSubmitting(false);
    }
  };

  const handleDocumentSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!docFile) {
      setError("Please select a PDF or DOCX file.");
      return;
    }
    setError(null);
    setSubmitting(true);
    try {
      const form = new FormData();
      form.append("file", docFile);
      if (docTitle.trim()) form.append("title", docTitle.trim());
      if (docTags.trim()) form.append("tags", docTags.trim());
      const res = await mindvaultApi.uploadDocument(form);
      navigate(`/knowledge/${res.item.id}`);
    } catch (err) {
      setError(extractErrorMessage(err, "Document upload failed."));
    } finally {
      setSubmitting(false);
    }
  };

  const handleLinkSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const created = await mindvaultApi.createLink({
        url: linkUrl.trim(),
        title: linkTitle.trim() || undefined,
        notes: linkNotes.trim() || undefined,
        tags: parseTagsInput(linkTags),
      });
      navigate(`/knowledge/${created.id}`);
    } catch (err) {
      setError(extractErrorMessage(err, "Could not extract content from this web link."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 20, maxWidth: 760 }}>
      <div className="mv-page-header">
        <div>
          <h1>Add Knowledge</h1>
          <p className="mv-subtitle">
            Capture personal notes, upload PDF/DOCX documents, or extract readable content from a public web link.
          </p>
        </div>
      </div>

      <div>
        <div className="mv-tabs" role="tablist" aria-label="Knowledge input type">
          <button
            type="button"
            role="tab"
            aria-selected={mode === "note"}
            className={`mv-tab ${mode === "note" ? "active" : ""}`}
            onClick={() => {
              setMode("note");
              setError(null);
            }}
          >
            Write a Note
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={mode === "document"}
            className={`mv-tab ${mode === "document" ? "active" : ""}`}
            onClick={() => {
              setMode("document");
              setError(null);
            }}
          >
            Upload Document
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={mode === "link"}
            className={`mv-tab ${mode === "link" ? "active" : ""}`}
            onClick={() => {
              setMode("link");
              setError(null);
            }}
          >
            Save Web Link
          </button>
        </div>
      </div>

      {error && (
        <div className="mv-notice mv-notice-error" role="alert">
          {error}
        </div>
      )}

      {mode === "note" && (
        <form className="mv-panel" onSubmit={(e) => void handleNoteSubmit(e)} style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <div className="mv-field">
            <label className="mv-label" htmlFor="note-title">
              Title
            </label>
            <input
              id="note-title"
              className="mv-input"
              required
              value={noteTitle}
              onChange={(e) => setNoteTitle(e.target.value)}
              placeholder="e.g., Hybrid Retrieval Design Notes"
            />
          </div>

          <div className="mv-field">
            <label className="mv-label" htmlFor="note-content">
              Content
            </label>
            <textarea
              id="note-content"
              className="mv-textarea"
              rows={9}
              required
              value={noteContent}
              onChange={(e) => setNoteContent(e.target.value)}
              placeholder="Write your note here. Tip: reference another item with [[Exact Title]] to create an explicit graph link."
            />
          </div>

          <div className="mv-field">
            <label className="mv-label" htmlFor="note-tags">
              Tags (comma-separated)
            </label>
            <input
              id="note-tags"
              className="mv-input"
              value={noteTags}
              onChange={(e) => setNoteTags(e.target.value)}
              placeholder="architecture, search, research"
            />
          </div>

          <div>
            <button type="submit" className="mv-btn mv-btn-primary" disabled={submitting}>
              {submitting ? "Saving & indexing..." : "Save Note"}
            </button>
          </div>
        </form>
      )}

      {mode === "document" && (
        <form className="mv-panel" onSubmit={(e) => void handleDocumentSubmit(e)} style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <div className="mv-field">
            <label className="mv-label" htmlFor="doc-file">
              Document File (.pdf or .docx, max 15 MB)
            </label>
            <input
              id="doc-file"
              className="mv-input"
              type="file"
              accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
              required
              onChange={(e) => setDocFile(e.target.files?.[0] || null)}
            />
          </div>

          <div className="mv-field">
            <label className="mv-label" htmlFor="doc-title">
              Title (optional — defaults to filename)
            </label>
            <input
              id="doc-title"
              className="mv-input"
              value={docTitle}
              onChange={(e) => setDocTitle(e.target.value)}
              placeholder="Optional custom title"
            />
          </div>

          <div className="mv-field">
            <label className="mv-label" htmlFor="doc-tags">
              Tags (comma-separated)
            </label>
            <input
              id="doc-tags"
              className="mv-input"
              value={docTags}
              onChange={(e) => setDocTags(e.target.value)}
              placeholder="paper, reference, machine-learning"
            />
          </div>

          <div>
            <button type="submit" className="mv-btn mv-btn-primary" disabled={submitting}>
              {submitting ? "Extracting & indexing..." : "Upload & Process Document"}
            </button>
          </div>
        </form>
      )}

      {mode === "link" && (
        <form className="mv-panel" onSubmit={(e) => void handleLinkSubmit(e)} style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <div className="mv-field">
            <label className="mv-label" htmlFor="link-url">
              Public Web URL
            </label>
            <input
              id="link-url"
              className="mv-input"
              type="url"
              required
              value={linkUrl}
              onChange={(e) => setLinkUrl(e.target.value)}
              placeholder="https://..."
            />
          </div>

          <div className="mv-field">
            <label className="mv-label" htmlFor="link-title">
              Title (optional — extracted automatically when available)
            </label>
            <input
              id="link-title"
              className="mv-input"
              value={linkTitle}
              onChange={(e) => setLinkTitle(e.target.value)}
              placeholder="Optional title override"
            />
          </div>

          <div className="mv-field">
            <label className="mv-label" htmlFor="link-notes">
              Personal Notes (optional)
            </label>
            <textarea
              id="link-notes"
              className="mv-textarea"
              rows={4}
              value={linkNotes}
              onChange={(e) => setLinkNotes(e.target.value)}
              placeholder="Why are you saving this link?"
            />
          </div>

          <div className="mv-field">
            <label className="mv-label" htmlFor="link-tags">
              Tags (comma-separated)
            </label>
            <input
              id="link-tags"
              className="mv-input"
              value={linkTags}
              onChange={(e) => setLinkTags(e.target.value)}
              placeholder="article, web, reading"
            />
          </div>

          <div>
            <button type="submit" className="mv-btn mv-btn-primary" disabled={submitting}>
              {submitting ? "Fetching & indexing..." : "Fetch & Save Link"}
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
