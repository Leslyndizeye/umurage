import { apiRequest } from "@/lib/api";

export interface Department {
  id: string;
  name: string;
  code: string | null;
  is_active: boolean;
  is_sample: boolean;
}

export async function listDepartments(): Promise<Department[]> {
  return apiRequest<Department[]>("/api/departments/");
}

export async function createDepartment(values: {
  name: string;
  code?: string;
}): Promise<Department> {
  return apiRequest<Department>("/api/departments/", {
    method: "POST",
    body: JSON.stringify({
      ...values,
      code: values.code || null,
      is_sample: true,
    }),
  });
}
