"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";

import type { AuthUser } from "@/features/authentication/types";
import { addVerifiedLegalSource, getCase, getCaseReviews, getOpinionVersions, getSigningSignature, searchLegalMaterialsForCase, saveOpinionVersion, saveSigningSignature, submitApprovalAction, submitOpinion, type CaseRecord, type CaseReview, type LegalOpinionSections, type LegalOpinionVersion, type RelatedLegalMaterial, type SignatureStatus } from "./case-api";
import { LegalLibrarySourcePicker } from "@/features/legal-library/source-picker";

const stages = ["ASSIGNED_STAFF", "SUPERVISOR", "DIRECTOR", "COMMISSIONER", "COMMISSIONER_GENERAL"];
const stageNames: Record<string, string> = {
  ASSIGNED_STAFF: "Legal Officer",
  SUPERVISOR: "Supervisor",
  DIRECTOR: "Director",
  COMMISSIONER: "Commissioner",
  COMMISSIONER_GENERAL: "Commissioner General",
  COMPLETED: "Completed",
};

const emptyOpinionSections: LegalOpinionSections = { legal_framework: "", legal_analysis: "", conclusion: "", recommendations: "" };
function opinionSectionsFrom(version?: LegalOpinionVersion): LegalOpinionSections {
  if (!version) return { ...emptyOpinionSections };
  if (version.sections && Object.values(version.sections).some((value) => Boolean(value?.trim()))) {
    return {
      legal_framework: version.sections.legal_framework ?? "",
      legal_analysis: version.sections.legal_analysis ?? "",
      conclusion: version.sections.conclusion ?? "",
      recommendations: version.sections.recommendations ?? "",
    };
  }
  // Keep earlier free-form opinions visible in the structured editor.
  return { ...emptyOpinionSections, legal_analysis: version.body ?? "" };
}

export function CaseWorkflowPanel({ record, user, onUpdate, view }: { record: CaseRecord; user: AuthUser; onUpdate: (record: CaseRecord) => void; view: "decision" | "history" }) {
  const router = useRouter();
  const [versions, setVersions] = useState<LegalOpinionVersion[]>([]);
  const [reviews, setReviews] = useState<CaseReview[]>([]);
  const [opinionSections, setOpinionSections] = useState<LegalOpinionSections>({ ...emptyOpinionSections });
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [showReturnDialog, setShowReturnDialog] = useState(false);
  const [returnReason, setReturnReason] = useState("");
  const [signature, setSignature] = useState<SignatureStatus | null>(null);

  useEffect(() => {
    let active = true;
    const request = view === "decision" && !["DRAFT", "REGISTERED"].includes(record.status)
      ? Promise.all([getOpinionVersions(record.id), getCaseReviews(record.id)])
      : getCaseReviews(record.id).then((nextReviews) => [[], nextReviews] as [LegalOpinionVersion[], CaseReview[]]);
    request
      .then(([nextVersions, nextReviews]) => {
        if (!active) return;
        setVersions(nextVersions);
        setReviews(nextReviews);
        setOpinionSections(opinionSectionsFrom(nextVersions.at(-1)));
      })
      .catch(() => { if (active) setError("Case workflow history could not be loaded."); });
    return () => { active = false; };
  }, [record.id, record.status, record.version, view]);

  useEffect(() => {
    if (user.role !== "COMMISSIONER_GENERAL") return;
    let active = true;
    getSigningSignature().then((value) => { if (active) setSignature(value); }).catch(() => { if (active) setError("Your signing signature could not be checked."); });
    return () => { active = false; };
  }, [user.role]);

  const latest = versions.at(-1);
  const hasOpinionContent = Object.values(opinionSections).some((value) => value.trim().length > 0);
  const conclusionReady = opinionSections.conclusion.trim().length > 0;
  const opinionChanged = JSON.stringify(opinionSections) !== JSON.stringify(opinionSectionsFrom(latest));
  const stage = record.workflow_stage;
  const canPrepare = user.role === "ASSIGNED_STAFF" && user.id === record.assigned_officer_id && stage === "ASSIGNED_STAFF" && ["ASSIGNED", "RETURNED_FOR_CORRECTION"].includes(record.status);
  const canReview = Boolean(stage && stage !== "ASSIGNED_STAFF" && stage === user.role && (stage !== "SUPERVISOR" || user.id === record.supervisor_id) && record.status === "UNDER_REVIEW");
  const latestReturn = useMemo(() => [...reviews].reverse().find((item) => item.action === "RETURN_FOR_CORRECTION"), [reviews]);

  async function run(action: () => Promise<CaseRecord>, success: string): Promise<boolean> {
    setBusy(true); setError(""); setMessage("");
    try {
      const updated = await action();
      onUpdate(updated);
      setMessage(success);
      router.refresh();
      if (updated.workflow_stage) {
        const [nextVersions, nextReviews] = await Promise.all([getOpinionVersions(updated.id), getCaseReviews(updated.id)]);
        setVersions(nextVersions); setReviews(nextReviews); setOpinionSections(opinionSectionsFrom(nextVersions.at(-1)));
      }
      return true;
    } catch (cause) {
      setError(cause instanceof Error ? cause.message.replace(/^Request failed with status \d+:?\s*/, "") : "The workflow action could not be saved. Try again.");
      return false;
    } finally { setBusy(false); }
  }

  async function returnForCorrection() {
    const reason = returnReason.trim();
    if (!reason) return;
    if (await run(() => submitApprovalAction(record.id, "RETURN_FOR_CORRECTION", reason), "Case returned to the Legal Officer for correction.")) {
      setShowReturnDialog(false);
      setReturnReason("");
    }
  }

  async function addLibrarySource(source: Parameters<typeof addVerifiedLegalSource>[1]) {
    setBusy(true); setError(""); setMessage("");
    try {
      await addVerifiedLegalSource(record.id, { ...source, description: source.description || "Selected from the central Legal Library for use in this Legal Opinion." });
      const updated = await getCase(record.id);
      onUpdate(updated);
      setMessage("Legal Library reference added to this case’s Legal Sources.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message.replace(/^Request failed with status \d+:?\s*/, "") : "The Legal Library source could not be added.");
    } finally { setBusy(false); }
  }

  async function configureSignature(file?: File) {
    if (!file) return;
    setBusy(true); setError(""); setMessage("");
    try {
      const saved = await saveSigningSignature(file);
      setSignature(saved);
      setMessage(`Signature saved for your account (version ${saved.version}). Previously signed documents are unchanged.`);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message.replace(/^Request failed with status \\d+:?\\s*/, "") : "The signature could not be saved.");
    } finally { setBusy(false); }
  }

  if (view === "history") return <section id="case-review-history" className="rounded-2xl border border-[#e7e5e1] bg-white p-5 sm:p-7" aria-labelledby="case-review-history-heading"><p className="section-kicker">Audit trail</p><h3 id="case-review-history-heading" className="mt-1 font-serif text-2xl text-[#17191c]">Review history</h3>{error && <p role="alert" className="mt-4 text-sm text-[#9b3e35]">{error}</p>}{reviews.length ? <ol className="mt-4 space-y-2">{reviews.map((review) => <li key={review.id} className="rounded-xl bg-[#f7f7f7] p-3"><p className="text-xs font-medium text-[#17191c]">{stageNames[review.stage] ?? review.stage} · {review.action.replaceAll("_", " ")} · {new Date(review.created_at).toLocaleString()}</p>{review.comment && <p className="mt-1 whitespace-pre-wrap text-sm text-[#626b70]">{review.comment}</p>}</li>)}</ol> : <p className="mt-3 text-sm text-[#777b86]">No approval actions have been recorded yet.</p>}</section>;
  if (record.record_origin === "HISTORICAL") return <section className="rounded-2xl border border-[#e7e5e1] bg-[#faf9f6] p-5 sm:p-7" aria-labelledby="historical-record-heading"><p className="section-kicker">Historical record</p><h3 id="historical-record-heading" className="mt-1 font-serif text-2xl text-[#17191c]">Prior legal matter · {record.historical_status === "RESPONSE_RECORDED" ? "response recorded" : "verification required"}</h3><p className="mt-2 text-sm leading-6 text-[#626b70]">These source documents predate UMURAGE. Their inclusion does not represent approval through UMURAGE’s five-stage workflow.</p>{record.historical_evidence?.length ? <ul className="mt-4 list-disc space-y-1 pl-5 text-sm text-[#626b70]">{record.historical_evidence.map((item, index) => <li key={index}>{item.description ?? item.status ?? "Source evidence recorded"}</li>)}</ul> : null}</section>;
  if (["DRAFT", "REGISTERED"].includes(record.status)) return <section className="rounded-2xl border border-[#e7e5e1] bg-white p-5 sm:p-7"><h3 className="font-serif text-2xl text-[#17191c]">Decision draft</h3><p className="mt-2 text-sm leading-6 text-[#626b70]">The Legal Opinion workspace becomes available after this case is assigned to a Legal Officer.</p></section>;

  return <section id="case-decision-draft" className="rounded-2xl border border-[#e7e5e1] bg-white p-5 sm:p-7" aria-labelledby="case-approval-heading">
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div><p className="section-kicker">Decision draft</p><h3 id="case-approval-heading" className="mt-1 font-serif text-2xl text-[#17191c]">Legal Opinion workspace</h3></div>
    </div>
    {latestReturn && <div className="mt-5 rounded-xl bg-[#faf6ee] p-4"><p className="text-xs font-semibold text-[#5d2a1a]">Returned for correction at {stageNames[latestReturn.stage] ?? latestReturn.stage}</p><p className="mt-1 whitespace-pre-wrap text-sm text-[#49433b]">{latestReturn.comment}</p></div>}
    {error && <p role="alert" className="mt-4 text-sm text-[#9b3e35]">{error}</p>}{message && <p role="status" className="mt-4 text-sm text-[#4d6652]">{message}</p>}

    {canPrepare && <div className="mt-6 space-y-5 border-t border-[#e7e5e1] pt-5">
      <section aria-labelledby="opinion-question-title" className="rounded-2xl border border-[#e7e5e1] bg-[#faf9f6] p-4 sm:p-5"><h4 id="opinion-question-title" className="text-xs font-semibold uppercase tracking-wide text-[#777b86]">Original Main Legal Question</h4><p className="mt-2 whitespace-pre-wrap text-sm leading-6 text-[#17191c]">{record.legal_question || "No main legal question was entered during registration."}</p></section>
      <OpinionField id="opinion-framework" label="1. Applicable Legal Framework" hint="List the laws, regulations and articles that apply to this matter." value={opinionSections.legal_framework} onChange={(value) => setOpinionSections((current) => ({ ...current, legal_framework: value }))} />
      <OpinionField id="opinion-analysis" label="2. Legal Analysis" hint="Explain how the law applies to the facts of this case." value={opinionSections.legal_analysis} onChange={(value) => setOpinionSections((current) => ({ ...current, legal_analysis: value }))} />
      <OpinionField id="opinion-conclusion" label="3. Legal Conclusion and Answer" hint="Answer the original question directly. This section is required before you can submit to the Supervisor." value={opinionSections.conclusion} onChange={(value) => setOpinionSections((current) => ({ ...current, conclusion: value }))} required />
      <OpinionField id="opinion-recommendations" label="4. Recommendations" hint="State the action you recommend RRA should take." value={opinionSections.recommendations} onChange={(value) => setOpinionSections((current) => ({ ...current, recommendations: value }))} />
      <section className="rounded-2xl border border-[#e7e5e1] bg-[#fbfaf7] p-4 sm:p-5" aria-labelledby="opinion-references-title"><h4 id="opinion-references-title" className="text-sm font-semibold text-[#1E2428]">5. Supporting Legal References</h4><p className="mt-1 text-xs leading-5 text-[#626b70]">Search the Legal Library and add the laws or articles that support this opinion.</p>{record.legal_sources.length ? <ul className="mt-3 divide-y divide-[#e7e5e1] rounded-xl border border-[#e7e5e1] bg-white">{record.legal_sources.map((source, index) => <li key={source.id ?? index} className="p-3"><p className="text-sm font-medium text-[#1E2428]">{source.law_or_regulation}{source.article ? ` · ${source.article}` : ""}</p>{(source.description || source.notes) && <p className="mt-1 whitespace-pre-wrap text-xs leading-5 text-[#626b70]">{source.description || source.notes}</p>}</li>)}</ul> : <p className="mt-3 rounded-xl bg-white p-3 text-xs text-[#777b86]">No legal references have been added to this case yet.</p>}<LegalLibrarySourcePicker onSelect={(source) => void addLibrarySource(source)}/></section>
      <p className="text-xs text-[#777b86]">Saving creates a new version. Earlier submitted versions and review history are retained.</p>
      <div className="flex flex-wrap gap-3"><button type="button" disabled={busy || !hasOpinionContent} onClick={() => void run(async () => { await saveOpinionVersion(record.id, opinionSections); return record; }, "Opinion version saved.")} className="case-button case-button-ghost disabled:opacity-50">Save version</button><button type="button" disabled={busy || !conclusionReady} onClick={() => void run(async () => { if (!latest || opinionChanged) await saveOpinionVersion(record.id, opinionSections); return submitOpinion(record.id); }, "Legal Opinion submitted to the Supervisor.")} className="case-button case-button-primary disabled:opacity-50">Submit to Supervisor</button></div>
    </div>}

    {canReview && <div className="mt-6 border-t border-[#e7e5e1] pt-5"><h4 className="text-sm font-semibold text-[#17191c]">Your review: {stageNames[stage ?? ""]}</h4>{stage === "COMMISSIONER_GENERAL" ? <><p className="mt-2 text-sm leading-6 text-[#626b70]">Review the complete case and Legal Opinion above before signing. UMURAGE will keep a fixed copy of this opinion version with your signature and record its version and file hash.</p><div className="mt-4 rounded-xl bg-[#f7f7f7] p-4"><p className="text-sm font-medium text-[#17191c]">Saved signature: {signature?.configured ? `Available · version ${signature.version}` : "Not configured"}</p><p className="mt-1 text-xs text-[#626b70]">Only your Commissioner General account can save or apply this signature.</p><label className="mt-3 inline-flex cursor-pointer items-center rounded-full border border-[#c8c8c8] px-4 py-2 text-sm text-[#30363a] hover:bg-white">{signature?.configured ? "Change Signature" : "Save Signature"}<input className="sr-only" type="file" accept="image/png,image/jpeg" disabled={busy} onChange={(event) => { void configureSignature(event.currentTarget.files?.[0]); event.currentTarget.value = ""; }}/></label></div></> : <><label htmlFor="review-comment" className="mt-4 block text-xs font-semibold uppercase tracking-wide text-[#777b86]">Review note (optional)</label><textarea id="review-comment" className="mt-2 min-h-24 w-full rounded-2xl bg-[#f2f2f3] p-4 text-sm text-[#17191c] outline-none focus:ring-2 focus:ring-[#777b86]/30" value={comment} onChange={(event) => setComment(event.target.value)} placeholder="Add context for the next reviewer."/></>}<div className="mt-4 flex flex-wrap gap-3"><button type="button" disabled={busy} onClick={() => { setError(""); setShowReturnDialog(true); }} className="case-button case-button-ghost disabled:opacity-50">Return for correction</button>{stage === "COMMISSIONER_GENERAL" ? <button type="button" disabled={busy || !signature?.configured} onClick={() => void run(() => submitApprovalAction(record.id, "SIGN"), "Document signed and case completed.")} className="case-button case-button-primary disabled:opacity-50">Sign the Document</button> : <button type="button" disabled={busy} onClick={() => void run(() => submitApprovalAction(record.id, "APPROVE", comment), `Approved and forwarded to ${stageNames[stages[stages.indexOf(stage ?? "") + 1]]}.`)} className="case-button case-button-primary disabled:opacity-50">Approve and forward</button>}</div></div>}

    {showReturnDialog && <div className="fixed inset-0 z-50 grid place-items-center bg-black/40 p-4" onKeyDown={(event) => { if (event.key === "Escape" && !busy) setShowReturnDialog(false); }}><section role="dialog" aria-modal="true" aria-labelledby="return-correction-title" className="w-full max-w-lg rounded-2xl bg-white p-6 shadow-xl"><form onSubmit={(event) => { event.preventDefault(); void returnForCorrection(); }}><h4 id="return-correction-title" className="font-serif text-xl text-[#17191c]">Return for correction</h4><p className="mt-2 text-sm leading-6 text-[#626b70]">Provide the reason and any corrections required. This note will be recorded in the review history.</p><label htmlFor="return-correction-reason" className="mt-4 block text-xs font-semibold uppercase tracking-wide text-[#777b86]">Reason <span aria-hidden="true">*</span></label><textarea id="return-correction-reason" required autoFocus className="mt-2 min-h-32 w-full rounded-xl bg-[#f2f2f3] p-4 text-sm text-[#17191c] outline-none focus:ring-2 focus:ring-[#777b86]/30" value={returnReason} onChange={(event) => setReturnReason(event.target.value)} placeholder="Explain what needs to be corrected."/><div className="mt-4 flex justify-end gap-3"><button type="button" disabled={busy} onClick={() => { setShowReturnDialog(false); setReturnReason(""); }} className="case-button case-button-ghost">Cancel</button><button type="submit" disabled={busy || !returnReason.trim()} className="case-button case-button-primary disabled:opacity-50">{busy ? "Returning…" : "Confirm return"}</button></div></form></section></div>}

    {latest && <div className="mt-6 border-t border-[#e7e5e1] pt-5"><h4 className="text-sm font-semibold text-[#17191c]">Legal Opinion versions</h4><ol className="mt-2 space-y-2">{versions.map((version) => <li key={version.id} className="rounded-xl bg-[#f7f7f7] p-3"><p className="text-xs font-medium text-[#17191c]">Version {version.version_number} · {new Date(version.created_at).toLocaleString()}</p><p className="mt-1 whitespace-pre-wrap text-sm text-[#555d62]">{version.body}</p></li>)}</ol></div>}
  </section>;
}

function OpinionField({ id, label, hint, value, onChange, required = false }: { id: string; label: string; hint: string; value: string; onChange: (value: string) => void; required?: boolean }) {
  return <section className="rounded-2xl border border-[#e7e5e1] p-4 sm:p-5"><label htmlFor={id} className="text-sm font-semibold text-[#1E2428]">{label}{required && <span className="ml-1 text-[#913f36]" aria-label="required">*</span>}</label><p id={`${id}-hint`} className="mt-1 text-xs leading-5 text-[#626b70]">{hint}</p><textarea id={id} aria-describedby={`${id}-hint`} aria-required={required} value={value} onChange={(event) => onChange(event.target.value)} className="mt-3 min-h-32 w-full rounded-xl border border-[#e7e5e1] bg-[#fafafa] p-3 text-sm leading-6 text-[#17191c] outline-none focus:border-[#b8b6b0] focus:bg-white focus:ring-2 focus:ring-[#1E2428]/10" /></section>;
}

export function RelatedLegalMaterials({ id, record }: { id?: string; record: CaseRecord; canLink?: boolean }) {
  const [legalMaterials, setLegalMaterials] = useState<RelatedLegalMaterial[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [searched, setSearched] = useState(false);
  async function search() {
    setLoading(true); setError("");
    try { setLegalMaterials(await searchLegalMaterialsForCase(record.id)); setSearched(true); }
    catch (cause) { setError(cause instanceof Error ? cause.message.replace(/^Request failed with status \d+:?\s*/, "") : "Legal materials could not be searched."); }
    finally { setLoading(false); }
  }
  return <section id={id === "case-similar-cases" ? "case-legal-research-results" : id ?? "case-legal-research-results"} className="mt-6 scroll-mt-24 rounded-2xl border border-[#e7e5e1] bg-white p-5 sm:p-7" aria-labelledby="legal-material-search-title"><div className="flex flex-wrap items-start justify-between gap-4"><div><p className="section-kicker">Legal research</p><h3 id="legal-material-search-title" className="mt-1 font-serif text-2xl text-[#17191c]">Search the Legal Library</h3><p className="mt-1 max-w-2xl text-sm leading-6 text-[#626b70]">Find published legal articles relevant to this case. Adding a result records a reference; it does not copy a PDF into this case.</p></div><button type="button" className="case-button case-button-primary shrink-0" disabled={loading} onClick={() => void search()}>{loading ? "Searching…" : searched ? "Search again" : "Search Legal Library"}</button></div>
    {error && <p role="alert" className="mt-3 text-sm text-[#8c3f37]">{error}</p>}
    {searched && (legalMaterials.length ? <ol className="mt-5 space-y-3" aria-label="Legal Library search results">{legalMaterials.map((article) => <li key={article.article_id} className="rounded-2xl bg-[#f2f2f3] p-4"><p className="text-xs font-medium uppercase tracking-wide text-[#777b86]">{article.instrument_number ?? "Reference not recorded"} · Article {article.article_number} · Recorded status: {article.legal_status.replaceAll("_", " ")}</p><h4 className="mt-1 text-sm font-semibold text-[#17191c]">{article.document_title}{article.heading ? ` — ${article.heading}` : ""}</h4><p className="mt-2 whitespace-pre-wrap text-sm leading-6 text-[#626b70]">{article.excerpt}</p><p className="mt-2 text-xs text-[#777b86]">This article matched the words in the case details. Check the law and its status before relying on it.</p><Link className="mt-2 inline-block text-sm font-medium underline underline-offset-4" href={`/legal-library/${article.document_id}?article=${encodeURIComponent(article.article_id)}`}>Open this article</Link></li>)}</ol> : <p className="mt-5 rounded-xl bg-[#f2f2f3] p-4 text-sm text-[#626b70]">No published, verified legal articles matched this case.</p>)}
  </section>;
}
