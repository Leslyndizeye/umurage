import { apiRequest } from "@/lib/api";

export interface AuditEntry {
  id: string;
  timestamp: string;
  actor_name: string;
  action_type: string;
  entity_type: string;
  entity_reference: string | null;
  details: Record<string, unknown>;
}
export interface AuditPage {
  items: AuditEntry[];
  page: number;
  page_size: number;
  total: number;
  pages: number;
  action_types: string[];
}

export function getAuditPage(values: { q: string; action: string; page: number }) {
  const params = new URLSearchParams({ page: String(values.page), page_size: "25" });
  if (values.q.trim()) params.set("q", values.q.trim());
  if (values.action) params.set("action_type", values.action);
  return apiRequest<AuditPage>(`/api/admin/audit-logs?${params.toString()}`);
}
