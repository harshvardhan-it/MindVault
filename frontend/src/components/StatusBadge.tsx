import type { ProcessingStatus } from "../types/api";

const STATUS_META: Record<ProcessingStatus, { label: string; cls: string }> = {
  indexed: { label: "Vector indexed", cls: "mv-badge-ok" },
  indexed_no_vector: { label: "Text indexed (no vector)", cls: "mv-badge-warn" },
  processing: { label: "Processing", cls: "mv-badge" },
  pending: { label: "Pending", cls: "mv-badge" },
  failed: { label: "Failed", cls: "mv-badge-error" },
};

export function StatusBadge({ status }: { status: ProcessingStatus }) {
  const meta = STATUS_META[status] || { label: status, cls: "mv-badge" };
  return <span className={`mv-badge ${meta.cls}`}>{meta.label}</span>;
}

export function TypeBadge({ type }: { type: string }) {
  const labels: Record<string, string> = {
    note: "Note",
    document: "Document",
    link: "Web Link",
    github: "GitHub",
    google_drive: "Google Drive",
    linkedin: "LinkedIn",
  };
  return <span className="mv-badge">{labels[type] || type}</span>;
}
