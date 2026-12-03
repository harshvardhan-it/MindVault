import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "../App";
import { AuthProvider } from "../context/AuthContext";

function renderApp(initialPath = "/") {
  return render(
    <MemoryRouter initialEntries={[initialPath]}>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </MemoryRouter>
  );
}

describe("MindVault Frontend Flows", () => {
  beforeEach(() => {
    localStorage.clear();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("redirects unauthenticated users to the Sign In / Create Account screen", async () => {
    renderApp("/");
    await waitFor(() => {
      expect(screen.getByRole("button", { name: /Sign in to MindVault/i })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /Create account/i }));
    expect(screen.getByLabelText(/Full name/i)).toBeInTheDocument();
  });

  it("loads Home, searches vault, and navigates to Assistant with grounded citations", async () => {
    localStorage.setItem("mindvault_access_token", "fake-jwt");

    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/api/auth/me")) {
        return new Response(
          JSON.stringify({
            id: "u1",
            name: "Ada Lovelace",
            email: "ada@example.com",
            preferences: { default_search_mode: "hybrid", compact_library: false },
            created_at: "2026-01-01T00:00:00Z",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }
      if (url.includes("/api/knowledge?")) {
        return new Response(
          JSON.stringify({
            items: [
              {
                id: "k1",
                title: "Vector Search Architecture",
                content: "MongoDB Atlas Vector Search uses cosine similarity.",
                summary: "MongoDB Atlas Vector Search uses cosine similarity.",
                type: "note",
                tags: ["mongodb"],
                source: {},
                processing_status: "indexed",
                chunk_count: 1,
                created_at: "2026-01-01T00:00:00Z",
                updated_at: "2026-01-01T00:00:00Z",
              },
            ],
            total: 1,
            page: 1,
            page_size: 6,
            available_tags: ["mongodb"],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }
      if (url.includes("/api/search?")) {
        return new Response(
          JSON.stringify({
            query: "vector search",
            search_mode: "hybrid_vector",
            vector_search_available: true,
            nvidia_embeddings_available: true,
            results: [
              {
                knowledge_item_id: "k1",
                title: "Vector Search Architecture",
                type: "note",
                tags: ["mongodb"],
                excerpt: "MongoDB Atlas Vector Search uses cosine similarity.",
                score: 0.91,
                matched_by: "hybrid",
                created_at: "2026-01-01T00:00:00Z",
              },
            ],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }
      if (url.endsWith("/api/assistant/conversations")) {
        return new Response(JSON.stringify([]), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      if (url.endsWith("/api/assistant/ask")) {
        return new Response(
          JSON.stringify({
            conversation_id: "c1",
            title: "How does vector search work?",
            answer: "Your note explains that Atlas Vector Search uses cosine similarity [Source 1].",
            sources: [
              {
                knowledge_item_id: "k1",
                title: "Vector Search Architecture",
                type: "note",
                excerpt: "MongoDB Atlas Vector Search uses cosine similarity.",
                score: 0.91,
              },
            ],
            grounded: true,
            search_mode: "hybrid_vector",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }
      return new Response(JSON.stringify({ detail: "Not found" }), { status: 404 });
    });

    vi.stubGlobal("fetch", fetchMock);

    renderApp("/");

    await waitFor(() => {
      expect(screen.getByText(/Welcome back, Ada/i)).toBeInTheDocument();
    });
    expect(await screen.findByText("Vector Search Architecture")).toBeInTheDocument();

    // Perform search on Home
    fireEvent.change(screen.getByLabelText("Search knowledge"), {
      target: { value: "vector search" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Search Vault/i }));

    await waitFor(() => {
      expect(screen.getByText(/1 matching item/i)).toBeInTheDocument();
    });

    // Navigate to AI Assistant
    fireEvent.click(screen.getByRole("link", { name: /^AI Assistant$/i }));
    await waitFor(() => {
      expect(screen.getByText(/Ask your knowledge base/i)).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText("Ask AI Assistant"), {
      target: { value: "How does vector search work?" },
    });
    fireEvent.click(screen.getByRole("button", { name: /^Ask$/i }));

    await waitFor(() => {
      expect(screen.getByText(/VERIFIED SOURCES \(1\)/i)).toBeInTheDocument();
      expect(screen.getByText(/\[Source 1\] Vector Search Architecture/i)).toBeInTheDocument();
    });
  });

  it("renders honest configuration_required state on Integrations page", async () => {
    localStorage.setItem("mindvault_access_token", "fake-jwt");
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/api/auth/me")) {
          return new Response(
            JSON.stringify({
              id: "u1",
              name: "Ada Lovelace",
              email: "ada@example.com",
              preferences: { default_search_mode: "hybrid", compact_library: false },
              created_at: "2026-01-01T00:00:00Z",
            }),
            { status: 200, headers: { "Content-Type": "application/json" } }
          );
        }
        if (url.endsWith("/api/integrations")) {
          return new Response(
            JSON.stringify([
              {
                provider: "github",
                display_name: "GitHub",
                description: "Import repos",
                configured: false,
                connection_status: "configuration_required",
                missing_env_vars: ["GITHUB_CLIENT_ID", "GITHUB_CLIENT_SECRET"],
                capabilities: ["Read-only access"],
              },
            ]),
            { status: 200, headers: { "Content-Type": "application/json" } }
          );
        }
        return new Response(JSON.stringify({ detail: "Not found" }), { status: 404 });
      })
    );

    renderApp("/integrations");
    await waitFor(() => {
      expect(screen.getByText("Configuration required")).toBeInTheDocument();
      expect(screen.getByText(/GITHUB_CLIENT_ID, GITHUB_CLIENT_SECRET/i)).toBeInTheDocument();
    });
    expect(screen.getByRole("button", { name: /Connect GitHub/i })).toBeDisabled();
  });
});
