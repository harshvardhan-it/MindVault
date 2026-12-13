import cytoscape, { Core } from "cytoscape";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { TypeBadge } from "../components/StatusBadge";
import { mindvaultApi } from "../services/mindvaultApi";
import type { GraphEdge, GraphNode, GraphResponse, RelationshipType } from "../types/api";
import { extractErrorMessage } from "../utils/format";

const REL_LABELS: Record<RelationshipType, string> = {
  shared_tag: "Shared tag",
  explicit_reference: "Explicit reference",
  shared_source: "Shared source",
  semantic_similarity: "Semantic similarity",
};

export function GraphPage() {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const cyRef = useRef<Core | null>(null);

  const [graph, setGraph] = useState<GraphResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [rebuilding, setRebuilding] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [relFilter, setRelFilter] = useState<RelationshipType | "">("");
  const [searchTerm, setSearchTerm] = useState("");
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);

  const loadGraph = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await mindvaultApi.getGraph();
      setGraph(data);
    } catch (err) {
      setError(extractErrorMessage(err, "Could not load knowledge graph."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadGraph();
  }, [loadGraph]);

  const handleRebuild = async () => {
    setRebuilding(true);
    setError(null);
    try {
      const data = await mindvaultApi.rebuildGraph();
      setGraph(data);
      setSelectedNode(null);
    } catch (err) {
      setError(extractErrorMessage(err, "Failed to rebuild graph."));
    } finally {
      setRebuilding(false);
    }
  };

  const visibleNodes = useMemo(() => {
    if (!graph) return [] as GraphNode[];
    const q = searchTerm.trim().toLowerCase();
    return q
      ? graph.nodes.filter(
          (n) =>
            n.label.toLowerCase().includes(q) ||
            n.tags.some((t) => t.toLowerCase().includes(q))
        )
      : graph.nodes;
  }, [graph, searchTerm]);

  const visibleEdges = useMemo(() => {
    if (!graph) return [] as GraphEdge[];
    const nodeIdSet = new Set(visibleNodes.map((n) => n.id));
    return graph.edges.filter(
      (e) => nodeIdSet.has(e.source) && nodeIdSet.has(e.target)
    );
  }, [graph, visibleNodes]);

  useEffect(() => {
    if (!containerRef.current || visibleNodes.length === 0) {
      if (cyRef.current) {
        cyRef.current.destroy();
        cyRef.current = null;
      }
      return;
    }

    const elements = [
      ...visibleNodes.map((n) => ({
        data: {
          id: n.id,
          label: n.label,
          node_type: n.node_type,
        },
      })),
      ...visibleEdges.map((e) => ({
        data: {
          id: e.id,
          source: e.source,
          target: e.target,
          relationship_type: e.relationship_type,
          confidence: e.confidence,
        },
      })),
    ];

    const cy = cytoscape({
      container: containerRef.current,
      elements,
      style: [
        {
          selector: "node",
          style: {
            "background-color": "#173D32",
            label: "data(label)",
            color: "#202722",
            "font-family": "Inter, sans-serif",
            "font-size": "11px",
            "text-wrap": "wrap",
            "text-max-width": "120px",
            "text-valign": "bottom",
            "text-margin-y": 8,
            width: 26,
            height: 26,
            "border-width": 2,
            "border-color": "#E8EEE6",
          },
        },
        {
          selector: "node:selected",
          style: {
            "background-color": "#D7F36B",
            "border-color": "#173D32",
            "border-width": 3,
          },
        },
        {
          selector: "edge",
          style: {
            width: 1.6,
            "line-color": "#CFD4C8",
            "curve-style": "bezier",
          },
        },
        {
          selector: 'edge[relationship_type = "explicit_reference"]',
          style: {
            "line-color": "#173D32",
            width: 2.2,
          },
        },
        {
          selector: 'edge[relationship_type = "semantic_similarity"]',
          style: {
            "line-style": "dashed",
            "line-color": "#6E8B74",
          },
        },
      ],
      layout: {
        name: "cose",
        padding: 60,
        spacingFactor: 1.6,
        nodeDimensionsIncludeLabels: true,
        avoidOverlap: true,
        idealEdgeLength: 110,
        nodeRepulsion: () => 12000,
        randomize: false,
        animate: false,
        fit: true,
      },
    });

    cy.on("tap", "node", (evt) => {
      const nodeId = evt.target.id();
      const found = visibleNodes.find((n) => n.id === nodeId) || null;
      setSelectedNode(found);
    });

    cyRef.current = cy;
    return () => {
      cy.destroy();
      cyRef.current = null;
    };
  }, [visibleNodes, visibleEdges]);

  // Highlight the selected relationship type in place — never re-layout,
  // so every relationship view shows the same graph in the same positions.
  useEffect(() => {
    const cy = cyRef.current;
    if (!cy) return;
    cy.edges().forEach((edge) => {
      const match =
        relFilter === "" || edge.data("relationship_type") === relFilter;
      edge.style({ opacity: match ? 1 : 0.12 });
    });
  }, [relFilter, graph]);

  const connectedEdges = useMemo(() => {
    if (!selectedNode || !graph) return [];
    return graph.edges.filter(
      (e) => e.source === selectedNode.id || e.target === selectedNode.id
    );
  }, [selectedNode, graph]);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>
      <div className="mv-page-header">
        <div>
          <h1>Knowledge Graph</h1>
          <p className="mv-subtitle">
            Explore verified connections across your saved items via shared tags, explicit references, shared sources, and embedding similarity.
          </p>
        </div>
        <button
          type="button"
          className="mv-btn mv-btn-secondary"
          onClick={() => void handleRebuild()}
          disabled={rebuilding}
        >
          {rebuilding ? "Rebuilding..." : "Rebuild Graph"}
        </button>
      </div>

      {/* Controls */}
      <div className="mv-panel" style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center" }}>
        <input
          className="mv-input"
          style={{ flex: "1 1 220px" }}
          type="search"
          value={searchTerm}
          onChange={(e) => setSearchTerm(e.target.value)}
          placeholder="Search nodes by title or tag..."
          aria-label="Search graph nodes"
        />
        <select
          className="mv-select"
          style={{ width: 210 }}
          value={relFilter}
          onChange={(e) => setRelFilter(e.target.value as RelationshipType | "")}
          aria-label="Filter relationship type"
        >
          <option value="">All relationship types</option>
          <option value="shared_tag">Shared tags</option>
          <option value="explicit_reference">Explicit references</option>
          <option value="shared_source">Shared sources</option>
          <option value="semantic_similarity">Semantic similarity</option>
        </select>
        {graph && (
          <span style={{ fontSize: "0.84rem", color: "var(--text-secondary)" }}>
            {visibleNodes.length} nodes · {visibleEdges.length} edges
            {relFilter ? ` · ${REL_LABELS[relFilter]}` : ""}
          </span>
        )}
      </div>

      {error && <div className="mv-notice mv-notice-error">{error}</div>}

      {loading ? (
        <div className="mv-panel">Loading knowledge graph...</div>
      ) : !graph || graph.nodes.length === 0 ? (
        <div className="mv-panel-muted" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          <h3>No graph data yet</h3>
          <p style={{ color: "var(--text-secondary)" }}>
            Add notes, documents, or links first. MindVault builds nodes and edges strictly from your real saved items—never synthetic sample data.
          </p>
          <div>
            <Link to="/add" className="mv-btn mv-btn-primary">
              Add Knowledge
            </Link>
          </div>
        </div>
      ) : (
        <div className="mv-graph-layout">
          <div ref={containerRef} className="mv-graph-canvas" aria-label="Interactive knowledge graph" />

          <aside className="mv-panel" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
            <h3>Node Inspector</h3>
            {!selectedNode ? (
              <p style={{ fontSize: "0.88rem", color: "var(--text-secondary)" }}>
                Click any node in the graph to inspect its tags, relationships, and open the full knowledge item.
              </p>
            ) : (
              <>
                <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                  <div style={{ fontWeight: 600 }}>{selectedNode.label}</div>
                  <div>
                    <TypeBadge type={selectedNode.node_type} />
                  </div>
                  {selectedNode.tags.length > 0 && (
                    <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                      {selectedNode.tags.map((t) => (
                        <span key={t} className="mv-tag">
                          #{t}
                        </span>
                      ))}
                    </div>
                  )}
                  <Link
                    to={`/knowledge/${selectedNode.knowledge_item_id}`}
                    className="mv-btn mv-btn-primary mv-btn-sm"
                    style={{ marginTop: 4 }}
                  >
                    Open item →
                  </Link>
                </div>

                <div style={{ borderTop: "1px solid var(--border-subtle)", paddingTop: 12 }}>
                  <div style={{ fontSize: "0.82rem", fontWeight: 600, marginBottom: 8 }}>
                    Relationships ({connectedEdges.length})
                  </div>
                  {connectedEdges.length === 0 ? (
                    <p style={{ fontSize: "0.83rem", color: "var(--text-secondary)" }}>
                      No edges match the current filter.
                    </p>
                  ) : (
                    <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                      {connectedEdges.map((edge) => {
                        const peerId = edge.source === selectedNode.id ? edge.target : edge.source;
                        const peer = graph.nodes.find((n) => n.id === peerId);
                        return (
                          <div
                            key={edge.id}
                            style={{
                              padding: "8px 10px",
                              border: "1px solid var(--border-subtle)",
                              borderRadius: 6,
                              fontSize: "0.82rem",
                            }}
                          >
                            <div style={{ fontWeight: 600 }}>{peer?.label || "Connected item"}</div>
                            <div style={{ color: "var(--text-secondary)" }}>
                              {REL_LABELS[edge.relationship_type]} ({Math.round(edge.confidence * 100)}%)
                            </div>
                            {edge.evidence && (
                              <div style={{ color: "var(--text-secondary)", fontSize: "0.78rem", marginTop: 2 }}>
                                {edge.evidence}
                              </div>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>
              </>
            )}
          </aside>
        </div>
      )}
    </div>
  );
}
