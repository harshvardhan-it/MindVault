import { FormEvent, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { StatusBadge, TypeBadge } from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import { mindvaultApi } from "../services/mindvaultApi";
import type { KnowledgeItem, SearchResponse } from "../types/api";
import { extractErrorMessage, formatDate } from "../utils/format";

export function HomePage() {
  const { user } = useAuth();
  const [recentItems, setRecentItems] = useState<KnowledgeItem[]>([]);
  const [loadingRecent, setLoadingRecent] = useState(true);
  const [recentError, setRecentError] = useState<string | null>(null);

  const [query, setQuery] = useState("");
  const [searching, setSearching] = useState(false);
  const [searchResult, setSearchResult] = useState<SearchResponse | null>(null);
  const [searchError, setSearchError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    mindvaultApi
      .listKnowledge({ page: 1, page_size: 6, sort_by: "updated_at", sort_order: "desc" })
      .then((res) => {
        if (active) setRecentItems(res.items);
      })
      .catch((err) => {
        if (active) setRecentError(extractErrorMessage(err, "Could not load recent knowledge."));
      })
      .finally(() => {
        if (active) setLoadingRecent(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const handleSearch = async (e: FormEvent) => {
    e.preventDefault();
    const trimmed = query.trim();
    if (!trimmed) return;
    setSearching(true);
    setSearchError(null);
    try {
      const mode = user?.preferences?.default_search_mode || "hybrid";
      const res = await mindvaultApi.search(trimmed, mode);
      setSearchResult(res);
    } catch (err) {
      setSearchError(extractErrorMessage(err, "Search failed."));
    } finally {
      setSearching(false);
    }
  };

  const firstName = user?.name?.split(" ")[0] || "there";

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 24 }}>
      <div className="mv-page-header">
        <div>
          <h1>Welcome back, {firstName}</h1>
          <p className="mv-subtitle">
            Search your personal vault by meaning, review recent entries, or capture new material.
          </p>
        </div>
        <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
          <Link to="/add" className="mv-btn mv-btn-accent">
            + Add Knowledge
          </Link>
          <Link to="/assistant" className="mv-btn mv-btn-secondary">
            Ask AI Assistant
          </Link>
        </div>
      </div>

      {/* Natural Language Search */}
      <section className="mv-panel">
        <form onSubmit={(e) => void handleSearch(e)} style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
          <input
            className="mv-input"
            style={{ flex: "1 1 280px" }}
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search your knowledge in natural language (e.g., 'notes on vector embeddings')..."
            aria-label="Search knowledge"
          />
          <button type="submit" className="mv-btn mv-btn-primary" disabled={searching}>
            {searching ? "Searching..." : "Search Vault"}
          </button>
          {searchResult && (
            <button
              type="button"
              className="mv-btn mv-btn-secondary"
              onClick={() => {
                setSearchResult(null);
                setQuery("");
              }}
            >
              Clear
            </button>
          )}
        </form>

        {searchError && (
          <div className="mv-notice mv-notice-error" style={{ marginTop: 14 }}>
            {searchError}
          </div>
        )}

        {searchResult && (
          <div style={{ marginTop: 16, display: "flex", flexDirection: "column", gap: 12 }}>
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: 8 }}>
              <span style={{ fontSize: "0.85rem", color: "var(--text-secondary)" }}>
                {searchResult.results.length} matching {searchResult.results.length === 1 ? "item" : "items"}
              </span>
              <span className="mv-badge">Mode: {searchResult.search_mode.replace("_", " ")}</span>
            </div>

            {searchResult.notice && <div className="mv-notice mv-notice-warn">{searchResult.notice}</div>}

            {searchResult.results.length === 0 ? (
              <div className="mv-notice mv-notice-info">
                No saved knowledge matched "{searchResult.query}". Try broader terms or add new notes.
              </div>
            ) : (
              <div className="mv-list">
                {searchResult.results.map((hit) => (
                  <div key={hit.knowledge_item_id} className="mv-list-row">
                    <div style={{ minWidth: 0, flex: 1 }}>
                      <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                        <Link to={`/knowledge/${hit.knowledge_item_id}`} style={{ fontWeight: 600 }}>
                          {hit.title}
                        </Link>
                        <TypeBadge type={hit.type} />
                        <span className="mv-badge">{hit.matched_by}</span>
                      </div>
                      <p style={{ color: "var(--text-secondary)", fontSize: "0.88rem", marginTop: 6 }}>
                        {hit.excerpt}
                      </p>
                    </div>
                    <span style={{ fontSize: "0.8rem", color: "var(--text-secondary)", whiteSpace: "nowrap" }}>
                      Score {hit.score.toFixed(2)}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </section>

      {/* Recently Saved Knowledge */}
      <section>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
          <h2>Recently Updated Knowledge</h2>
          <Link to="/knowledge" style={{ fontSize: "0.88rem", fontWeight: 500 }}>
            View full library →
          </Link>
        </div>

        {loadingRecent ? (
          <div className="mv-panel" style={{ color: "var(--text-secondary)" }}>
            Loading your vault...
          </div>
        ) : recentError ? (
          <div className="mv-notice mv-notice-error">{recentError}</div>
        ) : recentItems.length === 0 ? (
          <div className="mv-panel-muted" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            <h3>Your MindVault is empty</h3>
            <p style={{ color: "var(--text-secondary)", maxWidth: "60ch" }}>
              Start by writing a note, uploading a PDF or Word document, or saving a web article. Every item you add is indexed for search, AI synthesis, and graph discovery.
            </p>
            <div style={{ display: "flex", gap: 10, marginTop: 4 }}>
              <Link to="/add" className="mv-btn mv-btn-primary">
                Add your first item
              </Link>
              <Link to="/integrations" className="mv-btn mv-btn-secondary">
                Connect external sources
              </Link>
            </div>
          </div>
        ) : (
          <div className="mv-list">
            {recentItems.map((item) => (
              <div key={item.id} className="mv-list-row">
                <div style={{ minWidth: 0, flex: 1 }}>
                  <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                    <Link to={`/knowledge/${item.id}`} style={{ fontWeight: 600 }}>
                      {item.title}
                    </Link>
                    <TypeBadge type={item.type} />
                    <StatusBadge status={item.processing_status} />
                  </div>
                  <p style={{ color: "var(--text-secondary)", fontSize: "0.88rem", marginTop: 5 }}>
                    {item.summary}
                  </p>
                </div>
                <span style={{ fontSize: "0.8rem", color: "var(--text-secondary)", whiteSpace: "nowrap" }}>
                  {formatDate(item.updated_at)}
                </span>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
