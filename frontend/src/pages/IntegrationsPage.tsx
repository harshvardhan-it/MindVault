import { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { mindvaultApi } from "../services/mindvaultApi";
import type { ConnectionStatus, IntegrationStatus, ProviderName } from "../types/api";
import { extractErrorMessage, formatDateTime } from "../utils/format";

const STATUS_BADGE: Record<ConnectionStatus, { label: string; cls: string }> = {
  connected: { label: "Connected", cls: "mv-badge-ok" },
  not_connected: { label: "Not connected", cls: "mv-badge" },
  expired: { label: "Token expired", cls: "mv-badge-warn" },
  error: { label: "Error", cls: "mv-badge-error" },
  configuration_required: { label: "Configuration required", cls: "mv-badge-warn" },
};

export function IntegrationsPage() {
  const [searchParams] = useSearchParams();
  const [items, setItems] = useState<IntegrationStatus[]>([]);
  const [loading, setLoading] = useState(true);
  const [busyProvider, setBusyProvider] = useState<ProviderName | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  const loadStatuses = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await mindvaultApi.listIntegrations();
      setItems(list);
    } catch (err) {
      setError(extractErrorMessage(err, "Could not load integrations."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const cbStatus = searchParams.get("status");
    const cbProvider = searchParams.get("provider");
    const cbDetail = searchParams.get("detail");
    if (cbStatus === "connected" && cbProvider) {
      setFeedback(`Connected ${cbProvider} successfully. You can now sync authorized items.`);
    } else if (cbStatus === "error") {
      setError(cbDetail || "OAuth authorization could not be completed.");
    }
    void loadStatuses();
  }, [loadStatuses, searchParams]);

  const handleConnect = async (provider: ProviderName) => {
    setBusyProvider(provider);
    setError(null);
    setFeedback(null);
    try {
      const res = await mindvaultApi.connectIntegration(provider);
      window.location.assign(res.authorization_url);
    } catch (err) {
      setError(extractErrorMessage(err, `Could not start ${provider} authorization.`));
      setBusyProvider(null);
    }
  };

  const handleSync = async (provider: ProviderName) => {
    setBusyProvider(provider);
    setError(null);
    setFeedback(null);
    try {
      const res = await mindvaultApi.syncIntegration(provider);
      setFeedback(res.message);
      await loadStatuses();
    } catch (err) {
      setError(extractErrorMessage(err, `Sync failed for ${provider}.`));
    } finally {
      setBusyProvider(null);
    }
  };

  const handleDisconnect = async (provider: ProviderName) => {
    setBusyProvider(provider);
    setError(null);
    setFeedback(null);
    try {
      await mindvaultApi.disconnectIntegration(provider);
      setFeedback(`Disconnected ${provider} and removed stored credentials.`);
      await loadStatuses();
    } catch (err) {
      setError(extractErrorMessage(err, `Could not disconnect ${provider}.`));
    } finally {
      setBusyProvider(null);
    }
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>
      <div className="mv-page-header">
        <div>
          <h1>Integrations</h1>
          <p className="mv-subtitle">
            Connect external accounts via official OAuth 2.0 flows. Credentials are encrypted on the backend and never exposed to the browser.
          </p>
        </div>
      </div>

      {feedback && <div className="mv-notice mv-notice-info">{feedback}</div>}
      {error && <div className="mv-notice mv-notice-error">{error}</div>}

      {loading ? (
        <div className="mv-panel">Loading integration statuses...</div>
      ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
          {items.map((item) => {
            const badge = STATUS_BADGE[item.connection_status];
            const isBusy = busyProvider === item.provider;

            return (
              <section key={item.provider} className="mv-panel" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 12, flexWrap: "wrap" }}>
                  <div>
                    <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                      <h2>{item.display_name}</h2>
                      <span className={`mv-badge ${badge.cls}`}>{badge.label}</span>
                    </div>
                    <p style={{ color: "var(--text-secondary)", fontSize: "0.9rem", marginTop: 4 }}>
                      {item.description}
                    </p>
                  </div>

                  <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                    {item.connection_status === "connected" ? (
                      <>
                        <button
                          type="button"
                          className="mv-btn mv-btn-primary mv-btn-sm"
                          disabled={isBusy}
                          onClick={() => void handleSync(item.provider)}
                        >
                          {isBusy ? "Syncing..." : "Sync now"}
                        </button>
                        <button
                          type="button"
                          className="mv-btn mv-btn-danger mv-btn-sm"
                          disabled={isBusy}
                          onClick={() => void handleDisconnect(item.provider)}
                        >
                          Disconnect
                        </button>
                      </>
                    ) : (
                      <button
                        type="button"
                        className="mv-btn mv-btn-primary mv-btn-sm"
                        disabled={!item.configured || isBusy}
                        onClick={() => void handleConnect(item.provider)}
                      >
                        {isBusy ? "Connecting..." : `Connect ${item.display_name}`}
                      </button>
                    )}
                  </div>
                </div>

                {item.account_label && (
                  <div style={{ fontSize: "0.86rem" }}>
                    <strong>Connected account:</strong> {item.account_label}
                    {item.last_sync_at && (
                      <span style={{ color: "var(--text-secondary)", marginLeft: 12 }}>
                        Last synced {formatDateTime(item.last_sync_at)}
                      </span>
                    )}
                  </div>
                )}

                {item.last_error && (
                  <div className="mv-notice mv-notice-error">{item.last_error}</div>
                )}

                {!item.configured && (
                  <div className="mv-notice mv-notice-warn">
                    <strong>Server configuration required:</strong> Set{" "}
                    <code>{item.missing_env_vars.join(", ")}</code> in the backend environment to enable {item.display_name} OAuth.
                  </div>
                )}

                {item.limitations && (
                  <p style={{ fontSize: "0.82rem", color: "var(--text-secondary)" }}>
                    <strong>API scope note:</strong> {item.limitations}
                  </p>
                )}
              </section>
            );
          })}
        </div>
      )}
    </div>
  );
}
