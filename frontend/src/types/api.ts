export type KnowledgeType = "note" | "document" | "link" | "github" | "google_drive" | "linkedin";
export type ProcessingStatus = "pending" | "processing" | "indexed" | "indexed_no_vector" | "failed";

export interface UserPreferences {
  default_search_mode: "hybrid" | "keyword";
  compact_library: boolean;
}

export interface User {
  id: string;
  name: string;
  email: string;
  preferences: UserPreferences;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface KnowledgeSource {
  url?: string | null;
  provider?: string | null;
  external_id?: string | null;
  collection_key?: string | null;
  document_id?: string | null;
  filename?: string | null;
}

export interface KnowledgeItem {
  id: string;
  title: string;
  content: string;
  summary: string;
  type: KnowledgeType;
  tags: string[];
  source: KnowledgeSource;
  processing_status: ProcessingStatus;
  processing_error?: string | null;
  chunk_count: number;
  created_at: string;
  updated_at: string;
}

export interface KnowledgeListResponse {
  items: KnowledgeItem[];
  total: number;
  page: number;
  page_size: number;
  available_tags: string[];
}

export interface SearchHit {
  knowledge_item_id: string;
  title: string;
  type: KnowledgeType;
  tags: string[];
  excerpt: string;
  score: number;
  matched_by: "hybrid" | "vector" | "keyword";
  created_at: string;
}

export interface SearchResponse {
  query: string;
  search_mode: "hybrid_vector" | "vector_only" | "keyword_fallback" | "unavailable";
  vector_search_available: boolean;
  nvidia_embeddings_available: boolean;
  notice?: string | null;
  results: SearchHit[];
}

export interface SourceReference {
  knowledge_item_id: string;
  title: string;
  type: string;
  excerpt: string;
  score: number;
}

export interface AssistantMessage {
  role: "user" | "assistant";
  content: string;
  sources: SourceReference[];
  created_at: string;
}

export interface AskResponse {
  conversation_id: string;
  title: string;
  answer: string;
  sources: SourceReference[];
  grounded: boolean;
  search_mode: string;
  notice?: string | null;
}

export interface ConversationSummary {
  id: string;
  title: string;
  message_count: number;
  created_at: string;
  updated_at: string;
}

export interface ConversationDetail {
  id: string;
  title: string;
  messages: AssistantMessage[];
  created_at: string;
  updated_at: string;
}

export type RelationshipType =
  | "shared_tag"
  | "explicit_reference"
  | "shared_source"
  | "semantic_similarity";

export interface GraphNode {
  id: string;
  knowledge_item_id: string;
  label: string;
  node_type: string;
  tags: string[];
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  relationship_type: RelationshipType;
  confidence: number;
  evidence?: string | null;
}

export interface GraphResponse {
  nodes: GraphNode[];
  edges: GraphEdge[];
  relationship_counts: Record<string, number>;
}

export type ProviderName = "github" | "google_drive" | "linkedin";
export type ConnectionStatus =
  | "not_connected"
  | "connected"
  | "expired"
  | "error"
  | "configuration_required";

export interface IntegrationStatus {
  provider: ProviderName;
  display_name: string;
  description: string;
  configured: boolean;
  connection_status: ConnectionStatus;
  account_label?: string | null;
  last_sync_at?: string | null;
  last_error?: string | null;
  missing_env_vars: string[];
  capabilities: string[];
  limitations?: string | null;
}

export interface SettingsOverview {
  user: User;
  ai_status: {
    nvidia_configured: boolean;
    chat_model: string;
    embedding_model: string;
    embedding_dimensions: number;
    vector_search_available: boolean;
    vector_search_reason?: string | null;
    database_connected: boolean;
  };
  connected_providers: string[];
}
