"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Clock3, FileText, Inbox, Search, Users, type LucideIcon } from "lucide-react";

import { useWorkspaceUser } from "@/components/workspace-layout";
import type { AuthUser } from "@/features/authentication/types";
import { getDashboardOverview } from "@/features/dashboard/dashboard-api";
import type { DashboardOverview } from "@/features/dashboard/types";

const caseRoles = ["ADMIN", "ASSIGNED_STAFF", "SUPERVISOR", "DIRECTOR", "COMMISSIONER", "COMMISSIONER_GENERAL"];
const assignmentRoles = ["SUPERVISOR", "DIRECTOR", "COMMISSIONER"];
const registrationStepLabels = ["Case information", "Who sent this request?", "What exactly do you want the Legal Department to do for you?", "Tell us about the matter", "Who will handle this case?"];
const formatDate = new Intl.DateTimeFormat("en-RW", { day: "2-digit", month: "short", year: "numeric" });

function registrationStageLabel(status: string, step: number | null | undefined) {
  if (status !== "DRAFT") return "Registration complete";
  if (step === null || step === undefined || !Number.isInteger(step) || step < 0 || step >= registrationStepLabels.length) return "Step information unavailable";
  return `Step ${step + 1} of ${registrationStepLabels.length} · ${registrationStepLabels[step]}`;
}

function statusLabel(status: string, role: string) {
  if (status === "REGISTERED" && assignmentRoles.includes(role)) return "Awaiting assignment";
  return status.toLowerCase().replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function statusTone(status: string) {
  if (status === "DRAFT") return "dashboard-status-draft";
  if (status === "REGISTERED") return "dashboard-status-registered";
  if (status === "ASSIGNED") return "dashboard-status-assigned";
  return "dashboard-status-neutral";
}

function getRoleMetric(data: DashboardOverview) {
  if (data.role === "ASSIGNED_STAFF") return { label: "Assigned to me", value: data.metrics.assigned_to_me, note: "Cases in your assigned caseload", icon: Inbox, href: "/cases?scope=assigned" };
  if (data.role === "SUPERVISOR") return { label: "Awaiting my review", value: data.workflow_counts.SUPERVISOR ?? 0, note: "Cases currently at your review stage", icon: Users, href: "/cases?scope=review" };
  if (data.role === "ADMIN") return { label: "User accounts", value: data.metrics.total_users ?? 0, note: "All accounts in UMURAGE", icon: Users, href: "/admin/users" };
  if (["DIRECTOR", "COMMISSIONER", "COMMISSIONER_GENERAL"].includes(data.role)) return { label: "At my approval stage", value: data.workflow_counts[data.role] ?? 0, note: "Cases awaiting your role's review", icon: Clock3, href: "/cases?scope=review" };
  return { label: "Registered by me", value: data.metrics.registered_by_me, note: "Cases entered by your account", icon: FileText, href: "/cases?scope=registered" };
}

function DashboardContent({ user, data, loading, error, retry }: { user: AuthUser; data: DashboardOverview | null; loading: boolean; error: boolean; retry: () => void }) {
  const [search, setSearch] = useState("");
  const name = user.full_name.trim().split(/\s+/)[0] || "there";
  const now = data?.as_of ? new Date(data.as_of) : new Date();
  const greeting = now.getHours() < 12 ? "Good morning" : now.getHours() < 17 ? "Good afternoon" : "Good evening";
  const recentCases = useMemo(() => {
    const needle = search.trim().toLocaleLowerCase();
    return (data?.recent_cases ?? []).filter((record) => (!needle || [record.reference, record.title, record.request_type, record.status, record.registrar_name].some((value) => value?.toLocaleLowerCase().includes(needle))));
  }, [data?.recent_cases, data?.role, search]);
  const roleMetric = data ? getRoleMetric(data) : null;
  const primaryStatus = "REGISTERED";
  const isAssignmentRole = Boolean(data?.role && assignmentRoles.includes(data.role));
  const primaryStatusTitle = data?.role === "ADMIN" ? "Submitted cases" : isAssignmentRole ? "Awaiting assignment" : "Submitted cases";
  const primaryStatusNote = data?.role === "ADMIN" ? "Cases submitted for review." : isAssignmentRole ? "Submitted cases in your access scope" : "Submitted cases you can access";
  const count = data?.status_counts[primaryStatus] ?? 0;

  return <div className="dashboard-page">
    <div className="dashboard-topbar">
      <div><h2 className="dashboard-greeting">{greeting}, {name}</h2><p className="dashboard-subtitle">Here are your cases and what you need to do.</p></div>
      <div className="dashboard-tools">
        <label className="dashboard-search-wrap" htmlFor="dashboard-search"><Search aria-hidden="true"/><input id="dashboard-search" className="dashboard-search" type="search" placeholder="Search recent cases" value={search} onChange={(event) => setSearch(event.target.value)} /></label>
        {user.role === "ASSIGNED_STAFF" && <Link href="/cases/new" className="dashboard-primary-action">+ Register a Case</Link>}
      </div>
    </div>

    {!caseRoles.includes(user.role) ? <section className="dashboard-panel dashboard-no-access"><h3>Case access is restricted</h3><p>Your account does not have a legal case role. Use the administration links in the sidebar to continue.</p><Link href="/admin/departments">Open department directory <span aria-hidden="true">→</span></Link></section> : loading ? <p className="dashboard-loading" role="status">Loading your case overview…</p> : error || !data ? <section className="dashboard-panel dashboard-no-access" role="alert"><h3>Overview unavailable</h3><p>Your case overview could not be loaded. Your records have not been changed.</p><button onClick={retry} type="button">Try again</button></section> : <>
      <section className="dashboard-metrics" aria-label="Case workload summary">
        <Metric icon={FileText} label={user.role === "ADMIN" ? "All Cases" : "Cases in my scope"} value={data.metrics.accessible_cases} note={user.role === "ADMIN" ? "All records, including drafts." : "Records available to your account."} href="/cases" />
        {user.role === "ADMIN" && <Metric icon={Clock3} label="Drafts in system" value={data.status_counts.DRAFT ?? 0} note="Unsubmitted registrations across UMURAGE." href="/cases?status=DRAFT" />}
        {user.role !== "ADMIN" && <Metric icon={Clock3} label="My Drafts" value={data.metrics.drafts_by_me} note="Saved by you, not yet submitted." href="/cases?status=DRAFT" />}
        <Metric icon={roleMetric?.icon ?? FileText} label={roleMetric?.label ?? "My Workload"} value={roleMetric?.value ?? 0} note={roleMetric?.note ?? "Current case workload."} href={roleMetric?.href} />
        <Metric icon={Inbox} label={primaryStatusTitle} value={count} note={primaryStatusNote} href="/cases?status=REGISTERED" />
      </section>

      <div className="dashboard-columns">
        <section className="dashboard-panel dashboard-recent" aria-labelledby="recent-cases-heading">
          <div className="dashboard-panel-heading"><div><h3 id="recent-cases-heading">{user.role === "ADMIN" ? "Recent Cases" : "My Recent Cases"}</h3><p>{user.role === "ADMIN" ? "Latest records, including drafts, in UMURAGE." : "Latest records you are allowed to access."}</p></div><Link href="/cases">{user.role === "ADMIN" ? "All Cases" : "See all"} <span aria-hidden="true">→</span></Link></div>
          <div className="dashboard-table-scroll"><table className="dashboard-table"><thead><tr><th scope="col">Reference</th>{user.role === "ADMIN" && <><th scope="col">Owner</th><th scope="col">Registration stage</th></>}<th scope="col">Type</th><th scope="col">Updated</th><th scope="col">Status</th></tr></thead><tbody>
            {recentCases.map((record) => <tr key={record.id}><td data-label="Reference"><Link href={record.status === "DRAFT" && user.role === "ASSIGNED_STAFF" ? `/cases/${record.id}/edit` : `/cases/${record.id}`} className="dashboard-case-link">{record.reference ?? (record.title || "Draft in progress")}</Link>{record.reference && <span className="dashboard-mobile-title">{record.title}</span>}</td>{user.role === "ADMIN" && <><td data-label="Owner">{record.registrar_name ?? "Unknown"}</td><td data-label="Registration stage">{registrationStageLabel(record.status, record.registration_step)}</td></>}<td data-label="Type"><span className="dashboard-case-type">{record.request_type}</span></td><td data-label="Updated"><time dateTime={record.updated_at}>{formatDate.format(new Date(record.updated_at))}</time></td><td data-label="Status"><span className={`dashboard-status ${statusTone(record.status)}`}><i aria-hidden="true"/>{statusLabel(record.status, user.role)}</span></td></tr>)}
            {!recentCases.length && <tr><td colSpan={user.role === "ADMIN" ? 6 : 4} className="dashboard-empty-row">{search ? "No recent cases match your search." : user.role === "ADMIN" ? "No case records are available." : "No accessible cases yet. Start a registration to create a draft."}</td></tr>}
          </tbody></table></div>
        </section>

        <aside className="dashboard-panel dashboard-tasks" aria-labelledby="dashboard-tasks-heading">
          <div className="dashboard-panel-heading dashboard-task-heading"><div><h3 id="dashboard-tasks-heading">Things You Need to Do</h3><p>Actions based on your current case records.</p></div></div>
          <div className="dashboard-task-list">
            {assignmentRoles.includes(user.role) && (data.status_counts.REGISTERED ?? 0) > 0 && <Task title="Assign registered cases" detail={`${data.status_counts.REGISTERED} submitted ${data.status_counts.REGISTERED === 1 ? "case is" : "cases are"} awaiting an authorized assignment.`} href="/cases" />}
            {user.role !== "ADMIN" && data.metrics.drafts_by_me > 0 && <Task title="Continue unfinished work" detail={`${data.metrics.drafts_by_me} registration draft${data.metrics.drafts_by_me === 1 ? " is" : "s are"} saved under your account.`} href="/drafts" />}
            {user.role === "ASSIGNED_STAFF" && data.metrics.assigned_to_me > 0 && <Task title="Review assigned cases" detail={`${data.metrics.assigned_to_me} case ${data.metrics.assigned_to_me === 1 ? "is" : "are"} in your assigned caseload.`} href="/cases" />}
            {user.role === "SUPERVISOR" && (data.workflow_counts.SUPERVISOR ?? 0) > 0 && <Task title="Review cases awaiting your decision" detail={`${data.workflow_counts.SUPERVISOR} case${data.workflow_counts.SUPERVISOR === 1 ? " is" : "s are"} waiting at your review stage.`} href="/cases" />}
            {["DIRECTOR", "COMMISSIONER", "COMMISSIONER_GENERAL"].includes(user.role) && (data.workflow_counts[user.role] ?? 0) > 0 && <Task title={`Review cases at ${user.role.replaceAll("_", " ").toLowerCase()} stage`} detail={`${data.workflow_counts[user.role]} case${data.workflow_counts[user.role] === 1 ? " is" : "s are"} waiting for your approval stage.`} href="/cases" />}
            {user.role === "ADMIN" && <Task title="Manage UMURAGE access" detail={`${data.metrics.total_users ?? 0} user accounts are in the system. Account changes are recorded in the audit history.`} href="/admin/users" />}
            {assignmentRoles.includes(user.role) && (data.status_counts.REGISTERED ?? 0) === 0 && data.metrics.drafts_by_me === 0 && <p className="dashboard-no-tasks">No cases currently need your attention.</p>}
            {user.role === "ASSIGNED_STAFF" && data.metrics.assigned_to_me === 0 && data.metrics.drafts_by_me === 0 && <p className="dashboard-no-tasks">No assigned cases or drafts currently need your attention.</p>}
            {user.role === "SUPERVISOR" && (data.workflow_counts.SUPERVISOR ?? 0) === 0 && <p className="dashboard-no-tasks">No cases are currently waiting for your review.</p>}
          </div>
        </aside>
      </div>
    </>}
  </div>;
}

function Metric({ icon: Icon, label, value, note, href }: { icon: LucideIcon; label: string; value: number; note: string; href?: string }) {
  const content = <><div className="dashboard-metric-label"><p>{label}</p><Icon aria-hidden="true"/></div><strong>{value.toLocaleString()}</strong><span>{note}</span></>;
  return href ? <Link href={href} className="dashboard-metric dashboard-metric-link" aria-label={`${label}: ${value}. Open ${label}.`}>{content}</Link> : <article className="dashboard-metric">{content}</article>;
}

function Task({ title, detail, href }: { title: string; detail: string; href: string }) {
  return <article className="dashboard-task"><div><h4>{title}</h4><p>{detail}</p><Link href={href}>Open <span aria-hidden="true">→</span></Link></div></article>;
}

export default function DashboardPage() {
  const user = useWorkspaceUser();
  const [data, setData] = useState<DashboardOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);

  const refresh = useCallback(async () => {
    setLoading(true); setError(false);
    try { setData(await getDashboardOverview()); } catch { setError(true); } finally { setLoading(false); }
  }, []);

  useEffect(() => {
    let active = true;
    if (!caseRoles.includes(user.role)) { setLoading(false); return () => { active = false; }; }
    getDashboardOverview().then((result) => { if (active) setData(result); })
      .catch(() => { if (active) setError(true); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [user]);

  return <DashboardContent user={user} data={data} loading={loading} error={error} retry={() => void refresh()} />;
}
