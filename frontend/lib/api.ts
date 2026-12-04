import { clearAccessToken, getAccessToken, saveAccessToken } from "@/features/authentication/auth-store";


// Keep the browser and API on the same site in local development. The refresh
// cookie is SameSite=Strict, so localhost -> 127.0.0.1 would omit it.
function getApiUrl(): string {
  const configured = process.env.NEXT_PUBLIC_API_URL;
  if (!configured) {
    return typeof window === "undefined" ? "http://localhost:8000" : window.location.origin;
  }
  const url = new URL(configured);
  if (typeof window !== "undefined" && ["localhost", "127.0.0.1"].includes(url.hostname)
    && ["localhost", "127.0.0.1"].includes(window.location.hostname)) {
    url.hostname = window.location.hostname;
  }
  return url.origin;
}

let redirectingToLogin = false;
type RefreshResult = { kind: "refreshed"; token: string } | { kind: "expired" } | { kind: "unavailable" };
let refreshInFlight: Promise<RefreshResult> | null = null;

export class SessionExpiredError extends Error {
  constructor() {
    super("Your session has expired. Redirecting to sign in.");
    this.name = "SessionExpiredError";
  }
}

export class SessionRefreshUnavailableError extends Error {
  constructor() {
    super("The session could not be checked because the authentication service is unavailable.");
    this.name = "SessionRefreshUnavailableError";
  }
}

function expireSession(): void {
  if (typeof window === "undefined") return;
  // Give an active wizard a synchronous chance to checkpoint its latest form
  // values before navigation unloads the page.
  window.dispatchEvent(new Event("umurage:session-expiring"));
  clearAccessToken();
  if (window.location.pathname === "/login" || redirectingToLogin) return;
  redirectingToLogin = true;
  const event = new Event("umurage:session-expired", { cancelable: true });
  window.dispatchEvent(event);
  if (!event.defaultPrevented) window.location.replace("/login?reason=session-expired");
}

async function responseDetail(response: Response): Promise<string | null> {
  try {
    const body = (await response.clone().json()) as { detail?: unknown; message?: unknown };
    if (typeof body.detail === "string") return body.detail;
    if (typeof body.message === "string") return body.message;
  } catch {}
  return null;
}

async function refreshAccessToken(): Promise<RefreshResult> {
  if (refreshInFlight) return refreshInFlight;
  refreshInFlight = (async () => {
    try {
      const requestRefresh = async (): Promise<RefreshResult> => {
        const response = await fetch(`${getApiUrl()}/api/auth/refresh`, {
          method: "POST",
          credentials: "include",
          cache: "no-store",
        });
        // The backend uses 401 only for a missing, expired, or revoked refresh
        // session. Server errors and other statuses are temporary/operational
        // failures and must never sign the user out.
        if (response.status === 401) return { kind: "expired" };
        if (!response.ok) return { kind: "unavailable" };
        const body = (await response.json()) as { access_token?: unknown };
        if (typeof body.access_token !== "string" || !body.access_token) return { kind: "unavailable" };
        saveAccessToken(body.access_token);
        return { kind: "refreshed", token: body.access_token };
      };
      if (typeof navigator !== "undefined" && navigator.locks) {
        return await navigator.locks.request("umurage-refresh-rotation", requestRefresh);
      }
      return await requestRefresh();
    } catch {
      return { kind: "unavailable" };
    } finally {
      refreshInFlight = null;
    }
  })();
  return refreshInFlight;
}

function sendRequest(path: string, options: RequestInit, token: string | null): Promise<Response> {
  const headers = new Headers(options.headers);
  if (!(typeof FormData !== "undefined" && options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  if (token) headers.set("Authorization", `Bearer ${token}`);
  else headers.delete("Authorization");

  return fetch(`${getApiUrl()}${path}`, {
    ...options,
    cache: "no-store",
    headers,
    credentials: "include",
  });
}

/** Authenticated fetch shared by JSON APIs and protected file downloads. */
export async function apiFetch(path: string, options: RequestInit = {}): Promise<Response> {
  const isLoginRequest = path === "/api/auth/login";
  let token = typeof window === "undefined" ? null : getAccessToken();

  // A reload/new tab has no in-memory access token. Establish the session from
  // the HttpOnly refresh cookie before making protected requests.
  if (!isLoginRequest && typeof window !== "undefined" && !token) {
    const refresh = await refreshAccessToken();
    if (refresh.kind === "expired") {
      expireSession();
      throw new SessionExpiredError();
    }
    if (refresh.kind === "unavailable") throw new SessionRefreshUnavailableError();
    token = refresh.token;
  }

  let response = await sendRequest(path, options, token);
  if (isLoginRequest && response.ok) redirectingToLogin = false;

  // A rejected sign-in is a credential error, not an expired authenticated session.
  if (!isLoginRequest && response.status === 401 && typeof window !== "undefined") {
    const refresh = await refreshAccessToken();
    if (refresh.kind === "expired") {
      expireSession();
      throw new SessionExpiredError();
    }
    if (refresh.kind === "unavailable") throw new SessionRefreshUnavailableError();
    token = refresh.token;
    response = await sendRequest(path, options, token);
  }

  if (!isLoginRequest && response.status === 401) {
    expireSession();
    throw new SessionExpiredError();
  }

  if (!response.ok && !isLoginRequest) {
    const detail = await responseDetail(response);
    if (detail && /(?:access\s+)?token.{0,40}(?:invalid|expired)|(?:invalid|expired).{0,40}(?:access\s+)?token/i.test(detail)) {
      expireSession();
      throw new SessionExpiredError();
    }
  }
  return response;
}

export async function apiRequest<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await apiFetch(path, options);

  if (!response.ok) {
    let detail = `Request failed with status ${response.status}`;
    try {
      const body = (await response.json()) as { detail?: unknown; message?: unknown };
      if (typeof body.detail === "string") detail = body.detail;
      else if (Array.isArray(body.detail)) {
        const issues = body.detail
          .map((issue) => {
            if (!issue || typeof issue !== "object") return null;
            const item = issue as { loc?: unknown[]; msg?: unknown };
            const field = Array.isArray(item.loc)
              ? item.loc.filter((part) => part !== "body" && part !== "query" && part !== "path").join(" → ")
              : "";
            if (typeof item.msg !== "string") return null;
            return field ? `${field}: ${item.msg}` : item.msg;
          })
          .filter((issue): issue is string => Boolean(issue));
        if (issues.length) detail = issues.join("; ");
      } else if (typeof body.message === "string") detail = body.message;
    } catch {}
    throw new Error(detail);
  }

  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}
