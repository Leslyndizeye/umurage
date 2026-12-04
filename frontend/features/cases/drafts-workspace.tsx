"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { Trash2 } from "lucide-react";
import { useWorkspaceUser } from "@/components/workspace-layout";
import { deleteCase, getLegalOfficerDrafts, type LegalOfficerDraft } from "./case-api";

const filters = ["ALL", "REGISTRATION", "LEGAL_OPINION", "RETURNED"] as const;

export function DraftsWorkspace() {
  const user = useWorkspaceUser();
  const [items, setItems] = useState<LegalOfficerDraft[]>([]);
  const [filter, setFilter] = useState<(typeof filters)[number]>("ALL");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [reloadKey, setReloadKey] = useState(0);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  useEffect(() => { let alive = true; setLoading(true); setError(""); getLegalOfficerDrafts().then((rows) => { if (alive) setItems(rows); }).catch(() => { if (alive) setError("Your unfinished work could not be loaded. Check your connection and try again."); }).finally(() => { if (alive) setLoading(false); }); return () => { alive = false; }; }, [reloadKey]);
  async function archiveDraft(item: LegalOfficerDraft) {
    if (item.draft_type !== "REGISTRATION") return;
    if (!window.confirm(`Archive “${item.title.trim() || "Untitled case"}”? Its saved history and documents will be preserved.`)) return;
    setDeletingId(item.id);
    setError("");
    try {
      await deleteCase(item.id);
      setItems((current) => current.filter((entry) => entry.id !== item.id));
    } catch {
      setError("This draft could not be archived. Refresh the list and try again.");
    } finally {
      setDeletingId(null);
    }
  }
  const visible = useMemo(() => filter === "ALL" ? items : items.filter((item) => item.draft_type === filter), [filter, items]);
  if (user.role !== "ASSIGNED_STAFF") return <section className="mx-auto mt-10 max-w-xl rounded-3xl bg-[#f2f2f3] p-8"><p className="section-kicker">Legal work / Drafts</p><h2 className="mt-3 font-serif text-3xl">Drafts are for Legal Officers</h2><p className="mt-3 text-sm text-[#777b86]">This area contains unfinished registrations and assigned Legal Opinion work.</p></section>;
  return <div className="mx-auto w-full max-w-[1320px]"><header className="mb-8"><p className="section-kicker">Legal work / My work</p><h2 className="cases-title">Drafts and unfinished work</h2><p className="cases-subtitle">Continue registrations, Legal Opinions and corrections in one place.</p><p className="mt-3 max-w-3xl text-sm leading-6 text-[#626b70]">A draft is unfinished: it has no case reference and has not entered review. After you register it, it moves to <Link href="/cases" className="font-medium text-[#17191c] underline underline-offset-4">My Cases</Link> with a reference and its workflow history.</p></header>
    <div role="tablist" aria-label="Filter unfinished work" className="mb-5 flex flex-wrap gap-2">{filters.map((item) => <button type="button" role="tab" aria-selected={filter === item} key={item} onClick={() => setFilter(item)} className={`rounded-full px-4 py-2 text-sm transition-colors ${filter === item ? "bg-[#1a1614] text-white" : "bg-[#f2f2f3] text-[#626b70] hover:bg-[#e8e8e9]"}`}>{item === "ALL" ? "All work" : item === "REGISTRATION" ? "Incomplete registrations" : item === "LEGAL_OPINION" ? "Legal Opinions" : "Returned for correction"}</button>)}</div>
    {error && <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-[#f8efed] p-4 text-sm text-[#8c3f37]"><span>{error}</span><button type="button" onClick={() => setReloadKey((value) => value + 1)} className="font-medium underline underline-offset-4">Try again</button></div>}{loading && <p role="status" className="py-6 text-sm text-[#777b86]">Loading your work…</p>}
    {!loading && !error && <div className="grid gap-3">{visible.map((item) => <article key={item.id} className="flex flex-wrap items-center justify-between gap-4 rounded-2xl bg-[#f2f2f3] p-5"><div><p className="text-xs font-medium uppercase tracking-wide text-[#777b86]">{item.draft_label} · {item.reference ?? "No case reference yet"}</p><h3 className="mt-1 font-serif text-xl text-[#17191c]">{item.title.trim() || "Untitled case"}</h3><p className="mt-1 text-xs text-[#626b70]">{item.draft_type === "REGISTRATION" ? `Step ${(item.registration_step ?? 0) + 1} of 5 · Not registered` : item.has_saved_opinion ? "Saved Legal Opinion available" : "No Legal Opinion version saved yet"} · Updated {new Date(item.updated_at).toLocaleString()}</p></div><div className="flex items-center gap-2">{item.draft_type === "REGISTRATION" && <Link href={`/cases/${item.id}`} target="_blank" rel="noreferrer" className="case-button case-button-ghost">Find Related Cases</Link>}<Link href={item.href} className="case-button case-button-primary">Continue work <span aria-hidden="true">→</span></Link>{item.draft_type === "REGISTRATION" && <button type="button" disabled={deletingId === item.id} aria-label={`Archive draft ${item.title || "Untitled case"}`} title="Archive draft and preserve its history" onClick={() => void archiveDraft(item)} className="inline-flex size-10 items-center justify-center rounded-full text-[#777b86] transition hover:bg-[#f7efed] hover:text-[#913f36] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#17191c] disabled:opacity-50"><Trash2 aria-hidden="true" size={16}/></button>}</div></article>)}{!visible.length && <div className="rounded-3xl bg-[#f2f2f3] px-6 py-12 text-center"><h3 className="font-serif text-2xl text-[#17191c]">No work in this view</h3><p className="mt-2 text-sm text-[#777b86]">New registrations and assigned work will appear here when available.</p></div>}</div>}
  </div>;
}
