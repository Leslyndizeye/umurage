"use client";

import { useEffect, useId, useRef, useState, type KeyboardEvent as ReactKeyboardEvent } from "react";
import { useRouter } from "next/navigation";
import { ChevronDown, LogOut, UserRound } from "lucide-react";

import { logout } from "@/features/authentication/auth-api";
import { announceLogout, clearAccessToken } from "@/features/authentication/auth-store";
import { clearCaseRecovery } from "@/features/cases/draft-recovery";
import type { AuthUser } from "@/features/authentication/types";

export function UserMenu({ user, compact = false, tone = "light" }: { user: AuthUser; compact?: boolean; tone?: "light" | "dark" }) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [renderPanel, setRenderPanel] = useState(false);
  const [closing, setClosing] = useState(false);
  const [loggingOut, setLoggingOut] = useState(false);
  const [logoutError, setLogoutError] = useState(false);
  const menuId = useId();
  const menuRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const closeTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const initials = user.full_name.split(/\s+/).filter((name) => /[a-z0-9]/i.test(name)).slice(0, 2).map((name) => name[0]).join("").toUpperCase();
  const roleLabel = user.role.replaceAll("_", " ").toLowerCase();

  function showMenu() {
    if (closeTimer.current) clearTimeout(closeTimer.current);
    setClosing(false);
    setRenderPanel(true);
    setOpen(true);
  }

  function hideMenu() {
    if (!open) return;
    setOpen(false);
    setClosing(true);
    if (closeTimer.current) clearTimeout(closeTimer.current);
    closeTimer.current = setTimeout(() => {
      setRenderPanel(false);
      setClosing(false);
    }, 170);
  }

  useEffect(() => {
    function onPointerDown(event: PointerEvent) {
      if (!menuRef.current?.contains(event.target as Node)) hideMenu();
    }
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape" && open) {
        hideMenu();
        triggerRef.current?.focus();
      }
    }
    document.addEventListener("pointerdown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("pointerdown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  useEffect(() => () => { if (closeTimer.current) clearTimeout(closeTimer.current); }, []);

  function moveMenuFocus(event: ReactKeyboardEvent<HTMLDivElement>) {
    if (!["ArrowDown", "ArrowUp", "Home", "End"].includes(event.key)) return;
    const items = Array.from(event.currentTarget.querySelectorAll<HTMLElement>('[role="menuitem"]:not(:disabled)'));
    if (!items.length) return;
    event.preventDefault();
    const currentIndex = items.indexOf(document.activeElement as HTMLElement);
    const nextIndex = event.key === "Home" ? 0 : event.key === "End" ? items.length - 1 : event.key === "ArrowDown" ? (currentIndex + 1 + items.length) % items.length : (currentIndex - 1 + items.length) % items.length;
    items[nextIndex].focus();
  }

  async function onLogout() {
    if (loggingOut) return;
    setLoggingOut(true);
    setLogoutError(false);
    try {
      // Keep the local session usable if the server could not revoke it.
      // Do not claim success or discard credentials until revocation succeeds.
      await logout();
      clearAccessToken();
      clearCaseRecovery();
      announceLogout();
      setOpen(false);
      router.replace("/login?reason=logged-out");
      router.refresh();
    } catch {
      setLogoutError(true);
      setLoggingOut(false);
    }
  }

  return (
    <div ref={menuRef} className={`user-menu user-menu-${tone}`}>
      <button
        ref={triggerRef}
        type="button"
        onClick={() => open ? hideMenu() : showMenu()}
        onKeyDown={(event) => {
          if (event.key === "ArrowDown" || event.key === "ArrowUp") {
            event.preventDefault();
            if (!open) showMenu();
            requestAnimationFrame(() => menuRef.current?.querySelector<HTMLElement>('[role="menuitem"]:not(:disabled)')?.focus());
          }
        }}
        aria-label={`Account menu for ${user.full_name}`}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={menuId}
        className={`user-menu-trigger ${compact ? "user-menu-trigger-compact" : ""}`}
      >
        <span className="user-menu-avatar" aria-hidden="true">{initials || <UserRound size={16} />}</span>
        {!compact && <span className="user-menu-trigger-copy"><span className="user-menu-name">{user.full_name}</span><span className="user-menu-role">{roleLabel}</span></span>}
        <ChevronDown className={`user-menu-chevron ${open ? "is-open" : ""}`} aria-hidden="true" size={16} />
      </button>

      {renderPanel && <div id={menuId} role="menu" aria-label="Account" aria-hidden={!open} inert={!open} onKeyDown={moveMenuFocus} className={`user-menu-panel ${closing ? "user-menu-panel-closing" : "user-menu-panel-opening"}`}>
        <div role="none" className="user-menu-identity">
          <span className="user-menu-avatar user-menu-avatar-large" aria-hidden="true">{initials || <UserRound size={18} />}</span>
          <span className="user-menu-identity-copy"><span className="user-menu-name" title={user.full_name}>{user.full_name}</span><span className="user-menu-email" title={user.email}>{user.email}</span><span className="user-menu-role" title={roleLabel}>{roleLabel}</span></span>
        </div>
        <div role="separator" className="user-menu-separator" />
        {logoutError && <p role="alert" className="px-3 py-2 text-xs leading-5 text-[#813a34]">We couldn’t end your session. Check your connection and try again.</p>}
        <div role="group" aria-label="Account actions">
          <button role="menuitem" type="button" disabled={loggingOut} onClick={() => void onLogout()} className="user-menu-item user-menu-item-logout">
            <LogOut size={16} aria-hidden="true" />
            <span>{loggingOut ? "Signing out…" : "Log out"}</span>
          </button>
        </div>
      </div>}
    </div>
  );
}
