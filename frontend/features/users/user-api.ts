import { apiRequest } from "@/lib/api";

export const USER_DEPARTMENT_CODE = "LEGAL";

export interface AdminUser {
  id: string;
  email: string;
  full_name: string;
  role: string;
  department_id: string | null;
  is_active: boolean;
  is_sample: boolean;
  invitation_pending: boolean;
}

export interface SetupLink extends AdminUser {
  invitation_url: string;
  email_delivery: string;
}

export interface AdminAudit {
  id: string;
  actor_id: string;
  target_user_id: string | null;
  event_type: string;
  details: Record<string, unknown>;
  reason: string | null;
  created_at: string;
}

export const listUsers = () => apiRequest<AdminUser[]>("/api/users/");
export const listAdminAudit = () => apiRequest<AdminAudit[]>("/api/users/audit");
export const inviteUser = (values: { email: string; full_name: string; role: string; department_id: string | null }) =>
  apiRequest<SetupLink>("/api/users/", { method: "POST", body: JSON.stringify(values) });
export const updateUser = (id: string, values: Partial<Pick<AdminUser, "role" | "department_id" | "is_active">> & { reason?: string }) =>
  apiRequest<AdminUser>(`/api/users/${id}`, { method: "PATCH", body: JSON.stringify(values) });
export const resendInvitation = (id: string) => apiRequest<SetupLink>(`/api/users/${id}/resend-invitation`, { method: "POST" });
export const resetUserPassword = (id: string) => apiRequest<SetupLink>(`/api/users/${id}/reset-password`, { method: "POST" });
export const acceptAccountSetup = (token: string, password: string) =>
  apiRequest("/api/users/accept-invitation", { method: "POST", body: JSON.stringify({ token, password }) });
