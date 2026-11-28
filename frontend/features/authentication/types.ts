import type { LoginValues } from "@/lib/schemas";

export type { LoginValues };

export interface AuthUser {
  id: string;
  email: string;
  full_name: string;
  role: string;
  department_id: string | null;
  is_active: boolean;
  is_sample: boolean;
}
