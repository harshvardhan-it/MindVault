import { apiRequest } from "./apiClient";
import type {
  AskResponse,
  ConversationDetail,
  ConversationSummary,
  GraphResponse,
  IntegrationStatus,
  KnowledgeItem,
  KnowledgeListResponse,
  KnowledgeType,
  ProviderName,
  RelationshipType,
  SearchResponse,
  SettingsOverview,
  TokenResponse,
  User,
  UserPreferences,
} from "../types/api";

export const mindvaultApi = {
  // Auth
  register: (body: { name: string; email: string; password: string }) =>
    apiRequest<TokenResponse>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  login: (body: { email: string; password: string }) =>
    apiRequest<TokenResponse>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  logout: () => apiRequest<{ message: string }>("/api/auth/logout", { method: "POST" }),

  me: () => apiRequest<User>("/api/auth/me"),

  // Knowledge
  listKnowledge: (params: {
    type?: KnowledgeType | "";
    tag?: string;
    q?: string;
    sort_by?: "created_at" | "updated_at";
    sort_order?: "asc" | "desc";
    page?: number;
    page_size?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params.type) qs.set("type", params.type);
    if (params.tag) qs.set("tag", params.tag);
    if (params.q) qs.set("q", params.q);
    if (params.sort_by) qs.set("sort_by", params.sort_by);
    if (params.sort_order) qs.set("sort_order", params.sort_order);
    if (params.page) qs.set("page", String(params.page));
    if (params.page_size) qs.set("page_size", String(params.page_size));
    const query = qs.toString();
    return apiRequest<KnowledgeListResponse>(`/api/knowledge${query ? `?${query}` : ""}`);
  },

  getKnowledgeItem: (id: string) => apiRequest<KnowledgeItem>(`/api/knowledge/${id}`),

  createNote: (body: { title: string; content: string; tags: string[] }) =>
    apiRequest<KnowledgeItem>("/api/knowledge/notes", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  createLink: (body: { url: string; title?: string; notes?: string; tags: string[] }) =>
    apiRequest<KnowledgeItem>("/api/knowledge/links", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  updateKnowledgeItem: (id: string, body: { title?: string; content?: string; tags?: string[] }) =>
    apiRequest<KnowledgeItem>(`/api/knowledge/${id}`, {
      method: "PUT",
      body: JSON.stringify(body),
    }),

  reindexKnowledgeItem: (id: string) =>
    apiRequest<KnowledgeItem>(`/api/knowledge/${id}/reindex`, { method: "POST" }),

  deleteKnowledgeItem: (id: string) =>
    apiRequest<{ message: string }>(`/api/knowledge/${id}`, { method: "DELETE" }),

  uploadDocument: (formData: FormData) =>
    apiRequest<{ item: KnowledgeItem; document_id: string; filename: string; file_size: number }>(
      "/api/documents/upload",
      { method: "POST", body: formData },
      true
    ),

  // Search
  search: (q: string, mode: "hybrid" | "vector" | "keyword" = "hybrid", type?: string) => {
    const qs = new URLSearchParams({ q, mode });
    if (type) qs.set("type", type);
    return apiRequest<SearchResponse>(`/api/search?${qs.toString()}`);
  },

  // Assistant
  askAssistant: (question: string, conversationId?: string | null) =>
    apiRequest<AskResponse>("/api/assistant/ask", {
      method: "POST",
      body: JSON.stringify({ question, conversation_id: conversationId || null }),
    }),

  listConversations: () => apiRequest<ConversationSummary[]>("/api/assistant/conversations"),

  getConversation: (id: string) => apiRequest<ConversationDetail>(`/api/assistant/conversations/${id}`),

  deleteConversation: (id: string) =>
    apiRequest<{ message: string }>(`/api/assistant/conversations/${id}`, { method: "DELETE" }),

  // Graph
  getGraph: (relationshipType?: RelationshipType | "") => {
    const qs = relationshipType ? `?relationship_type=${encodeURIComponent(relationshipType)}` : "";
    return apiRequest<GraphResponse>(`/api/graph${qs}`);
  },

  rebuildGraph: () => apiRequest<GraphResponse>("/api/graph/rebuild", { method: "POST" }),

  // Integrations
  listIntegrations: () => apiRequest<IntegrationStatus[]>("/api/integrations"),

  connectIntegration: (provider: ProviderName) =>
    apiRequest<{ provider: ProviderName; authorization_url: string }>(
      `/api/integrations/${provider}/connect`,
      { method: "POST" }
    ),

  syncIntegration: (provider: ProviderName) =>
    apiRequest<{ provider: ProviderName; imported_count: number; updated_count: number; skipped_count: number; message: string }>(
      `/api/integrations/${provider}/sync`,
      { method: "POST" }
    ),

  disconnectIntegration: (provider: ProviderName) =>
    apiRequest<{ message: string }>(`/api/integrations/${provider}`, { method: "DELETE" }),

  // Settings
  getSettings: () => apiRequest<SettingsOverview>("/api/settings"),

  updateProfile: (body: { name?: string; preferences?: UserPreferences }) =>
    apiRequest<User>("/api/settings/profile", {
      method: "PATCH",
      body: JSON.stringify(body),
    }),
};
