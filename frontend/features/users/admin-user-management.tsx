"use client";

import { useCallback, useEffect, useState } from "react";
import { Trash2 } from "lucide-react";
import { listDepartments, type Department } from "@/features/departments/department-api";
import { useWorkspaceUser } from "@/components/workspace-layout";
import { AdminUser, AdminAudit, SetupLink, inviteUser, listAdminAudit, listUsers, resendInvitation, resetUserPassword, updateUser, USER_DEPARTMENT_CODE } from "./user-api";

const roles = ["ASSIGNED_STAFF", "SUPERVISOR", "DIRECTOR", "COMMISSIONER", "COMMISSIONER_GENERAL", "ADMIN"];
const readable = (value: string) => value.toLowerCase().replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());

export function AdminUserManagement() {
  const actor = useWorkspaceUser();
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [audit, setAudit] = useState<AdminAudit[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const [message, setMessage] = useState("");
  const [setup, setSetup] = useState<SetupLink | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<AdminUser | null>(null);
  const [form, setForm] = useState({ email: "", full_name: "", role: "ASSIGNED_STAFF" });
  const userDepartment = departments.find((unit) => unit.code === USER_DEPARTMENT_CODE && unit.unit_type === "DEPARTMENT");

  const reload = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const [people, events, units] = await Promise.all([listUsers(), listAdminAudit(), listDepartments()]);
      setUsers(people); setAudit(events); setDepartments(units.filter((item) => item.is_active));
      if (!units.some((unit) => unit.is_active && unit.code === USER_DEPARTMENT_CODE && unit.unit_type === "DEPARTMENT")) {
        setError("The Legal Services and Board Affairs Department is not configured as an active department. User account management is unavailable.");
      }
    } catch { setError("User administration could not be loaded. Check your connection and try again."); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => { void reload(); }, [reload]);

  async function createAccount(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy("invite"); setError(""); setMessage("");
    if (!userDepartment) {
      setError("The Legal Services and Board Affairs Department is not configured as an active department.");
      setBusy("");
      return;
    }
    try {
      const result = await inviteUser({ ...form, department_id: userDepartment.id });
      setSetup(result); setMessage("Account created. Share the one-time setup link with the new user using an approved secure channel.");
      setForm({ email: "", full_name: "", role: "ASSIGNED_STAFF" }); await reload();
    } catch { setError("The account could not be created. Check the email address and try again."); }
    finally { setBusy(""); }
  }

  async function changeUser(user: AdminUser, patch: Parameters<typeof updateUser>[1]) {
    setBusy(user.id); setError(""); setMessage("");
    try { await updateUser(user.id, patch); setMessage(`Updated ${user.full_name}.`); await reload(); }
    catch { setError(`Could not update ${user.full_name}. No change was confirmed.`); }
    finally { setBusy(""); }
  }

  async function confirmDeleteUser() {
    if (!deleteTarget || deleteTarget.id === actor.id) return;
    const target = deleteTarget;
    setBusy(target.id); setError(""); setMessage("");
    try {
      await updateUser(target.id, { is_active: false, reason: "User access removed by administrator" });
      setDeleteTarget(null);
      setMessage(`Access for ${target.full_name} was removed. Their case and audit history remain preserved.`);
      await reload();
    } catch {
      setError(`Could not remove access for ${target.full_name}. No change was confirmed.`);
    } finally { setBusy(""); }
  }

  async function issueLink(user: AdminUser, action: "invite" | "reset") {
    setBusy(user.id); setError(""); setSetup(null);
    try { setSetup(action === "invite" ? await resendInvitation(user.id) : await resetUserPassword(user.id)); setMessage("A one-time setup link is ready. Share it through an approved secure channel."); }
    catch { setError("A setup link could not be issued. No email was sent."); }
    finally { setBusy(""); }
  }

  if (actor.role !== "ADMIN") return <section className="mx-auto mt-10 max-w-xl rounded-3xl bg-[#f2f2f3] p-8"><h2 className="font-serif text-3xl">Access restricted</h2><p className="mt-2 text-sm text-[#777b86]">Only an ADMIN can manage user accounts.</p></section>;

  return <div className="mx-auto w-full max-w-[1320px] space-y-8">
    <header className="flex flex-wrap items-end justify-between gap-4"><div><p className="section-kicker">Administration / Access</p><h2 className="cases-title">User management</h2><p className="cases-subtitle">Manage accounts, roles, departments and secure account setup.</p></div><button type="button" onClick={() => void reload()} className="case-button case-button-ghost">Refresh</button></header>
    {error && <p role="alert" className="rounded-xl border-l-2 border-[#a84b40] bg-[#f8efed] px-4 py-3 text-sm text-[#743b34]">{error}</p>}
    {message && <p role="status" className="rounded-xl bg-[#f2f2f3] px-4 py-3 text-sm text-[#35413b]">{message}</p>}
    {setup && <section className="rounded-3xl bg-[#f2f2f3] p-6" aria-label="One-time account setup link"><div className="flex flex-wrap items-start justify-between gap-4"><div><h3 className="font-serif text-2xl">Secure setup link</h3><p className="mt-1 text-sm text-[#777b86]">{setup.email_delivery}</p></div><button className="case-button case-button-ghost" onClick={() => setSetup(null)} type="button">Close</button></div><code className="mt-4 block break-all rounded-xl bg-white p-3 text-xs text-[#17191c]">{setup.invitation_url}</code></section>}
    <section className="rounded-3xl bg-[#f2f2f3] p-6 sm:p-8"><h3 className="font-serif text-2xl">Invite a user</h3><p className="mb-5 mt-1 text-sm text-[#777b86]">New users set their own password with a one-time link. UMURAGE does not email it automatically.</p>
      <form onSubmit={(event) => void createAccount(event)} className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <label className="text-xs font-semibold uppercase tracking-wide text-[#777b86]">Full name<input required minLength={2} maxLength={200} className="mt-2 w-full rounded-2xl bg-white px-4 py-3 text-sm normal-case tracking-normal text-[#17191c]" value={form.full_name} onChange={(event) => setForm({ ...form, full_name: event.target.value })}/></label>
        <label className="text-xs font-semibold uppercase tracking-wide text-[#777b86]">Official email<input required type="email" className="mt-2 w-full rounded-2xl bg-white px-4 py-3 text-sm normal-case tracking-normal text-[#17191c]" value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })}/></label>
        <label className="text-xs font-semibold uppercase tracking-wide text-[#777b86]">Role<select className="mt-2 w-full rounded-2xl bg-white px-4 py-3 text-sm normal-case tracking-normal text-[#17191c]" value={form.role} onChange={(event) => setForm({ ...form, role: event.target.value })}>{roles.map((role) => <option key={role} value={role}>{readable(role)}</option>)}</select></label>
        <label className="text-xs font-semibold uppercase tracking-wide text-[#777b86]">Department<select aria-label="Department" className="mt-2 w-full rounded-2xl bg-white px-4 py-3 text-sm normal-case tracking-normal text-[#17191c]" value={userDepartment?.id ?? ""} disabled><option value={userDepartment?.id ?? ""}>{userDepartment?.name ?? "Legal department not configured"}</option></select></label>
        <div className="md:col-span-2 xl:col-span-4"><button disabled={busy === "invite" || !userDepartment} className="case-button case-button-primary disabled:opacity-60" type="submit">{busy === "invite" ? "Creating…" : "Create account and invite"}</button></div>
      </form>
    </section>
    <section className="overflow-hidden rounded-3xl bg-[#f2f2f3] p-4 sm:p-6"><div className="flex items-end justify-between gap-3"><div><h3 className="font-serif text-2xl">Accounts</h3><p className="mt-1 text-sm text-[#777b86]">Passwords are stored as bcrypt hashes and cannot be viewed. Use Reset password to issue a one-time setup link.</p><p className="mt-1 text-sm text-[#777b86]">Role changes and account state changes are recorded in the audit history.</p></div><span className="text-sm text-[#777b86]">{users.length} users</span></div>
      {loading ? <p className="py-8 text-sm text-[#777b86]">Loading accounts…</p> : <div className="mt-5 overflow-x-auto rounded-xl bg-white"><table className="admin-user-table w-full min-w-[1400px] table-fixed border-collapse text-left text-sm">
        <thead className="bg-[#fafafb] text-xs uppercase tracking-wider text-[#777b86]"><tr className="border-b border-gray-100">
          <th className="w-[25%] px-4 py-3 align-middle">Person</th>
          <th className="w-[20%] px-4 py-3 align-middle">Role</th>
          <th className="w-[25%] px-4 py-3 align-middle">Department</th>
          <th className="w-[10%] px-4 py-3 align-middle">Status</th>
          <th className="w-[20%] px-4 py-3 align-middle text-right">Actions</th>
        </tr></thead>
        <tbody>{users.map((user) => <tr key={user.id} className="border-b border-gray-100 align-middle">
          <td className="w-[25%] px-4 py-3 align-middle"><p className="truncate font-medium text-[#17191c]" title={user.full_name}>{user.full_name}</p><p className="truncate text-xs text-[#626b70]" title={user.email}>{user.email}</p></td>
          <td className="w-[20%] px-4 py-3 align-middle"><span className="text-sm text-gray-700">{readable(user.role)}</span></td>
          <td className="w-[25%] px-4 py-3 align-middle"><span className="text-sm text-gray-700">{userDepartment?.name ?? "Legal department not configured"}</span></td>
          <td className="w-[10%] px-4 py-3 align-middle"><span className={user.is_active ? "text-[#355b45]" : "text-[#777b86]"}>{user.is_active ? "Active" : user.invitation_pending ? "Invite pending" : "Inactive"}</span></td>
          <td className="w-[20%] px-4 py-3 align-middle"><div className="flex items-center justify-end gap-2">
            <button type="button" disabled={busy === user.id || user.id === actor.id} onClick={() => void changeUser(user, { is_active: !user.is_active, reason: "Account state updated by administrator" })} className="whitespace-nowrap rounded-md border border-[#d8d4ca] px-2 py-1 text-xs text-[#1e2428] hover:bg-[#f1ebdd] disabled:opacity-50">{user.is_active ? "Deactivate" : "Activate"}</button>
            {!user.is_active ? <button type="button" disabled={busy === user.id} onClick={() => void issueLink(user, "invite")} className="whitespace-nowrap rounded-md border border-[#d8d4ca] px-2 py-1 text-xs text-[#1e2428] hover:bg-[#f1ebdd] disabled:opacity-50">Resend invite</button> : <button type="button" disabled={busy === user.id} onClick={() => void issueLink(user, "reset")} className="whitespace-nowrap rounded-md border border-[#d8d4ca] px-2 py-1 text-xs text-[#1e2428] hover:bg-[#f1ebdd] disabled:opacity-50">Reset password</button>}
            <button type="button" disabled={busy === user.id || user.id === actor.id} aria-label={`Delete user ${user.full_name}`} title="Remove this user's access" onClick={() => setDeleteTarget(user)} className="inline-flex size-8 shrink-0 items-center justify-center rounded-md border border-[#d8d4ca] text-[#913f36] transition hover:bg-[#f7efed] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#17191c] disabled:opacity-40"><Trash2 aria-hidden="true" size={15}/></button>
          </div></td>
        </tr>)}{!users.length && <tr className="border-b border-gray-100"><td className="px-4 py-3 text-center align-middle text-[#777b86]" colSpan={5}>No accounts found.</td></tr>}</tbody>
      </table></div>}
    </section>
    <section className="rounded-3xl bg-[#f2f2f3] p-6"><h3 className="font-serif text-2xl">Administrator activity</h3><div className="mt-4 divide-y divide-white">{audit.slice(0, 12).map((event) => <div key={event.id} className="flex flex-wrap justify-between gap-2 py-3 text-sm"><span className="text-[#17191c]">{readable(event.event_type)}{event.target_user_id ? ` · account ${event.target_user_id.slice(0, 8)}` : ""}</span><time className="text-xs text-[#777b86]">{new Date(event.created_at).toLocaleString()}</time></div>)}{!audit.length && <p className="py-4 text-sm text-[#777b86]">No administrator events have been recorded.</p>}</div></section>
    {deleteTarget && <div className="fixed inset-0 z-50 grid place-items-center bg-[#17191c]/45 p-4" onMouseDown={(event) => { if (event.target === event.currentTarget && !busy) setDeleteTarget(null); }}><section role="dialog" aria-modal="true" aria-labelledby="delete-user-title" className="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl"><h3 id="delete-user-title" className="font-serif text-2xl text-[#17191c]">Remove user access?</h3><p className="mt-3 text-sm leading-6 text-[#626b70]">{deleteTarget.full_name} will no longer be able to sign in. Their case records and audit history will be kept, and an administrator can reactivate the account later.</p><div className="mt-6 flex justify-end gap-3"><button type="button" disabled={Boolean(busy)} onClick={() => setDeleteTarget(null)} className="case-button case-button-ghost">Cancel</button><button type="button" disabled={Boolean(busy)} onClick={() => void confirmDeleteUser()} className="case-button case-button-primary !bg-[#913f36] disabled:opacity-60">{busy === deleteTarget.id ? "Removing…" : "Remove access"}</button></div></section></div>}
  </div>;
}
