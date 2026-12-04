export interface DashboardOverview {
  role: string;
  as_of: string;
  metrics: {
    accessible_cases: number;
    registered_by_me: number;
    drafts_by_me: number;
    assigned_to_me: number;
    supervised_by_me: number;
    total_users?: number | null;
  };
  status_counts: Record<string, number>;
  workflow_counts: Record<string, number>;
  recent_cases: Array<{
    id: string;
    reference: string | null;
    title: string;
    request_type: string;
    status: string;
    updated_at: string;
    registrar_name?: string | null;
    registration_step?: number | null;
  }>;
}
