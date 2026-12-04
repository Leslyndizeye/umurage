"use client";

import { useSearchParams } from "next/navigation";
import Link from "next/link";
import { FormEvent, Suspense, useState } from "react";
import { acceptAccountSetup } from "./user-api";

function SetPasswordFields() {
  const params = useSearchParams();
  const token = params.get("token") ?? "";
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [error, setError] = useState("");
  const [complete, setComplete] = useState(false);
  const [saving, setSaving] = useState(false);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setError("");
    if (!token) { setError("This setup link is missing its one-time token. Ask an administrator for a new link."); return; }
    if (password.length < 12) { setError("Use at least 12 characters."); return; }
    if (password !== confirmation) { setError("The passwords do not match."); return; }
    setSaving(true);
    try { await acceptAccountSetup(token, password); setComplete(true); }
    catch { setError("This setup link may be expired or already used. Ask an administrator for a new link."); }
    finally { setSaving(false); }
  }
  if (complete) return <section className="w-full max-w-md rounded-3xl bg-[#f2f2f3] p-8"><p className="section-kicker">UMURAGE / Account setup</p><h1 className="mt-3 font-serif text-3xl text-[#17191c]">Password saved</h1><p className="mt-3 text-sm leading-6 text-[#626b70]">Your account is ready. Sign in with your official email and new password.</p><Link className="case-button case-button-primary mt-6 inline-flex" href="/login">Continue to sign in</Link></section>;
  return <section className="w-full max-w-md rounded-3xl bg-[#f2f2f3] p-8"><p className="section-kicker">UMURAGE / Account setup</p><h1 className="mt-3 font-serif text-3xl text-[#17191c]">Choose a password</h1><p className="mt-3 text-sm leading-6 text-[#626b70]">Create a password with at least 12 characters to activate your account.</p><form onSubmit={(event) => void submit(event)} className="mt-6 space-y-4"><label className="block text-xs font-semibold uppercase tracking-wide text-[#777b86]">New password<input autoComplete="new-password" required minLength={12} type="password" value={password} onChange={(event) => setPassword(event.target.value)} className="mt-2 w-full rounded-2xl bg-white px-4 py-3 text-sm normal-case tracking-normal text-[#17191c]"/></label><label className="block text-xs font-semibold uppercase tracking-wide text-[#777b86]">Confirm password<input autoComplete="new-password" required minLength={12} type="password" value={confirmation} onChange={(event) => setConfirmation(event.target.value)} className="mt-2 w-full rounded-2xl bg-white px-4 py-3 text-sm normal-case tracking-normal text-[#17191c]"/></label>{error && <p role="alert" className="text-sm text-[#8c3f37]">{error}</p>}<button disabled={saving} className="case-button case-button-primary w-full disabled:opacity-60" type="submit">{saving ? "Saving…" : "Set password"}</button></form></section>;
}

export function SetPasswordForm() {
  return <main className="grid min-h-screen place-items-center bg-white p-6"><Suspense fallback={<div className="h-64 w-full max-w-md animate-pulse rounded-3xl bg-[#f2f2f3]"/>}><SetPasswordFields/></Suspense></main>;
}
