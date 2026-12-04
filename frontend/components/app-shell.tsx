"use client";

import Image from "next/image";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { Activity, BookOpen, Building2, FileClock, Folder, LayoutDashboard, Menu, Users, X } from "lucide-react";

import { UserMenu } from "@/components/user-menu";
import type { AuthUser } from "@/features/authentication/types";
import rraLogo from "@/src/images/image-removebg-preview (36).png";

const departmentRoles = ["ADMIN", "COMMISSIONER_GENERAL"];
const caseRoles = ["ADMIN", "ASSIGNED_STAFF", "SUPERVISOR", "DIRECTOR", "COMMISSIONER", "COMMISSIONER_GENERAL"];

export function AppShell({ user, children, variant = "dashboard" }: { user: AuthUser; children: React.ReactNode; variant?: "default" | "dashboard" }) {
  const pathname = usePathname();
  const [menuOpen, setMenuOpen] = useState(false);
  const canManageDepartments = departmentRoles.includes(user.role);
  const canAccessCases = caseRoles.includes(user.role);
  const onDepartments = pathname === "/admin/departments";
  const onUsers = pathname === "/admin/users";
  const onDrafts = pathname === "/drafts";
  const onCases = pathname.startsWith("/cases");
  const onLegalLibrary = pathname.startsWith("/legal-library");
  const onLegalLibraryAdmin = pathname.startsWith("/admin/legal-library");
  const onAudit = pathname.startsWith("/admin/audit");
  const pageTitle = onDepartments ? "Department catalogue" : onUsers ? "User management" : onAudit ? "Audit Log" : onLegalLibraryAdmin ? "Legal Library Management" : onLegalLibrary ? "Legal Library" : onCases ? "Case management" : onDrafts ? "Drafts and unfinished work" : pathname === "/dashboard" ? "Overview" : "Your workspace";
  const pageGroup = onDepartments || onUsers || onAudit || onLegalLibraryAdmin ? "Administration" : onCases ? "Legal work" : "Workspace";

  return (
    <div className={`app-frame ${variant === "dashboard" ? "app-frame-dashboard" : ""} flex h-screen w-full min-h-0 flex-col overflow-hidden md:flex-row`}>
      {variant === "dashboard" && menuOpen && <button type="button" aria-label="Close navigation" onClick={() => setMenuOpen(false)} className="app-sidebar-backdrop fixed inset-0 z-20 bg-ink/25 md:hidden" />}
      <aside className={`${menuOpen ? "block z-30" : "hidden"} app-sidebar ${variant === "dashboard" ? "app-sidebar-dashboard" : ""} relative shrink-0 text-white md:flex md:flex-col`}>
        <Link href="/dashboard" onClick={() => setMenuOpen(false)} className={`sidebar-brand ${variant === "dashboard" ? "sidebar-brand-dashboard" : ""}`} aria-label="UMURAGE home">
          {variant === "dashboard" ? <>
          <span className="sidebar-logo-surface dashboard-logo-surface"><Image src={rraLogo} alt="Rwanda Revenue Authority" priority unoptimized className="h-auto w-full object-contain" /></span>
          <span className="sidebar-brand-caption dashboard-brand-caption"><span className="font-semibold tracking-[.07em]">UMURAGE</span><span>Legal workspace</span></span>
          </> : <>
          <span className="sidebar-logo-surface"><Image src={rraLogo} alt="Rwanda Revenue Authority" priority unoptimized className="h-auto w-full object-contain" /></span>
          <span className="sidebar-brand-caption"><span className="font-semibold tracking-[.07em]">UMURAGE</span><span className="px-1.5 text-white/30">·</span>Legal workspace</span>
          </>}</Link>

        <nav aria-label="Main navigation" className={`relative z-[1] px-3 pb-5 pt-5 ${variant === "dashboard" ? "dashboard-nav" : ""}`}>
          <p className="nav-group-label">Workspace</p>
          <Link href="/dashboard" onClick={() => setMenuOpen(false)} aria-current={pathname === "/dashboard" ? "page" : undefined} className={`nav-item ${pathname === "/dashboard" ? "nav-item-active" : "nav-item-idle"}`}><LayoutDashboard aria-hidden="true"/><span>Overview</span></Link>
          {canManageDepartments && <Link href="/admin/departments" onClick={() => setMenuOpen(false)} aria-current={onDepartments ? "page" : undefined} className={`nav-item ${onDepartments ? "nav-item-active" : "nav-item-idle"}`}><Building2 aria-hidden="true"/><span>Departments</span></Link>}
          {user.role === "ADMIN" && <Link href="/admin/users" onClick={() => setMenuOpen(false)} aria-current={onUsers ? "page" : undefined} className={`nav-item ${onUsers ? "nav-item-active" : "nav-item-idle"}`}><Users aria-hidden="true"/><span>User management</span></Link>}
          {canAccessCases && <Link href="/cases" onClick={() => setMenuOpen(false)} aria-current={onCases ? "page" : undefined} className={`nav-item ${onCases ? "nav-item-active" : "nav-item-idle"}`}><Folder aria-hidden="true"/><span>{user.role === "ADMIN" ? "All Cases" : variant === "dashboard" ? "My Cases" : "Case management"}</span></Link>}
          {user.role === "ASSIGNED_STAFF" && <Link href="/drafts" onClick={() => setMenuOpen(false)} aria-current={onDrafts ? "page" : undefined} className={`nav-item ${onDrafts ? "nav-item-active" : "nav-item-idle"}`}><FileClock aria-hidden="true"/><span>Drafts</span></Link>}
          <Link href="/legal-library" onClick={() => setMenuOpen(false)} aria-current={onLegalLibrary && !onLegalLibraryAdmin ? "page" : undefined} className={`nav-item ${onLegalLibrary && !onLegalLibraryAdmin ? "nav-item-active" : "nav-item-idle"}`}><BookOpen aria-hidden="true"/><span>Legal Library</span></Link>
          {user.role === "ADMIN" && <div className="mt-5 border-t border-white/10 pt-4"><p className="nav-group-label">Administration</p><Link href="/admin/legal-library" onClick={() => setMenuOpen(false)} aria-current={onLegalLibraryAdmin ? "page" : undefined} className={`nav-item ${onLegalLibraryAdmin ? "nav-item-active" : "nav-item-idle"}`}><BookOpen aria-hidden="true"/><span>Legal Library Management</span></Link><Link href="/admin/audit" onClick={() => setMenuOpen(false)} aria-current={onAudit ? "page" : undefined} className={`nav-item ${onAudit ? "nav-item-active" : "nav-item-idle"}`}><Activity aria-hidden="true"/><span>Audit Log</span></Link></div>}

        </nav>

        <div className={`relative z-[1] mt-auto px-5 pb-5 pt-4 ${variant === "dashboard" ? "dashboard-sidebar-foot" : ""}`}>
          {variant === "dashboard" && <UserMenu user={user} compact={false} tone="dark"/>}
          {variant !== "dashboard" && <>
          <div className="mb-3 h-px bg-white/10"/>
          <p className="text-[11px] font-medium text-white/75">Republic of Rwanda</p>
          <p className="mt-1 text-[10px] text-white/45">RRA · Law Department</p>
          </>}
        </div>
      </aside>

      <div className={`app-main ${variant === "dashboard" ? "app-main-dashboard" : ""} flex min-h-0 min-w-0 flex-1 flex-col`}>
        <header className={`app-header sticky top-0 z-10 flex min-h-16 items-center justify-between gap-4 bg-white/95 px-4 backdrop-blur md:px-7 ${variant === "dashboard" ? "dashboard-mobile-header" : ""}`}>
          <div className="flex min-w-0 items-center gap-3">
            <button type="button" aria-label="Toggle navigation" aria-expanded={menuOpen} onClick={() => setMenuOpen(!menuOpen)} className="mobile-menu-button md:hidden">{menuOpen ? <X className="h-4 w-4"/> : <Menu className="h-4 w-4"/>}</button>
            <div className="min-w-0"><p className="truncate text-[10px] font-medium text-[#737b7f]">UMURAGE <span className="px-1.5 text-[#aeb3b5]">/</span> {pageGroup}</p><h1 className="mt-0.5 truncate text-[14px] font-semibold tracking-tight text-[#202326]">{pageTitle}</h1></div>
          </div>
          <div className="flex shrink-0 items-center gap-3 sm:gap-5">
            {variant === "dashboard" && <span className="dashboard-header-user">{user.full_name}<small>{user.role.replaceAll("_", " ").toLowerCase()}</small></span>}
          {variant !== "dashboard" && <UserMenu user={user} compact={false} tone="light"/>}
          </div>
        </header>
        <main className={`mx-auto w-full max-w-[1320px] flex-1 px-4 py-5 sm:px-6 md:px-8 md:py-7 ${variant === "dashboard" ? "dashboard-shell-main" : ""}`}>{children}</main>
        {variant !== "dashboard" && <footer className="app-footer flex items-center justify-between px-4 py-3 md:px-7"><p>UMURAGE <span className="px-1.5 text-[#b4b7b7]">/</span> Law Department</p><p className="hidden sm:block">A secure workspace for public service</p></footer>}
      </div>
    </div>
  );
}
