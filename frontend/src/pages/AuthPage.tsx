import { FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { extractErrorMessage } from "../utils/format";

export function AuthPage() {
  const { login, register } = useAuth();
  const navigate = useNavigate();

  const [mode, setMode] = useState<"login" | "register">("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      if (mode === "login") {
        await login(email.trim(), password);
      } else {
        await register(name.trim(), email.trim(), password);
      }
      navigate("/", { replace: true });
    } catch (err) {
      setError(extractErrorMessage(err, "Authentication failed."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mv-auth-wrap">
      <div className="mv-auth-card">
        <div className="mv-brand" style={{ padding: "0 0 18px" }}>
          <img src="/assets/logo.png" alt="" className="mv-brand-logo" />
          <div>
            <div className="mv-brand-name">MindVault</div>
            <div style={{ fontSize: "0.8rem", color: "var(--text-secondary)" }}>
              Personal Knowledge Intelligence
            </div>
          </div>
        </div>

        <div className="mv-tabs" style={{ marginBottom: 20, width: "100%", display: "flex" }}>
          <button
            type="button"
            className={`mv-tab ${mode === "login" ? "active" : ""}`}
            style={{ flex: 1 }}
            onClick={() => {
              setMode("login");
              setError(null);
            }}
          >
            Sign in
          </button>
          <button
            type="button"
            className={`mv-tab ${mode === "register" ? "active" : ""}`}
            style={{ flex: 1 }}
            onClick={() => {
              setMode("register");
              setError(null);
            }}
          >
            Create account
          </button>
        </div>

        {error && (
          <div className="mv-notice mv-notice-error" style={{ marginBottom: 16 }} role="alert">
            {error}
          </div>
        )}

        <form onSubmit={(e) => void handleSubmit(e)} style={{ display: "flex", flexDirection: "column", gap: 14 }}>
          {mode === "register" && (
            <div className="mv-field">
              <label className="mv-label" htmlFor="auth-name">
                Full name
              </label>
              <input
                id="auth-name"
                className="mv-input"
                type="text"
                required
                minLength={2}
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Ada Lovelace"
              />
            </div>
          )}

          <div className="mv-field">
            <label className="mv-label" htmlFor="auth-email">
              Email address
            </label>
            <input
              id="auth-email"
              className="mv-input"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@domain.com"
            />
          </div>

          <div className="mv-field">
            <label className="mv-label" htmlFor="auth-password">
              Password
            </label>
            <input
              id="auth-password"
              className="mv-input"
              type="password"
              required
              minLength={mode === "register" ? 8 : 1}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder={mode === "register" ? "At least 8 characters" : "Enter your password"}
            />
          </div>

          <button type="submit" className="mv-btn mv-btn-primary" disabled={submitting} style={{ marginTop: 4 }}>
            {submitting ? "Please wait..." : mode === "login" ? "Sign in to MindVault" : "Create private vault"}
          </button>
        </form>
      </div>
    </div>
  );
}
