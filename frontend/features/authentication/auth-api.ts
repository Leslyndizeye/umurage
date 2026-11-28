import { apiRequest } from "@/lib/api";
import type { AuthUser, LoginValues } from "./types";

interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
}

export async function login(values: LoginValues): Promise<TokenResponse> {
  return apiRequest<TokenResponse>("/api/auth/login", {
    method: "POST",
    body: JSON.stringify(values),
  });
}

export async function getCurrentUser(): Promise<AuthUser> {
  return apiRequest<AuthUser>("/api/auth/me");
}

export async function logout(): Promise<void> {
  return apiRequest<void>("/api/auth/logout", { method: "POST" });
}
