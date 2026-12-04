"use client";

import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { AppShell } from "@/components/app-shell";
import { getCurrentUser } from "@/features/authentication/auth-api";
import { clearAccessToken, subscribeToLogout } from "@/features/authentication/auth-store";
import { SessionExpiredError } from "@/lib/api";
import type { AuthUser } from "@/features/authentication/types";

const WorkspaceUserContext = createContext<AuthUser | null>(null);

export function useWorkspaceUser() {
  const user = useContext(WorkspaceUserContext);
  if (!user) throw new Error("useWorkspaceUser must be used inside the authenticated workspace layout");
  return user;
}

export function WorkspaceLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [checking, setChecking] = useState(true);
  const [validationError, setValidationError] = useState("");
  const [validatedPath, setValidatedPath] = useState("");
  const checkingRef = useRef(false);
  const lastValidatedAt = useRef(0);
  const pathnameRef = useRef(pathname);
  pathnameRef.current = pathname;

  const validateSession = useCallback(async (force = false) => {
    const targetPath = pathnameRef.current;
    if (checkingRef.current) return;
    if (!force && Date.now() - lastValidatedAt.current < 30_000) return;
    checkingRef.current = true;
    setValidationError("");
    setChecking(true);
    // Do not leave a restored or backgrounded protected view visible while its
    // session is being checked again.
    setUser(null);
    try {
      const current = await getCurrentUser();
      if (window.location.pathname !== targetPath) return;
      setUser(current);
      setValidatedPath(targetPath);
      lastValidatedAt.current = Date.now();
      document.documentElement.style.visibility = "";
    } catch (error: unknown) {
      if (error instanceof SessionExpiredError) {
        document.documentElement.style.visibility = "hidden";
      } else {
        document.documentElement.style.visibility = "";
        // A failed network/auth-service check is not proof that the session
        // expired. Keep the credential and let the user retry safely.
        setValidationError("We could not verify your session. Check your connection and try again.");
      }
    } finally {
      checkingRef.current = false;
      setChecking(false);
      if (window.location.pathname !== targetPath) void validateSession(true);
    }
  }, [router]);

  useEffect(() => {
    void validateSession(true);
    const unsubscribe = subscribeToLogout(() => {
      clearAccessToken();
      setUser(null);
      setChecking(false);
      document.documentElement.style.visibility = "hidden";
      router.replace("/login?reason=logged-out");
    });
    const revalidateWhenActive = () => {
      if (document.visibilityState === "visible") void validateSession();
    };
    const onPageShow = (event: PageTransitionEvent) => {
      if (event.persisted) {
        document.documentElement.style.visibility = "hidden";
        void validateSession(true);
      }
    };
    const onPageHide = () => {
      // A BFCache snapshot must not contain a view that remains visible before
      // the restored document has checked the current server session.
      document.documentElement.style.visibility = "hidden";
    };
    const onSessionExpired = (event: Event) => {
      event.preventDefault();
      setUser(null);
      setChecking(false);
      document.documentElement.style.visibility = "";
      router.replace("/login?reason=session-expired");
    };
    window.addEventListener("focus", revalidateWhenActive);
    window.addEventListener("pageshow", onPageShow);
    window.addEventListener("pagehide", onPageHide);
    window.addEventListener("umurage:session-expired", onSessionExpired);
    document.addEventListener("visibilitychange", revalidateWhenActive);
    return () => {
      unsubscribe();
      window.removeEventListener("focus", revalidateWhenActive);
      window.removeEventListener("pageshow", onPageShow);
      window.removeEventListener("pagehide", onPageHide);
      window.removeEventListener("umurage:session-expired", onSessionExpired);
      document.removeEventListener("visibilitychange", revalidateWhenActive);
      // If a failed session check replaces this route with /login, reveal the
      // new public document after the protected layout has been removed.
      document.documentElement.style.visibility = "";
    };
  }, [pathname, router, validateSession]);

  if (validationError && !checking) return <main className="grid min-h-screen place-items-center bg-white p-6"><section className="w-full max-w-md rounded-3xl bg-[#f7f7f8] p-8 text-center"><h1 className="font-serif text-2xl text-[#17191c]">Workspace connection paused</h1><p role="alert" className="mt-3 text-sm leading-6 text-[#626b70]">{validationError}</p><button type="button" onClick={() => void validateSession(true)} className="mt-6 rounded-full bg-[#1a1614] px-5 py-3 text-sm text-white">Try again</button></section></main>;

  if (!user || checking || validatedPath !== pathname) return <div className="app-frame app-frame-dashboard flex h-screen w-full overflow-hidden">
    <aside aria-hidden="true" className="app-sidebar app-sidebar-dashboard hidden shrink-0 md:block" />
    <div className="app-main app-main-dashboard flex min-w-0 flex-1 flex-col">
      <header className="app-header flex min-h-[72px] items-center border-b border-gray-200 px-8"><span className="h-3 w-28 animate-pulse rounded bg-gray-100" /></header>
      <main className="dashboard-shell-main flex-1 overflow-y-auto bg-white p-10" aria-label="Loading secure workspace">
        <div className="h-8 w-64 animate-pulse rounded bg-gray-100" />
        <div className="mt-8 grid grid-cols-2 gap-4 lg:grid-cols-4">{[0, 1, 2, 3].map((item) => <div key={item} className="h-32 animate-pulse rounded-2xl bg-[#f7f7f8]" />)}</div>
        <div className="mt-8 h-64 animate-pulse rounded-2xl bg-[#f7f7f8]" />
      </main>
    </div>
  </div>;

  return <WorkspaceUserContext.Provider value={user}><AppShell user={user} variant="dashboard">{children}</AppShell></WorkspaceUserContext.Provider>;
}
