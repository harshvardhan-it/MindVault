import { FormEvent, useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { StatusBadge, TypeBadge } from "../components/StatusBadge";
import { mindvaultApi } from "../services/mindvaultApi";
import type { KnowledgeItem } from "../types/api";
import { extractErrorMessage, formatDateTime, parseTagsInput } from "../utils/format";

export function ItemDetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();

  const [item, setItem] = useState<KnowledgeItem | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [editing, setEditing] = useState(false);
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [tagsRaw, setTagsRaw] = useState("");
  const [saving, setSaving] = useState(false);
  const [reindexing, setReindexing] = useState(false);

  const loadItem = useCallback(async () => {
    if (!id) return;
    setLoading(true);
    setError(null);
    try {
      const data = await mindvaultApi.getKnowledgeItem(id);
      setItem(data);
      setTitle(data.title);
      setContent(data.content);
      setTagsRaw(data.tags.join(", "));
    } catch (err) {
      setError(extractErrorMessage(err, "Could not load knowledge item."));
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    void loadItem();
  }, [loadItem]);

  const handleSave = async (e: FormEvent) => {
    e.preventDefault();
    if (!id) return;
    setSaving(true);
    setError(null);
    try {
      const updated = await mindvaultApi.updateKnowledgeItem(id, {
        title: title.trim(),
        content: content.trim(),
        tags: parseTagsInput(tagsRaw),
      });
      setItem(updated);
      setEditing(false);
    } catch (err) {
      setError(extractErrorMessage(err, "Failed to save changes."));
    } finally {
      setSaving(false);
    }
  };

  const handleReindex = async () => {
    if (!id) return;
    setReindexing(true);
    setError(null);
    try {
      const updated = await mindvaultApi.reindexKnowledgeItem(id);
      setItem(updated);
    } catch (err) {
      setError(extractErrorMessage(err, "Re-indexing failed."));
    } finally {
      setReindexing(false);
    }
  };

  const handleDelete = async () => {
    if (!item || !id) return;
    if (!window.confirm(`Delete "${item.title}" permanently?`)) return;
    try {
      await mindvaultApi.deleteKnowledgeItem(id);
      navigate("/knowledge", { replace: true });
    } catch (err) {
      setError(extractErrorMessage(err, "Delete failed."));
    }
  };

  if (loading) {
    return <div className="mv-panel">Loading knowledge item...</div>;
  }

  if (!item) {
    return (
      <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
        <div className="mv-notice mv-notice-error">{error || "Item not found."}</div>
        <div>
          <Link to="/knowledge" className="mv-btn mv-btn-secondary">
            Back to Library
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 20, maxWidth: 860 }}>
      <div className="mv-page-header">
        <div>
          <div style={{ marginBottom: 8 }}>
            <Link to="/knowledge" style={{ fontSize: "0.85rem", color: "var(--text-secondary)" }}>
              ← Back to My Knowledge
            </Link>
          </div>
          <h1>{item.title}</h1>
          <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap", marginTop: 10 }}>
            <TypeBadge type={item.type} />
            <StatusBadge status={item.processing_status} />
            <span className="mv-badge">{item.chunk_count} chunks</span>
            <span style={{ fontSize: "0.82rem", color: "var(--text-secondary)" }}>
              Updated {formatDateTime(item.updated_at)}
            </span>
          </div>
        </div>

        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <button
            type="button"
            className="mv-btn mv-btn-secondary mv-btn-sm"
            onClick={() => setEditing((v) => !v)}
          >
            {editing ? "Cancel edit" : "Edit"}
          </button>
          <button
            type="button"
            className="mv-btn mv-btn-secondary mv-btn-sm"
            onClick={() => void handleReindex()}
            disabled={reindexing}
          >
            {reindexing ? "Re-indexing..." : "Re-index"}
          </button>
          <button
            type="button"
            className="mv-btn mv-btn-danger mv-btn-sm"
            onClick={() => void handleDelete()}
          >
            Delete
          </button>
        </div>
      </div>

      {error && <div className="mv-notice mv-notice-error">{error}</div>}

      {item.processing_error && (
        <div className="mv-notice mv-notice-warn">
          <strong>Indexing notice:</strong> {item.processing_error}
        </div>
      )}

      {(item.source.url || item.source.filename) && (
        <div className="mv-panel" style={{ padding: "12px 16px", fontSize: "0.88rem" }}>
          {item.source.url && (
            <div>
              <strong>Source URL: </strong>
              <a href={item.source.url} target="_blank" rel="noreferrer">
                {item.source.url}
              </a>
            </div>
          )}
          {item.source.filename && (
            <div>
              <strong>Uploaded file: </strong>
              <span>{item.source.filename}</span>
            </div>
          )}
        </div>
      )}

      {editing ? (
        <form className="mv-panel" onSubmit={(e) => void handleSave(e)} style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <div className="mv-field">
            <label className="mv-label" htmlFor="edit-title">
              Title
            </label>
            <input
              id="edit-title"
              className="mv-input"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
            />
          </div>

          <div className="mv-field">
            <label className="mv-label" htmlFor="edit-content">
              Content
            </label>
            <textarea
              id="edit-content"
              className="mv-textarea"
              rows={12}
              required
              value={content}
              onChange={(e) => setContent(e.target.value)}
            />
          </div>

          <div className="mv-field">
            <label className="mv-label" htmlFor="edit-tags">
              Tags (comma-separated)
            </label>
            <input
              id="edit-tags"
              className="mv-input"
              value={tagsRaw}
              onChange={(e) => setTagsRaw(e.target.value)}
            />
          </div>

          <div>
            <button type="submit" className="mv-btn mv-btn-primary" disabled={saving}>
              {saving ? "Saving & re-indexing..." : "Save changes"}
            </button>
          </div>
        </form>
      ) : (
        <article className="mv-panel" style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          {item.tags.length > 0 && (
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
              {item.tags.map((t) => (
                <span key={t} className="mv-tag">
                  #{t}
                </span>
              ))}
            </div>
          )}
          <div
            style={{
              whiteSpace: "pre-wrap",
              lineHeight: 1.7,
              maxWidth: "70ch",
              color: "var(--text-primary)",
            }}
          >
            {item.content}
          </div>
        </article>
      )}
    </div>
  );
}
