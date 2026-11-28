export interface AuthUser {
  id: string;
  email: string;
  full_name: string;
  role: string;
  department_id: string | null;
  is_active: boolean;
  is_sample: boolean;
}

export function saveAccessToken(token: string): void {
  window.sessionStorage.setItem("umurage_access_token", token);
}

export function clearAccessToken(): void {
  window.sessionStorage.removeItem("umurage_access_token");
}

export function getAccessToken(): string | null {
  return window.sessionStorage.getItem("umurage_access_token");
}
