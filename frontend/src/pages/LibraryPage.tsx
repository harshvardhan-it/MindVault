import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { StatusBadge, TypeBadge } from "../components/StatusBadge";
import { mindvaultApi } from "../services/mindvaultApi";
import type { KnowledgeItem, KnowledgeType } from "../types/api";
import { extractErrorMessage, formatDate } from "../utils/format";

export function LibraryPage() {
  const [items, setItems] = useState<KnowledgeItem[]>([]);
  const [total, setTotal] = useState(0);
  const [availableTags, setAvailableTags] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [q, setQ] = useState("");
  const [typeFilter, setTypeFilter] = useState<KnowledgeType | "">("");
  const [tagFilter, setTagFilter] = useState("");
  const [sortOrder, setSortOrder] = useState<"desc" | "asc">("desc");
  const [page, setPage] = useState(1);
  const pageSize = 15;

  const loadLibrary = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await mindvaultApi.listKnowledge({
        type: typeFilter,
        tag: tagFilter,
        q: q.trim(),
        sort_by: "created_at",
        sort_order: sortOrder,
        page,
        page_size: pageSize,
      });
      setItems(res.items);
      setTotal(res.total);
      setAvailableTags(res.available_tags);
    } catch (err) {
      setError(extractErrorMessage(err, "Could not load knowledge library."));
    } finally {
      setLoading(false);
    }
  }, [typeFilter, tagFilter, q, sortOrder, page]);

  useEffect(() => {
    void loadLibrary();
  }, [loadLibrary]);

  const handleDelete = async (id: string, title: string) => {
    if (!window.confirm(`Delete "${title}" and its indexed chunks?`)) return;
    try {
      await mindvaultApi.deleteKnowledgeItem(id);
      await loadLibrary();
    } catch (err) {
      setError(extractErrorMessage(err, "Failed to delete item."));
    }
  };

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>
      <div className="mv-page-header">
        <div>
          <h1>My Knowledge</h1>
          <p className="mv-subtitle">
            Browse, filter, edit, and manage all notes, documents, links, and synced sources.
          </p>
        </div>
        <Link to="/add" className="mv-btn mv-btn-primary">
          + Add Knowledge
        </Link>
      </div>

      {/* Filters Bar */}
      <div className="mv-panel" style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center" }}>
        <input
          className="mv-input"
          style={{ flex: "1 1 220px" }}
          type="search"
          value={q}
          onChange={(e) => {
            setQ(e.target.value);
            setPage(1);
          }}
          placeholder="Filter by title, text, or tag..."
          aria-label="Filter library"
        />

        <select
          className="mv-select"
          style={{ width: 150 }}
          value={typeFilter}
          onChange={(e) => {
            setTypeFilter(e.target.value as KnowledgeType | "");
            setPage(1);
          }}
          aria-label="Filter by type"
        >
          <option value="">All types</option>
          <option value="note">Notes</option>
          <option value="document">Documents</option>
          <option value="link">Web Links</option>
          <option value="github">GitHub</option>
          <option value="google_drive">Google Drive</option>
          <option value="linkedin">LinkedIn</option>
        </select>

        <select
          className="mv-select"
          style={{ width: 150 }}
          value={tagFilter}
          onChange={(e) => {
            setTagFilter(e.target.value);
            setPage(1);
          }}
          aria-label="Filter by tag"
        >
          <option value="">All tags</option>
          {availableTags.map((tag) => (
            <option key={tag} value={tag}>
              #{tag}
            </option>
          ))}
        </select>

        <select
          className="mv-select"
          style={{ width: 145 }}
          value={sortOrder}
          onChange={(e) => setSortOrder(e.target.value as "desc" | "asc")}
          aria-label="Sort order"
        >
          <option value="desc">Newest first</option>
          <option value="asc">Oldest first</option>
        </select>
      </div>

      {error && <div className="mv-notice mv-notice-error">{error}</div>}

      {loading ? (
        <div className="mv-panel" style={{ color: "var(--text-secondary)" }}>
          Loading knowledge items...
        </div>
      ) : items.length === 0 ? (
        <div className="mv-panel-muted" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          <h3>No matching knowledge items</h3>
          <p style={{ color: "var(--text-secondary)" }}>
            {q || typeFilter || tagFilter
              ? "Try clearing your search or filter criteria."
              : "Your knowledge library is empty. Add your first note, document, or link."}
          </p>
          <div>
            {q || typeFilter || tagFilter ? (
              <button
                type="button"
                className="mv-btn mv-btn-secondary"
                onClick={() => {
                  setQ("");
                  setTypeFilter("");
                  setTagFilter("");
                  setPage(1);
                }}
              >
                Reset filters
              </button>
            ) : (
              <Link to="/add" className="mv-btn mv-btn-primary">
                Add Knowledge
              </Link>
            )}
          </div>
        </div>
      ) : (
        <>
          <div className="mv-list">
            {items.map((item) => (
              <div key={item.id} className="mv-list-row">
                <div style={{ minWidth: 0, flex: 1 }}>
                  <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                    <Link to={`/knowledge/${item.id}`} style={{ fontWeight: 600, fontSize: "0.98rem" }}>
                      {item.title}
                    </Link>
                    <TypeBadge type={item.type} />
                    <StatusBadge status={item.processing_status} />
                  </div>
                  <p style={{ color: "var(--text-secondary)", fontSize: "0.88rem", marginTop: 6 }}>
                    {item.summary}
                  </p>
                  {item.tags.length > 0 && (
                    <div style={{ display: "flex", gap: 6, flexWrap: "wrap", marginTop: 8 }}>
                      {item.tags.map((t) => (
                        <span key={t} className="mv-tag">
                          #{t}
                        </span>
                      ))}
                    </div>
                  )}
                </div>

                <div style={{ display: "flex", flexDirection: "column", alignItems: "flex-end", gap: 8 }}>
                  <span style={{ fontSize: "0.8rem", color: "var(--text-secondary)", whiteSpace: "nowrap" }}>
                    {formatDate(item.created_at)}
                  </span>
                  <div style={{ display: "flex", gap: 6 }}>
                    <Link to={`/knowledge/${item.id}`} className="mv-btn mv-btn-secondary mv-btn-sm">
                      Open
                    </Link>
                    <button
                      type="button"
                      className="mv-btn mv-btn-danger mv-btn-sm"
                      onClick={() => void handleDelete(item.id, item.title)}
                    >
                      Delete
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>

          {totalPages > 1 && (
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <span style={{ fontSize: "0.85rem", color: "var(--text-secondary)" }}>
                Page {page} of {totalPages} ({total} items)
              </span>
              <div style={{ display: "flex", gap: 8 }}>
                <button
                  type="button"
                  className="mv-btn mv-btn-secondary mv-btn-sm"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => p - 1)}
                >
                  Previous
                </button>
                <button
                  type="button"
                  className="mv-btn mv-btn-secondary mv-btn-sm"
                  disabled={page >= totalPages}
                  onClick={() => setPage((p) => p + 1)}
                >
                  Next
                </button>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
