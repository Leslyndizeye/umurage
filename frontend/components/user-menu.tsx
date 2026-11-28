"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { getCurrentUser, logout } from "@/features/authentication/auth-api";
import { clearAccessToken } from "@/features/authentication/auth-store";
import type { AuthUser } from "@/features/authentication/types";

export function UserMenu() {
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);

  useEffect(() => {
    getCurrentUser()
      .then(setUser)
      .catch(() => router.replace("/login"));
  }, [router]);

  async function onLogout() {
    try {
      await logout();
    } finally {
      clearAccessToken();
      router.replace("/login");
    }
  }

  return (
    <div className="flex items-center gap-3 text-sm">
      {user && (
        <span>
          {user.full_name} · {user.role}
        </span>
      )}
      <button type="button" onClick={onLogout} className="rounded border border-white/40 px-3 py-1">
        Logout
      </button>
    </div>
  );
}
