import { FormEvent, useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { mindvaultApi } from "../services/mindvaultApi";
import type { AssistantMessage, ConversationSummary } from "../types/api";
import { extractErrorMessage, formatDateTime } from "../utils/format";

const EXAMPLE_PROMPTS = [
  "Summarize my saved notes and documents on AI or search.",
  "What key concepts appear across my recent uploads?",
  "Find connections between my engineering notes and saved links.",
];

export function AssistantPage() {
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<AssistantMessage[]>([]);
  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  const [loadingList, setLoadingList] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadConversations = useCallback(async () => {
    setLoadingList(true);
    try {
      const list = await mindvaultApi.listConversations();
      setConversations(list);
    } catch (err) {
      setError(extractErrorMessage(err, "Could not load conversation history."));
    } finally {
      setLoadingList(false);
    }
  }, []);

  useEffect(() => {
    void loadConversations();
  }, [loadConversations]);

  const openConversation = async (id: string) => {
    setError(null);
    setNotice(null);
    try {
      const detail = await mindvaultApi.getConversation(id);
      setActiveConvId(detail.id);
      setMessages(detail.messages);
    } catch (err) {
      setError(extractErrorMessage(err, "Could not open conversation."));
    }
  };

  const handleDeleteConversation = async (id: string) => {
    try {
      await mindvaultApi.deleteConversation(id);
      if (activeConvId === id) {
        setActiveConvId(null);
        setMessages([]);
      }
      await loadConversations();
    } catch (err) {
      setError(extractErrorMessage(err, "Could not delete conversation."));
    }
  };

  const submitQuestion = async (textToAsk: string) => {
    const clean = textToAsk.trim();
    if (!clean || asking) return;
    setError(null);
    setNotice(null);
    setAsking(true);

    const optimisticUser: AssistantMessage = {
      role: "user",
      content: clean,
      sources: [],
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, optimisticUser]);
    setQuestion("");

    try {
      const res = await mindvaultApi.askAssistant(clean, activeConvId);
      setActiveConvId(res.conversation_id);
      if (res.notice) setNotice(res.notice);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: res.answer,
          sources: res.sources,
          created_at: new Date().toISOString(),
        },
      ]);
      await loadConversations();
    } catch (err) {
      setError(extractErrorMessage(err, "AI Assistant could not complete the request."));
      setMessages((prev) => prev.slice(0, -1));
      setQuestion(clean);
    } finally {
      setAsking(false);
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    void submitQuestion(question);
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>
      <div className="mv-page-header">
        <div>
          <h1>AI Research Assistant</h1>
          <p className="mv-subtitle">
            Ask questions answered exclusively from your saved MindVault knowledge with verifiable source references.
          </p>
        </div>
        <button
          type="button"
          className="mv-btn mv-btn-secondary"
          onClick={() => {
            setActiveConvId(null);
            setMessages([]);
            setError(null);
            setNotice(null);
          }}
        >
          + New Conversation
        </button>
      </div>

      <div className="mv-assistant-layout">
        {/* Conversation History */}
        <aside className="mv-panel" style={{ padding: 14, display: "flex", flexDirection: "column", gap: 10 }}>
          <h3 style={{ fontSize: "0.9rem" }}>Conversations</h3>
          {loadingList ? (
            <span style={{ fontSize: "0.85rem", color: "var(--text-secondary)" }}>Loading...</span>
          ) : conversations.length === 0 ? (
            <span style={{ fontSize: "0.84rem", color: "var(--text-secondary)" }}>
              No saved conversations yet.
            </span>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
              {conversations.map((conv) => (
                <div
                  key={conv.id}
                  style={{
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    gap: 6,
                    padding: "7px 9px",
                    borderRadius: 6,
                    background: conv.id === activeConvId ? "var(--bg-muted)" : "transparent",
                  }}
                >
                  <button
                    type="button"
                    onClick={() => void openConversation(conv.id)}
                    style={{
                      background: "none",
                      border: "none",
                      padding: 0,
                      textAlign: "left",
                      cursor: "pointer",
                      color: "var(--text-primary)",
                      fontSize: "0.84rem",
                      fontWeight: conv.id === activeConvId ? 600 : 400,
                      overflow: "hidden",
                      textOverflow: "ellipsis",
                      whiteSpace: "nowrap",
                      flex: 1,
                    }}
                    title={conv.title}
                  >
                    {conv.title}
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleDeleteConversation(conv.id)}
                    aria-label={`Delete conversation ${conv.title}`}
                    style={{
                      background: "none",
                      border: "none",
                      color: "var(--text-secondary)",
                      cursor: "pointer",
                      fontSize: "0.85rem",
                    }}
                  >
                    ×
                  </button>
                </div>
              ))}
            </div>
          )}
        </aside>

        {/* Main Chat Workspace */}
        <section className="mv-panel" style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          {error && (
            <div className="mv-notice mv-notice-error" role="alert">
              {error}
            </div>
          )}
          {notice && <div className="mv-notice mv-notice-warn">{notice}</div>}

          {messages.length === 0 ? (
            <div style={{ padding: "16px 4px", display: "flex", flexDirection: "column", gap: 14 }}>
              <div>
                <h2>Ask your knowledge base</h2>
                <p style={{ color: "var(--text-secondary)", fontSize: "0.9rem", marginTop: 4 }}>
                  Answers are synthesized from your stored notes, PDFs, links, and synced repos. When your vault lacks information, the assistant tells you directly.
                </p>
              </div>
              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                <span style={{ fontSize: "0.78rem", color: "var(--text-secondary)", fontWeight: 600 }}>
                  EXAMPLE PROMPTS (GUIDANCE ONLY)
                </span>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
                  {EXAMPLE_PROMPTS.map((prompt) => (
                    <button
                      key={prompt}
                      type="button"
                      className="mv-btn mv-btn-secondary mv-btn-sm"
                      onClick={() => setQuestion(prompt)}
                    >
                      {prompt}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          ) : (
            <div className="mv-chat-thread">
              {messages.map((msg, index) => (
                <div key={index} className={msg.role === "user" ? "mv-msg-user" : "mv-msg-assistant"}>
                  <div style={{ whiteSpace: "pre-wrap", lineHeight: 1.6 }}>{msg.content}</div>
                  {msg.role === "assistant" && msg.sources.length > 0 && (
                    <div className="mv-sources-grid">
                      <span style={{ fontSize: "0.76rem", fontWeight: 600, color: "var(--text-secondary)" }}>
                        VERIFIED SOURCES ({msg.sources.length})
                      </span>
                      {msg.sources.map((src, sIdx) => (
                        <Link
                          key={`${src.knowledge_item_id}-${sIdx}`}
                          to={`/knowledge/${src.knowledge_item_id}`}
                          className="mv-source-item"
                        >
                          <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                            <strong style={{ fontSize: "0.86rem" }}>
                              [Source {sIdx + 1}] {src.title}
                            </strong>
                            <span className="mv-badge">{src.type}</span>
                          </div>
                          <p style={{ fontSize: "0.8rem", color: "var(--text-secondary)", marginTop: 4 }}>
                            {src.excerpt}
                          </p>
                        </Link>
                      ))}
                    </div>
                  )}
                  <div
                    style={{
                      fontSize: "0.72rem",
                      marginTop: 6,
                      opacity: 0.75,
                    }}
                  >
                    {formatDateTime(msg.created_at)}
                  </div>
                </div>
              ))}
              {asking && (
                <div className="mv-msg-assistant" style={{ color: "var(--text-secondary)" }}>
                  Retrieving relevant passages and generating grounded answer...
                </div>
              )}
            </div>
          )}

          <form onSubmit={handleSubmit} style={{ display: "flex", gap: 10 }}>
            <input
              className="mv-input"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ask a question grounded in your MindVault..."
              aria-label="Ask AI Assistant"
              disabled={asking}
            />
            <button type="submit" className="mv-btn mv-btn-primary" disabled={asking || !question.trim()}>
              {asking ? "Thinking..." : "Ask"}
            </button>
          </form>
        </section>
      </div>
    </div>
  );
}
