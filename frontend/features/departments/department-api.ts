import { apiRequest } from "@/lib/api";

export interface Department {
  id: string;
  name: string;
  code: string | null;
  is_active: boolean;
  is_sample: boolean;
  parent_id: string | null;
  unit_type: string;
  verification_status: string;
}

export async function listDepartments(): Promise<Department[]> {
  return apiRequest<Department[]>("/api/departments/");
}

export async function createDepartment(values: {
  name: string;
  code?: string;
  parent_id?: string | null;
  unit_type?: string;
}): Promise<Department> {
  return apiRequest<Department>("/api/departments/", {
    method: "POST",
    body: JSON.stringify({
      ...values,
      code: values.code || null,
      is_sample: false,
      parent_id: values.parent_id || null,
      unit_type: values.unit_type || "DEPARTMENT",
      verification_status: "AWAITING_CONFIRMATION",
    }),
  });
}

export async function updateDepartment(id: string, values: Partial<Pick<Department, "name" | "parent_id" | "unit_type" | "is_active" | "verification_status">>): Promise<Department> {
  return apiRequest<Department>(`/api/departments/${id}`, { method: "PATCH", body: JSON.stringify(values) });
}
