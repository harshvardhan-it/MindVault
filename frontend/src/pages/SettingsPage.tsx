import { FormEvent, useCallback, useEffect, useState } from "react";
import { useAuth } from "../context/AuthContext";
import { mindvaultApi } from "../services/mindvaultApi";
import type { SettingsOverview } from "../types/api";
import { extractErrorMessage } from "../utils/format";

export function SettingsPage() {
  const { logout, refreshUser } = useAuth();
  const [overview, setOverview] = useState<SettingsOverview | null>(null);
  const [name, setName] = useState("");
  const [defaultSearchMode, setDefaultSearchMode] = useState<"hybrid" | "keyword">("hybrid");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);

  const loadSettings = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await mindvaultApi.getSettings();
      setOverview(data);
      setName(data.user.name);
      setDefaultSearchMode(data.user.preferences.default_search_mode);
    } catch (err) {
      setError(extractErrorMessage(err, "Could not load settings."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadSettings();
  }, [loadSettings]);

  const handleSave = async (e: FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setSavedMsg(null);
    try {
      await mindvaultApi.updateProfile({
        name: name.trim(),
        preferences: {
          default_search_mode: defaultSearchMode,
          compact_library: false,
        },
      });
      await refreshUser();
      await loadSettings();
      setSavedMsg("Profile and preferences updated.");
    } catch (err) {
      setError(extractErrorMessage(err, "Failed to update settings."));
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return <div className="mv-panel">Loading settings...</div>;
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 20, maxWidth: 760 }}>
      <div className="mv-page-header">
        <div>
          <h1>Settings</h1>
          <p className="mv-subtitle">Manage your account profile, search preferences, and inspect backend AI/database capabilities.</p>
        </div>
        <button type="button" className="mv-btn mv-btn-secondary" onClick={() => void logout()}>
          Log out
        </button>
      </div>

      {error && <div className="mv-notice mv-notice-error">{error}</div>}
      {savedMsg && <div className="mv-notice mv-notice-info">{savedMsg}</div>}

      {overview && (
        <>
          <form className="mv-panel" onSubmit={(e) => void handleSave(e)} style={{ display: "flex", flexDirection: "column", gap: 16 }}>
            <h2>Profile & Preferences</h2>

            <div className="mv-field">
              <label className="mv-label" htmlFor="settings-name">
                Display name
              </label>
              <input
                id="settings-name"
                className="mv-input"
                required
                minLength={2}
                value={name}
                onChange={(e) => setName(e.target.value)}
              />
            </div>

            <div className="mv-field">
              <label className="mv-label" htmlFor="settings-email">
                Account email
              </label>
              <input
                id="settings-email"
                className="mv-input"
                value={overview.user.email}
                disabled
              />
            </div>

            <div className="mv-field">
              <label className="mv-label" htmlFor="settings-search-mode">
                Default search mode
              </label>
              <select
                id="settings-search-mode"
                className="mv-select"
                value={defaultSearchMode}
                onChange={(e) => setDefaultSearchMode(e.target.value as "hybrid" | "keyword")}
              >
                <option value="hybrid">Hybrid (Vector + Keyword when available)</option>
                <option value="keyword">Keyword only</option>
              </select>
            </div>

            <div>
              <button type="submit" className="mv-btn mv-btn-primary" disabled={saving}>
                {saving ? "Saving..." : "Save Settings"}
              </button>
            </div>
          </form>

          <section className="mv-panel" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
            <h2>AI & Database Capability Status</h2>
            <div style={{ display: "grid", gap: 8, fontSize: "0.9rem" }}>
              <div>
                <strong>MongoDB connection:</strong>{" "}
                <span className={`mv-badge ${overview.ai_status.database_connected ? "mv-badge-ok" : "mv-badge-error"}`}>
                  {overview.ai_status.database_connected ? "Connected" : "Disconnected"}
                </span>
              </div>
              <div>
                <strong>NVIDIA API key:</strong>{" "}
                <span className={`mv-badge ${overview.ai_status.nvidia_configured ? "mv-badge-ok" : "mv-badge-warn"}`}>
                  {overview.ai_status.nvidia_configured ? "Configured" : "Not configured"}
                </span>
              </div>
              <div>
                <strong>Atlas Vector Search:</strong>{" "}
                <span className={`mv-badge ${overview.ai_status.vector_search_available ? "mv-badge-ok" : "mv-badge-warn"}`}>
                  {overview.ai_status.vector_search_available ? "Ready" : "Unavailable"}
                </span>
                {overview.ai_status.vector_search_reason && (
                  <p style={{ fontSize: "0.82rem", color: "var(--text-secondary)", marginTop: 4 }}>
                    {overview.ai_status.vector_search_reason}
                  </p>
                )}
              </div>
              <div>
                <strong>Chat model:</strong> <code>{overview.ai_status.chat_model}</code>
              </div>
              <div>
                <strong>Embedding model:</strong> <code>{overview.ai_status.embedding_model}</code> (
                {overview.ai_status.embedding_dimensions}d)
              </div>
              <div>
                <strong>Connected integrations:</strong>{" "}
                {overview.connected_providers.length > 0
                  ? overview.connected_providers.join(", ")
                  : "None connected"}
              </div>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
