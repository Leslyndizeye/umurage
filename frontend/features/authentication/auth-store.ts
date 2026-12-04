export interface AuthUser {
  id: string;
  email: string;
  full_name: string;
  role: string;
  department_id: string | null;
  is_active: boolean;
  is_sample: boolean;
}

// Access credentials stay in memory only. A page reload or a new tab obtains a
// fresh short-lived token through the HttpOnly refresh cookie.
let accessToken: string | null = null;

export function saveAccessToken(token: string): void {
  accessToken = token;
}

export function clearAccessToken(): void {
  accessToken = null;
}

export function getAccessToken(): string | null {
  return accessToken;
}

const LOGOUT_EVENT = "umurage:session-ended";
const LOGOUT_STORAGE_KEY = "umurage:session-ended";

/** Tell other tabs to discard their in-memory authenticated workspace. */
export function announceLogout(): void {
  if (typeof window === "undefined") return;
  try {
    const channel = new BroadcastChannel("umurage-auth");
    channel.postMessage({ type: LOGOUT_EVENT });
    channel.close();
  } catch {
    // The storage event below is the compatibility fallback.
  }
  try {
    window.localStorage.setItem(LOGOUT_STORAGE_KEY, String(Date.now()));
  } catch {
    // Private browsing settings may disable localStorage; same-tab logout
    // still proceeds and the backend revocation remains authoritative.
  }
}

export function subscribeToLogout(callback: () => void): () => void {
  if (typeof window === "undefined") return () => undefined;
  const channel = typeof BroadcastChannel !== "undefined" ? new BroadcastChannel("umurage-auth") : null;
  const onMessage = (event: MessageEvent<{ type?: string }>) => {
    if (event.data?.type === LOGOUT_EVENT) callback();
  };
  const onStorage = (event: StorageEvent) => {
    if (event.key === LOGOUT_STORAGE_KEY) callback();
  };
  channel?.addEventListener("message", onMessage);
  window.addEventListener("storage", onStorage);
  return () => {
    channel?.removeEventListener("message", onMessage);
    channel?.close();
    window.removeEventListener("storage", onStorage);
  };
}
