"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import type { KeyboardEvent, ReactNode } from "react";

import { CheckCircle2, ChevronDown, ChevronRight, CircleAlert, CircleCheck, Download, Info, LoaderCircle, Paperclip, Scale, Search, Tags, Trash2, X } from "lucide-react";
import { z } from "zod";
import { SessionExpiredError } from "@/lib/api";
import { Combobox } from "@/components/ui/combobox";
import { CaseWorkflowPanel, RelatedLegalMaterials as RelatedCaseResearch } from "./case-workflow-panel";
import { clearCaseRecovery, readCaseRecovery, saveCaseRecovery, type CaseRecoverySnapshot } from "./draft-recovery";
import { useWorkspaceUser } from "@/components/workspace-layout";
import { addCaseDocumentLink, addVerifiedLegalSource, assignCase, createCase, deleteAdminCase, deleteCase, deleteDocument, downloadDocument, emptyCase, getAssignees, getCase, getCases, getCatalogues, getDocumentBlob, removeCaseDocumentLink, retryDocumentExtraction, submitCase, updateCase, updateCaseDocumentLink, uploadDocuments, type Assignee, type CaseDocument, type CaseParty, type CaseRecord, type CaseValues, type Catalogues, type LegalSource } from "./case-api";
import { WorkflowProgress } from "./workflow-progress";

const requiredCase = z.object({ title: z.string().trim().min(3, "Enter a case title.").max(240, "Keep the case title to 240 characters or fewer."), description: z.string().trim().min(10, "Please enter at least 10 characters."), legal_question: z.string().trim().min(10, "Please enter at least 10 characters.") });
const steps = ["Case information", "Who sent this request?", "What exactly do you want the Legal Department to do for you?", "Tell us about the matter", "Who will handle this case?"];

const stepIcons = [Info, Tags, Scale, Paperclip, CircleCheck];
const caseRoles = ["ASSIGNED_STAFF", "SUPERVISOR", "DIRECTOR", "COMMISSIONER", "COMMISSIONER_GENERAL"];
type CaseTab = "details" | "documents" | "research" | "decision" | "history";
const caseTabs: { id: CaseTab; label: string; hash: string }[] = [
  { id: "details", label: "Case details", hash: "case-details" },
  { id: "documents", label: "Documents", hash: "case-documents" },
  { id: "research", label: "Legal research", hash: "case-legal-research" },
  { id: "decision", label: "Decision draft", hash: "case-decision-draft" },
  { id: "history", label: "Review history", hash: "case-review-history" },
];
const field = "mt-2 min-h-12 w-full rounded-2xl border border-transparent bg-[#f2f2f3] px-4 py-3 text-[14px] text-[#17191c] outline-none transition-all duration-200 placeholder:text-[#a3a6af] focus:border-[#d9d9dc] focus:bg-white focus:ring-0";
const label = "block text-[11px] font-semibold uppercase tracking-[.11em] text-[#777b86]";
function domainName(value: string) { try { return new URL(value).hostname; } catch { return value; } }

function getCaseFieldError(values: CaseValues, key: string): string | undefined {
  const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
  const telephonePattern = /^\+?[0-9][0-9\s().-]{5,24}$/;
  if (key === "title") { const result = requiredCase.shape.title.safeParse(values.title); return result.success ? undefined : result.error.issues[0]?.message; }
  if (key === "background_facts") { const result = requiredCase.shape.description.safeParse(values.background_facts || values.description); return result.success ? undefined : result.error.issues[0]?.message; }
  if (key === "legal_question") { const result = requiredCase.shape.legal_question.safeParse(values.legal_question); return result.success ? undefined : result.error.issues[0]?.message; }
  if (key === "received_date" && !values.received_date) return "Select the date Legal received this request.";
  if (key === "received_channel" && !values.received_channel) return "Select how the request arrived.";
  if (key === "request_type_code" && !values.request_type_code) return "Select one main type of legal help.";
  if (key === "assigned_officer_id" && !values.assigned_officer_id) return "Select a Legal Officer to handle this case.";
  if (key === "supervisor_id" && !values.supervisor_id) return "Select a Supervising Officer for this case.";
  if (key === "requester_contact" && values.source === "INTERNAL" && !values.requesting_officer_email.trim() && !values.requesting_officer_telephone.trim() && !values.officer_contact.trim()) return "Enter an email address or telephone number for the requesting officer.";
  if (key === "requester_contact" && values.source === "EXTERNAL" && values.submitter_type === "ORGANISATION" && !values.contact_person.trim()) return "Enter the organisation's contact person.";
  if (key === "requester_contact" && values.source === "EXTERNAL" && !values.email.trim() && !values.telephone.trim()) return "Enter an email address or telephone number for this requester.";
  if (key === "submitter_name" && values.source === "EXTERNAL" && !values.submitter_name.trim()) return "Enter the name of the person or organisation that sent this request.";
  if (key === "submitter_type" && values.source === "EXTERNAL" && !values.submitter_type) return "Select whether the requester is an individual or organisation.";
  if (key === "submitter_name" && values.submitter_name.length > 240) return "Use 240 characters or fewer.";
  if (key === "requesting_department_id" && values.source === "INTERNAL" && !values.requesting_department_id) return "Select a requesting department.";
  if (key === "requesting_officer" && values.source === "INTERNAL" && !values.requesting_officer.trim()) return "Enter the requesting officer's name.";
  if (key === "requesting_officer_email" && values.requesting_officer_email && !emailPattern.test(values.requesting_officer_email.trim())) return "Enter a valid email address.";
  if (key === "requesting_officer_telephone" && values.requesting_officer_telephone && !telephonePattern.test(values.requesting_officer_telephone.trim())) return "Enter a valid telephone number.";
  if (key === "email" && values.email && !emailPattern.test(values.email.trim())) return "Enter a valid email address.";
  if (key === "telephone" && values.telephone && !telephonePattern.test(values.telephone.trim())) return "Enter a valid telephone number.";
  if (key === "officer_contact" && values.officer_contact && !emailPattern.test(values.officer_contact.trim()) && !telephonePattern.test(values.officer_contact.trim())) return "Enter a valid official email address or telephone number.";
  if (key === "legal_work_category_code" && !values.legal_work_category_code) return "Select a legal work category.";
  if (key === "request_type_code" && !values.request_type_code) return "Select a specific request type.";
  if (key === "other_request_explanation" && values.legal_work_category_code === "OTHER" && !values.other_request_explanation.trim()) return "Explain the other legal matter.";
  if (key === "tax_regime_code" && values.tax_related && !values.tax_regime_code) return "Select a tax regime.";
  if (key === "tax_type_codes" && values.tax_related && !values.tax_type_codes.length) return "Select at least one tax type.";
  const partyMatch = key.match(/^affected_parties\.(\d+)\.(name|contact_email|contact_telephone)$/);
  if (partyMatch) {
    const party = values.affected_parties[Number(partyMatch[1])];
    if (!party) return undefined;
    if (partyMatch[2] === "name" && !party.name.trim()) return "Enter the affected party's full name.";
    if (partyMatch[2] === "name" && party.name.length > 240) return "Use 240 characters or fewer.";
    if (partyMatch[2] === "contact_email" && party.contact_email && !emailPattern.test(party.contact_email.trim())) return "Enter a valid email address.";
    if (partyMatch[2] === "contact_telephone" && party.contact_telephone && !telephonePattern.test(party.contact_telephone.trim())) return "Enter a valid telephone number.";
  }
  const correspondenceMatch = key.match(/^correspondence\.(\d+)\.(correspondence_date|sender|recipient|subject)$/);
  if (correspondenceMatch) {
    const item = values.correspondence[Number(correspondenceMatch[1])];
    const field = correspondenceMatch[2] as "correspondence_date" | "sender" | "recipient" | "subject";
    if (item && !String(item[field] ?? "").trim()) return field === "correspondence_date" ? "Select a correspondence date." : `Enter the ${field}.`;
  }
  return undefined;
}

function FieldError({ id, message }: { id: string; message?: string }) {
  if (!message) return null;
  return <p id={id} role="alert" className="mt-1.5 flex items-start gap-1.5 text-[11px] leading-4 text-[#913f36]"><CircleAlert aria-hidden="true" size={13} className="mt-0.5 shrink-0"/><span>{message}</span></p>;
}

function ActionLabel({ busy, busyText, children }: { busy: boolean; busyText: string; children: ReactNode }) {
  return <span className="inline-flex items-center justify-center gap-2">{busy && <LoaderCircle aria-hidden="true" size={15} className="animate-spin"/>}{busy ? busyText : children}</span>;
}

function caseFieldLabel(key: string): string {
  if (key.startsWith("affected_parties.")) return `Affected party ${Number(key.split(".")[1]) + 1} ${key.split(".")[2].replaceAll("_", " ")}`;
  if (key.startsWith("correspondence.")) return `Correspondence ${Number(key.split(".")[1]) + 1} ${key.split(".")[2].replaceAll("_", " ")}`;
  return ({ received_date: "Date received", received_channel: "How the request arrived", requester_contact: "Requester contact details", submitter_type: "Requester type", submitter_name: "Requester name", title: "Case title", background_facts: "Background and facts", legal_question: "Main legal question", requesting_department_id: "Requesting department", requesting_officer: "Requesting officer", officer_contact: "Officer contact", requesting_officer_email: "Officer email", requesting_officer_telephone: "Officer telephone", legal_work_category_code: "Legal work category", request_type_code: "Main type of help", other_request_explanation: "Other legal matter", tax_regime_code: "Tax regime", tax_type_codes: "Tax types", assigned_officer_id: "Legal Officer", supervisor_id: "Supervising Officer" } as Record<string, string>)[key] ?? key;
}

function FieldErrorSummary({ errors, visible, onSelect }: { errors: Record<string, string>; visible: boolean; onSelect: (key: string) => void }) {
  const entries = Object.entries(errors);
  if (!visible || entries.length < 2) return null;
  return <section role="alert" aria-labelledby="case-error-summary-title" className="mb-4 rounded-xl border border-[#ead2ce] bg-[#fcf5f3] px-4 py-3 text-[#743b34]"><h4 id="case-error-summary-title" className="text-[12px] font-semibold">Please check these fields</h4><ul className="mt-1.5 list-inside list-disc space-y-1 text-[11px]">{entries.map(([key, message]) => <li key={key}><a className="underline underline-offset-2 hover:text-[#4f2824]" href={`#case-field-${key}`} onClick={(event) => { event.preventDefault(); onSelect(key); }}>{caseFieldLabel(key)}: {message}</a></li>)}</ul></section>;
}

function requestError(error: unknown, fallback: string): string | null {
  if (error instanceof SessionExpiredError) return null;
  if (!(error instanceof Error)) return fallback;
  if (/Request failed with status 5\d\d/i.test(error.message)) return "The case service encountered a problem. Your information is still on this page; try saving again shortly.";
  if (/Request failed with status 422/i.test(error.message)) return "The server could not validate one or more saved fields.";
  if (/Request failed with status 4\d\d/i.test(error.message)) return "Some case information could not be accepted. Review the highlighted fields and try again.";
  return error.message;
}

function catalogueLoadError(error: unknown): string {
  if (error instanceof TypeError) return "The case service could not be reached. Check that the backend is running, then try again.";
  if (error instanceof Error && /status 503/i.test(error.message)) return "The case catalogue database setup is incomplete. An administrator must apply the pending catalogue migration.";
  if (error instanceof Error && /status 500/i.test(error.message)) return "The server could not read the case catalogue. The database may need its pending catalogue setup; contact your administrator.";
  return "Case options could not be loaded. Please try again.";
}

export function CaseWorkspace({ mode, caseId }: { mode: "list" | "new" | "detail" | "edit"; caseId?: string }) {
  const router = useRouter();
  const user = useWorkspaceUser();
  const caseListTitle = user.role === "ADMIN" ? "All Cases" : "My Cases";
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [records, setRecords] = useState<CaseRecord[]>([]);
  const [record, setRecord] = useState<CaseRecord | null>(null);
  const recordRef = useRef<CaseRecord | null>(null);
  const [catalogues, setCatalogues] = useState<Catalogues | null>(null);
  const [cataloguesLoading, setCataloguesLoading] = useState(true);
  const [cataloguesError, setCataloguesError] = useState("");
  const [assignees, setAssignees] = useState<Assignee[]>([]);
  const [assigneesLoading, setAssigneesLoading] = useState(false);
  const [query, setQuery] = useState("");
  const [sourceFilter, setSourceFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [scopeFilter, setScopeFilter] = useState("");
  const [activeCaseTab, setActiveCaseTab] = useState<CaseTab>("details");
  const [previewDocument, setPreviewDocument] = useState<CaseDocument | null>(null);
  const [previewUrl, setPreviewUrl] = useState("");
  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewError, setPreviewError] = useState("");
  const [step, setStep] = useState(0);
  const [values, setValues] = useState<CaseValues>(emptyCase);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [showErrorSummary, setShowErrorSummary] = useState(false);
  const focusTargetRef = useRef<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [busyAction, setBusyAction] = useState<"continue" | "draft" | "register" | "upload" | "link" | "assignment" | "source" | null>(null);
  const [notice, setNotice] = useState("");
  const [listNotice, setListNotice] = useState("");
  const [deletingCaseId, setDeletingCaseId] = useState<string | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<CaseRecord | null>(null);
  const [saveStatus, setSaveStatus] = useState<"idle" | "saving" | "saved" | "failed">("idle");
  const [saveError, setSaveError] = useState("");
  const [savedAt, setSavedAt] = useState<Date | null>(null);
  const draftDirtyRef = useRef(false);
  const draftChangeVersion = useRef(0);
  const draftSaveQueue = useRef<Promise<unknown>>(Promise.resolve());
  const draftSaveTimer = useRef<number | null>(null);
  const [officer, setOfficer] = useState("");
  const [supervisor, setSupervisor] = useState("");
  const [fileDescription, setFileDescription] = useState("");
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [fileError, setFileError] = useState("");
  const [fileCategory, setFileCategory] = useState("OTHER");
  const [fileDate, setFileDate] = useState("");
  const [fileSource, setFileSource] = useState("");
  const [linkUrl, setLinkUrl] = useState("");
  const [linkError, setLinkError] = useState("");
  const [taxTypeSearch, setTaxTypeSearch] = useState("");
  const [verifiedSource, setVerifiedSource] = useState<LegalSource>({ law_or_regulation: "", reference_type: "LEGISLATION", article: "", description: "", notes: "", manually_added: true });
  const latestValuesRef = useRef(values);
  const latestStepRef = useRef(step);
  const [recoveryConflict, setRecoveryConflict] = useState<CaseRecoverySnapshot | null>(null);
  const recoveryHandledRef = useRef(false);
  latestValuesRef.current = values;
  latestStepRef.current = step;

  useEffect(() => () => { if (previewUrl) URL.revokeObjectURL(previewUrl); }, [previewUrl]);

  useEffect(() => {
    function syncTabFromHash() {
      const tab = caseTabs.find((item) => item.hash === window.location.hash.slice(1));
      setActiveCaseTab(tab?.id ?? "details");
    }
    syncTabFromHash();
    window.addEventListener("popstate", syncTabFromHash);
    window.addEventListener("hashchange", syncTabFromHash);
    return () => {
      window.removeEventListener("popstate", syncTabFromHash);
      window.removeEventListener("hashchange", syncTabFromHash);
    };
  }, []);

  useEffect(() => {
    if (mode !== "new" && mode !== "edit") return;
    const checkpoint = () => {
      if (!draftDirtyRef.current) return;
      const currentRecord = recordRef.current;
      saveCaseRecovery({
        ownerId: user.id,
        caseId: currentRecord?.id ?? caseId ?? null,
        baseVersion: currentRecord?.version ?? null,
        step: latestStepRef.current,
        savedAt: new Date().toISOString(),
        values: latestValuesRef.current,
      });
    };
    window.addEventListener("umurage:session-expiring", checkpoint);
    return () => window.removeEventListener("umurage:session-expiring", checkpoint);
  }, [mode, caseId, user.id]);

  useEffect(() => {
    let active = true;
    setCataloguesLoading(true);
    getCatalogues().then((data) => { if (active) { setCatalogues(data); setCataloguesError(""); } }).catch((e) => { if (active && !(e instanceof SessionExpiredError)) setCataloguesError(catalogueLoadError(e)); }).finally(() => { if (active) setCataloguesLoading(false); });
    if (mode === "list") {
      const params = new URLSearchParams(window.location.search);
      const initialQuery = params.get("q") ?? "";
      const initialSource = params.get("source") ?? "";
      const initialStatus = params.get("status") ?? params.get("state") ?? "";
      const initialScope = params.get("scope") ?? "";
      setQuery(initialQuery); setSourceFilter(initialSource); setStatusFilter(initialStatus); setScopeFilter(initialScope);
      getCases(initialQuery, initialSource, initialStatus, initialScope).then((data) => { if (active) setRecords(data); }).catch((e) => { if (active) { const message = requestError(e, "Unable to load cases"); if (message) setError(message); } }).finally(() => { if (active) setLoading(false); });
    }
    else if (mode === "new") setLoading(false);
    else if ((mode === "detail" || mode === "edit") && caseId) getCase(caseId).then((data) => { if (!active) return; recordRef.current = data; setRecord(data); setValues(toValues(data)); setStep(data.registration_step ?? 0); setLoading(false); }).catch((e) => { if (active) { const message = requestError(e, "Unable to load this case"); if (message) setError(message); setLoading(false); } });
    else setLoading(false);
    if (mode === "detail" || ((mode === "new" || mode === "edit") && ["ASSIGNED_STAFF", "SUPERVISOR", "DIRECTOR", "COMMISSIONER", "COMMISSIONER_GENERAL"].includes(user.role))) {
      setAssigneesLoading(true);
      getAssignees().then((data) => { if (active) setAssignees(data); }).catch(() => undefined).finally(() => { if (active) setAssigneesLoading(false); });
    }
    return () => { active = false; };
  }, [mode, caseId, router, user.id, user.role]);

  useEffect(() => {
    if (loading || recoveryHandledRef.current || (mode !== "new" && mode !== "edit")) return;
    if (new URLSearchParams(window.location.search).get("recover") !== "1") return;
    const snapshot = readCaseRecovery();
    if (!snapshot || snapshot.ownerId !== user.id) return;
    if ((mode === "new" && snapshot.caseId) || (mode === "edit" && snapshot.caseId !== caseId)) return;
    recoveryHandledRef.current = true;
    setValues(normalizeValues(snapshot.values));
    setStep(snapshot.step);
    draftDirtyRef.current = false;
    if (mode === "new") {
      setSubmitting(true);
      void createCase(snapshot.values, snapshot.step).then((saved) => {
        recordRef.current = saved;
        setRecord(saved);
        clearCaseRecovery();
        router.replace(`/cases/${saved.id}/edit`);

      }).catch((cause: unknown) => {
        }).finally(() => setSubmitting(false));
      return;
    }
    const current = recordRef.current;
    if (!current) return;
    if (snapshot.baseVersion === current.version) {
      setSubmitting(true);
      void updateCase(current.id, snapshot.values, snapshot.step, current.version).then((saved) => {
        recordRef.current = saved;
        setRecord(saved);
        clearCaseRecovery();

      }).catch(async (cause: unknown) => {
        if (cause instanceof Error && /status 409/.test(cause.message)) {
          try { const latest = await getCase(current.id); recordRef.current = latest; setRecord(latest); }
          catch (refreshError) { if (refreshError instanceof SessionExpiredError) return; }
          setRecoveryConflict(snapshot);
        }
      }).finally(() => setSubmitting(false));
    } else {
      setRecoveryConflict(snapshot);
    }
  }, [loading, mode, caseId, user.id]);

  useEffect(() => {
    const target = focusTargetRef.current;
    if (!target) return;
    focusTargetRef.current = null;
    const element = document.getElementById(`case-field-${target}`);
    element?.scrollIntoView({ behavior: "smooth", block: "center" });
    element?.focus({ preventScroll: true });
  }, [step]);

  const canAssign = useMemo(() => Boolean(user && ["SUPERVISOR", "DIRECTOR", "COMMISSIONER", "COMMISSIONER_GENERAL"].includes(user.role)), [user]);
  const canSelectInitialAssignments = user.role === "ASSIGNED_STAFF" && (mode === "new" || mode === "edit");
  function selectCaseTab(tab: CaseTab) {
    setActiveCaseTab(tab);
    const item = caseTabs.find((candidate) => candidate.id === tab);
    if (item) window.history.pushState(null, "", `#${item.hash}`);
  }
  function handleCaseTabKeyDown(event: KeyboardEvent<HTMLButtonElement>, current: CaseTab) {
    const currentIndex = caseTabs.findIndex((tab) => tab.id === current);
    let nextIndex: number | undefined;
    if (event.key === "ArrowRight") nextIndex = (currentIndex + 1) % caseTabs.length;
    if (event.key === "ArrowLeft") nextIndex = (currentIndex - 1 + caseTabs.length) % caseTabs.length;
    if (event.key === "Home") nextIndex = 0;
    if (event.key === "End") nextIndex = caseTabs.length - 1;
    if (nextIndex === undefined) return;
    event.preventDefault();
    const next = caseTabs[nextIndex];
    selectCaseTab(next.id);
    document.getElementById(`${next.id}-tab`)?.focus();
  }
  async function reloadCatalogues() {
    setCataloguesLoading(true);
    setCataloguesError("");
    try { setCatalogues(await getCatalogues()); }
    catch (e) {
      if (e instanceof SessionExpiredError) return;
      setCataloguesError(catalogueLoadError(e));
    } finally { setCataloguesLoading(false); }
  }
  function set<K extends keyof CaseValues>(key: K, value: CaseValues[K]) {
    draftDirtyRef.current = true;
    draftChangeVersion.current += 1;
    const nextValues = { ...values, [key]: value };
    setValues((previous) => ({ ...previous, [key]: value }));
    setFieldErrors((previous) => {
      const name = String(key);
      const prefix = name === "affected_parties" ? "affected_parties." : name === "correspondence" ? "correspondence." : null;
      const dependent = ["source", "tax_related", "legal_work_category_code", "requesting_officer_email", "requesting_officer_telephone", "officer_contact", "email", "telephone", "contact_person", "submitter_type"].includes(name);
      const keys = dependent ? Object.keys(previous) : prefix ? Object.keys(previous).filter((item) => item.startsWith(prefix)) : name in previous ? [name] : [];
      if (!keys.length) return previous;
      const next = { ...previous };
      for (const fieldName of keys) {
        const message = getCaseFieldError(nextValues, fieldName);
        if (message) next[fieldName] = message;
        else delete next[fieldName];
      }
      return next;
    });
  }
  function validateField(key: string) {
    const message = getCaseFieldError(values, key);
    setFieldErrors((previous) => {
      const next = { ...previous };
      if (message) next[key] = message;
      else delete next[key];
      return next;
    });
    return message;
  }
  function fieldsForStep(targetStep: number): string[] {
    if (targetStep === 0) return ["received_date", "received_channel"];
    if (targetStep === 1) return values.source === "INTERNAL"
      ? [...(catalogues?.departments.length ? ["requesting_department_id"] : []), "requesting_officer", "requesting_officer_email", "requesting_officer_telephone", "requester_contact"]
      : ["submitter_type", "submitter_name", "email", "telephone", "requester_contact"];
    if (targetStep === 2) return ["request_type_code", "other_request_explanation"];
    if (targetStep === 3) return ["title", "background_facts", "legal_question", ...values.affected_parties.flatMap((_, index) => ["affected_parties." + index + ".name", "affected_parties." + index + ".contact_email", "affected_parties." + index + ".contact_telephone"]), ...values.correspondence.flatMap((_, index) => ["correspondence." + index + ".correspondence_date", "correspondence." + index + ".sender", "correspondence." + index + ".recipient", "correspondence." + index + ".subject"] )];
    if (targetStep === 4) return ["assigned_officer_id", "supervisor_id"];
    return [];
  }
  function validateStepFields(targetStep: number, focusFirst = true) {
    if (targetStep === 4 && !canAssign && !canSelectInitialAssignments) {
      setError("This step is available to the Legal Officer registering the case.");
      return false;
    }
    const keys = fieldsForStep(targetStep);
    const nextErrors: Record<string, string> = {};
    for (const key of keys) {
      const message = getCaseFieldError(values, key);
      if (message) nextErrors[key] = message;
    }
    setFieldErrors((previous) => {
      const untouched = Object.fromEntries(Object.entries(previous).filter(([key]) => !keys.includes(key)));
      return { ...untouched, ...nextErrors };
    });
    setShowErrorSummary(Object.keys(nextErrors).length > 1);
    const firstInvalid = Object.keys(nextErrors)[0];
    if (firstInvalid && focusFirst) {
      focusTargetRef.current = firstInvalid;
      requestAnimationFrame(() => {
        const target = firstInvalid === "requester_contact"
          ? document.getElementById(values.source === "INTERNAL" ? "case-field-requesting_officer_email" : "case-field-email")
          : document.getElementById("case-field-" + firstInvalid);
        target?.scrollIntoView({ behavior: "smooth", block: "center" });
        target?.focus({ preventScroll: true });
      });
    }
    return Object.keys(nextErrors).length === 0;
  }
  function validateAllSteps() {
    for (const targetStep of [0, 1, 2, 3, 4]) {
      if (!validateStepFields(targetStep, false)) {
        const firstInvalid = fieldsForStep(targetStep).find((key) => getCaseFieldError(values, key)) ?? null;
        focusTargetRef.current = firstInvalid;
        setStep(targetStep);
        setShowErrorSummary(true);
        requestAnimationFrame(() => {
          const target = firstInvalid === "requester_contact"
            ? document.getElementById(values.source === "INTERNAL" ? "case-field-requesting_officer_email" : "case-field-email")
            : firstInvalid ? document.getElementById("case-field-" + firstInvalid) : null;
          target?.scrollIntoView({ behavior: "smooth", block: "center" });
          target?.focus({ preventScroll: true });
        });
        return false;
      }
    }
    return true;
  }
  function navigateToField(key: string) {
    const targetStep = ["received_date", "received_channel"].includes(key) ? 0
      : ["submitter_type", "submitter_name", "requesting_department_id", "requesting_officer", "requesting_officer_position", "requesting_officer_email", "requesting_officer_telephone", "officer_contact", "requester_contact", "email", "telephone"].includes(key) ? 1
        : ["request_type_code", "other_request_explanation"].includes(key) ? 2
          : key.startsWith("affected_parties.") || key.startsWith("correspondence.") || ["title", "background_facts", "legal_question"].includes(key) ? 3 : step;
    focusTargetRef.current = key;
    setStep(targetStep);
    requestAnimationFrame(() => {
      const element = document.getElementById(key === "requester_contact" ? (values.source === "INTERNAL" ? "case-field-requesting_officer_email" : "case-field-email") : `case-field-${key}`);
      element?.scrollIntoView({ behavior: "smooth", block: "center" });
      element?.focus({ preventScroll: true });
    });
  }
  function selectFiles(files: File[]) {
    setSelectedFiles(files);
    if (record && files.length + record.attachments.length > 20) {
      setFileError("A case can have at most 20 uploaded documents.");
      return;
    }
    const invalid = files.find((file) => {
      const extension = file.name.slice(file.name.lastIndexOf(".")).toLowerCase();
      const expected: Record<string, string> = { "application/pdf": ".pdf", "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx", "image/jpeg": ".jpg", "image/png": ".png", "text/plain": ".txt" };
      return file.size === 0 || file.size > 10 * 1024 * 1024 || expected[file.type] !== extension;
    });
    setFileError(invalid ? invalid.size === 0 ? "Choose a file that is not empty." : invalid.size > 10 * 1024 * 1024 ? "Choose a file that is 10 MB or smaller." : "Choose a PDF, DOCX, JPG, PNG or TXT file with a matching file extension." : "");
  }
  function validateCorrespondence() {
    return validateStepFields(3);
  }
  async function persistDraft(requireComplete = true, stepToSave = step, snapshot: CaseValues = values, version = draftChangeVersion.current) {
    if (requireComplete && !validateStepFields(0)) return null;
    setError("");
    setSaveError("");
    const currentRecord = recordRef.current ?? record;
    if (currentRecord && currentRecord.status !== "DRAFT") {
      saveCaseRecovery({ ownerId: user.id, caseId: currentRecord.id, baseVersion: currentRecord.version, step: stepToSave, savedAt: new Date().toISOString(), values: snapshot });
      setSaveStatus("failed");
      setSaveError("This record is no longer an editable draft. Your current changes are kept in this browser for recovery.");
      return null;
    }
    let saved: CaseRecord;
    try {
      saved = currentRecord
        ? await updateCase(currentRecord.id, snapshot, stepToSave, currentRecord.version)
        : await createCase(snapshot, stepToSave);
    } catch (error: unknown) {
      if (!(error instanceof SessionExpiredError)) {
        saveCaseRecovery({
          ownerId: user.id,
          caseId: currentRecord?.id ?? caseId ?? null,
          baseVersion: currentRecord?.version ?? null,
          step: stepToSave,
          savedAt: new Date().toISOString(),
          values: snapshot,
        });
      }
      throw error;
    }
    recordRef.current = saved;
    setRecord(saved);
    // `/cases/new` has no draft ID in its URL. Once the first autosave creates
    // the server draft, move to its edit route so reloads reopen the saved
    // registration_step instead of creating a fresh wizard at Step 1.
    if (!currentRecord) window.history.replaceState(window.history.state, "", `/cases/${saved.id}/edit`);
    const recovery = readCaseRecovery();
    if (recovery?.ownerId === user.id && (!recovery.caseId || recovery.caseId === saved.id) && JSON.stringify(recovery.values) === JSON.stringify(snapshot)) clearCaseRecovery();
    if (version === draftChangeVersion.current) draftDirtyRef.current = false;
    return saved;
  }
  function queueDraftSave(requireComplete = false, stepToSave = step, snapshot: CaseValues = values, version = draftChangeVersion.current) {
    const queued = draftSaveQueue.current.catch(() => undefined).then(() => persistDraft(requireComplete, stepToSave, snapshot, version));
    draftSaveQueue.current = queued;
    return queued;
  }
  async function nextStep() {
    setError("");
    if (!validateStepFields(step)) return;
    setSubmitting(true);
    setBusyAction("continue");
    try {
      if (step === 0) {
        const saved = await queueDraftSave(true, Math.min(4, step + 1));
        if (!saved) return;
      } else if (record) {
        await queueDraftSave(false, Math.min(4, step + 1));
      }
      setStep((current) => Math.min(4, current + 1));
    } catch (e) {
      const message = requestError(e, "Unable to save changes");
      if (message) setError(message);
    } finally {
      setSubmitting(false);
      setBusyAction(null);
    }
  }
  async function saveDraft() {
    setSubmitting(true); setError("");
    setBusyAction("draft");
    try {
      const saved = await queueDraftSave(false, step);
      if (saved) { setNotice("Draft saved securely. Your current step and information are ready when you return."); setSaveStatus("saved"); setSavedAt(new Date()); }
    } catch (e) { const message = requestError(e, "Unable to save draft"); if (message) setError(message); }
    finally { setSubmitting(false); setBusyAction(null); }
  }

  // Debounced, serialized backend saves. Each request receives the immutable
  // snapshot that triggered it, and queued saves cannot race each other.
  useEffect(() => {
    if ((mode !== "new" && mode !== "edit") || !draftDirtyRef.current || submitting) return;
    const snapshot = values;
    const stepSnapshot = step;
    const versionSnapshot = draftChangeVersion.current;
    const timer = window.setTimeout(() => {
      draftSaveTimer.current = null;
      setSaveStatus("saving");
      void queueDraftSave(false, stepSnapshot, snapshot, versionSnapshot)
        .then(() => {
          setSavedAt(new Date());
          setSaveStatus("saved");
          setSaveError("");
        })
        .catch((e: unknown) => {
          if (e instanceof SessionExpiredError) return;
          setSaveStatus("failed");
          setSaveError(requestError(e, "Unable to save changes") ?? "Your session needs attention before changes can be saved.");
        });
    }, 1400);
    draftSaveTimer.current = timer;
    return () => {
      window.clearTimeout(timer);
      if (draftSaveTimer.current === timer) draftSaveTimer.current = null;
    };
  }, [mode, step, values, submitting]);
  async function saveAndUpload() {
    if (!record) { setError("Save the case information before attaching documents."); return; }
    if (fileError) return;
    setSubmitting(true); setBusyAction("upload"); setError("");
    try {
      const updated = await uploadDocuments(record.id, selectedFiles, fileDescription, fileCategory, fileDate, fileSource);
      setRecord(updated); setSelectedFiles([]); setFileDescription(""); setNotice("Supporting documents added securely.");
    } catch (e) { const message = requestError(e, "Unable to upload documents"); if (message) setError(message); }
    finally { setSubmitting(false); setBusyAction(null); }
  }
  async function saveDocumentLink() {
    if (!record) { setError("Save the case information before adding a document link."); return; }
    let parsed: URL;
    try { parsed = new URL(linkUrl.trim()); } catch { setLinkError("Enter a valid web address starting with https://."); return; }
    if (!(["https:", "http:"].includes(parsed.protocol)) || parsed.username || parsed.password) { setLinkError("Use a valid http or https link without embedded sign-in details."); return; }
    if (record.document_links.length >= 20) { setLinkError("A case can have at most 20 supporting document links."); return; }
    setSubmitting(true); setBusyAction("link"); setLinkError(""); setError("");
    try {
      const updated = await addCaseDocumentLink(record.id, { url: parsed.toString() });
      setRecord(updated); setLinkUrl(""); setNotice("Supporting link added. Case access rules protect its listing.");
    } catch (cause) { setLinkError(requestError(cause, "Unable to add this document link") ?? "Unable to add this document link."); }
    finally { setSubmitting(false); setBusyAction(null); }
  }
  async function removeDocumentLink(linkId: string) {
    if (!record) return;
    setSubmitting(true); setError("");
    try { setRecord(await removeCaseDocumentLink(record.id, linkId)); setNotice("Document link removed and recorded in case history."); }
    catch (cause) { const message = requestError(cause, "Unable to remove this document link"); if (message) setError(message); }
    finally { setSubmitting(false); }
  }
  async function removeDocument(documentId: string) {
    if (!record) return;
    setError("");
    try { await deleteDocument(record.id, documentId); setRecord(await getCase(record.id)); setNotice("Document removed from the draft."); }
    catch (e) { const message = requestError(e, "Unable to remove document"); if (message) setError(message); }
  }
  async function submitRegistration() {
    setSubmitting(true); setError("");
    setBusyAction("register");
    if (!validateAllSteps()) { setSubmitting(false); setBusyAction(null); return; }
    try {
      // Cancel a scheduled debounce before draining in-flight saves. Otherwise
      // a delayed draft PATCH can race final registration.
      if (draftSaveTimer.current !== null) {
        window.clearTimeout(draftSaveTimer.current);
        draftSaveTimer.current = null;
      }
      // Finish any debounced/queued autosave before submitting. Otherwise a
      // draft-creation save can still be in flight and its `/edit` replace may
      // race the final navigation to the registered case.
      await draftSaveQueue.current.catch(() => undefined);
      const currentRecord = recordRef.current ?? record;
      const saved = currentRecord ? await updateCase(currentRecord.id, values, step, currentRecord.version) : await createCase(values, step);
      const submitted = await submitCase(saved.id); setRecord(submitted); router.push(`/cases/${submitted.id}`);
    } catch (e) { const message = requestError(e, "Unable to submit case"); if (message) setError(message); }
    finally { setSubmitting(false); setBusyAction(null); }
  }
  async function submitAssignment() {
    if (!record) return;
    const nextErrors: Record<string, string> = {};
    if (!officer) nextErrors.assigned_officer_id = "Select an assigned legal officer.";
    if (!supervisor) nextErrors.supervisor_id = "Select a supervisor.";
    setFieldErrors((previous) => {
      const next = { ...previous };
      delete next.assigned_officer_id;
      delete next.supervisor_id;
      return { ...next, ...nextErrors };
    });
    if (Object.keys(nextErrors).length) {
      const first = Object.keys(nextErrors)[0];
      requestAnimationFrame(() => { const element = document.getElementById(`case-field-${first}`); element?.scrollIntoView({ behavior: "smooth", block: "center" }); element?.focus({ preventScroll: true }); });
      return;
    }
    setSubmitting(true); setBusyAction("assignment"); setError("");
    try { setRecord(await assignCase(record.id, officer, supervisor)); setNotice("Assignment recorded."); }
    catch (e) { const message = requestError(e, "Unable to record assignment"); if (message) setError(message); }
    finally { setSubmitting(false); setBusyAction(null); }
  }
  async function saveVerifiedSource() {
    if (!record) return;
    if (!verifiedSource.law_or_regulation.trim()) {
      setFieldErrors((previous) => ({ ...previous, verified_legal_source: "Enter the law, judgment or opinion citation." }));
      document.getElementById("case-field-verified_legal_source")?.focus();
      return;
    }
    setSubmitting(true); setBusyAction("source"); setError("");
    try { await addVerifiedLegalSource(record.id, verifiedSource); setRecord(await getCase(record.id)); setVerifiedSource({ law_or_regulation: "", reference_type: "LEGISLATION", article: "", description: "", notes: "", manually_added: true }); setNotice("Verified legal source added to the case record."); }
    catch (e) { const message = requestError(e, "Unable to add legal source"); if (message) setError(message); }
    finally { setSubmitting(false); setBusyAction(null); }
  }
  async function openDocumentPreview(document: CaseDocument) {
    setPreviewDocument(document); setPreviewUrl(""); setPreviewError(""); setPreviewLoading(true);
    try { setPreviewUrl(URL.createObjectURL(await getDocumentBlob(record!.id, document.id))); }
    catch (cause) { setPreviewError(requestError(cause, "This confidential document could not be opened.") ?? "This confidential document could not be opened."); }
    finally { setPreviewLoading(false); }
  }

  function closeDocumentPreview() {
    setPreviewDocument(null); setPreviewUrl(""); setPreviewError("");
  }

  async function filterCases(value = query, source = sourceFilter, state = statusFilter, scope = scopeFilter) {
    setQuery(value); setSourceFilter(source); setStatusFilter(state);
    try { setRecords(await getCases(value, source, state, scope)); } catch (e) { const message = requestError(e, "Unable to search cases"); if (message) setError(message); }
  }
  function requestDeleteCase(item: CaseRecord) {
    if (user.role !== "ADMIN") return;
    setError("");
    setDeleteTarget(item);
  }

  async function confirmDeleteCase() {
    if (user.role !== "ADMIN" || !deleteTarget) return;
    const target = deleteTarget;
    setDeletingCaseId(target.id);
    setError("");
    try {
      await deleteAdminCase(target.id);
      setRecords((current) => current.filter((record) => record.id !== target.id));
      setListNotice(`Case ${target.reference ?? (target.title.trim() || "Untitled draft")} was permanently deleted.`);
      setDeleteTarget(null);
    } catch (cause) {
      const message = requestError(cause, "Unable to permanently delete this case");
      if (message) setError(message);
    } finally {
      setDeletingCaseId(null);
    }
  }
  async function replaceWithRecoveredCopy() {
    if (!recoveryConflict || !recordRef.current) return;
    setSubmitting(true);
    try {
      const saved = await updateCase(recordRef.current.id, recoveryConflict.values, recoveryConflict.step, recordRef.current.version);
      recordRef.current = saved;
      setRecord(saved);
      setValues(normalizeValues(recoveryConflict.values));
      setStep(recoveryConflict.step);
      clearCaseRecovery();
      setRecoveryConflict(null);

    } catch { /* Keep the recovery copy available for a later retry. */ } finally { setSubmitting(false); }
  }

  if (loading) return <p role="status" className="text-sm text-[#5d655e]">Loading secure case workspace…</p>;
  if (!caseRoles.includes(user.role) && user.role !== "ADMIN") return <section className="mx-auto mt-10 max-w-xl rounded-xl border border-[#e7e5e1] border-l-[3px] border-l-[#a84b40] bg-white px-6 py-8"><p className="section-kicker">UMURAGE / Access</p><h2 className="mt-3 text-2xl font-semibold">Access denied</h2><p className="mt-3 text-[12px] leading-5 text-[#666c64]">Your role does not include access to confidential case records.</p><Link href="/dashboard" className="case-button case-button-primary mt-5">Return to dashboard</Link></section>;
  if (mode === "list") {
    const visibleCases = records;
    return <section className="cases-page-enter">
      <div className="cases-page-heading"><div><p className="section-kicker">{user.role === "ADMIN" ? "Case management / System records" : "Legal work / My work"}</p><h2 className="cases-title">{caseListTitle}</h2><p className="cases-subtitle">Open a case to see its details, documents, research and review progress.</p>{user.role === "ASSIGNED_STAFF" && <Link href="/drafts" className="mt-3 inline-flex text-sm text-[#626b70] underline underline-offset-4">Need to finish a registration? Go to Drafts</Link>}</div>{user.role === "ASSIGNED_STAFF" && <Link href="/cases/new" className="cases-register-button">Register a case <span aria-hidden="true">→</span></Link>}</div>
      <div className="cases-toolbar"><div><p className="section-kicker">{statusFilter === "DRAFT" ? "Unsubmitted registrations" : user.role === "ADMIN" ? "All case records" : "Registered case records"}</p><p className="cases-record-count">{visibleCases.length} {visibleCases.length === 1 ? "case" : "cases"} {user.role === "ADMIN" ? "in the system" : "in your access scope"}</p></div><div className="cases-filters"><label className="cases-search"><Search aria-hidden="true" className="cases-search-icon"/><span className="sr-only">Search cases</span><input type="search" placeholder="Search case details" value={query} onChange={(e) => void filterCases(e.target.value)} /></label><label className="cases-filter-select-wrap"><span className="sr-only">Filter by case source</span><select className="cases-filter-select" value={sourceFilter} onChange={(e) => void filterCases(query, e.target.value)}><option value="">All sources</option><option value="EXTERNAL">External</option><option value="INTERNAL">Internal RRA</option></select><ChevronDown aria-hidden="true" size={15}/></label><label className="cases-filter-select-wrap"><span className="sr-only">Filter by case status</span><select className="cases-filter-select" value={statusFilter} onChange={(e) => void filterCases(query, sourceFilter, e.target.value)}><option value="">All statuses</option><option value="DRAFT">Draft</option>{["REGISTERED", "ASSIGNED", "UNDER_REVIEW", "RETURNED_FOR_CORRECTION", "COMPLETED"].map((status) => <option key={status} value={status}>{status.replaceAll("_", " ")}</option>)}</select><ChevronDown aria-hidden="true" size={15}/></label></div></div>
      {listNotice && <p role="status" className="mb-4 rounded-xl bg-[#f2f2f3] px-4 py-3 text-sm text-[#343b36]">{listNotice}</p>}{error && <p role="alert" className="cases-error">{error}</p>}
      <div className="cases-table-wrap"><table className={`case-list-table ${user.role === "ADMIN" ? "admin-case-list-table" : "staff-case-list-table"}`}><thead><tr><th>Case</th>{user.role === "ADMIN" && <><th>Owner</th><th>Registration stage</th></>}<th>Source</th><th>Status</th><th>Updated</th><th><span className="sr-only">Actions</span></th></tr></thead><tbody>{visibleCases.map((item) => { const displayTitle = item.title.trim() || (item.status === "DRAFT" ? "Untitled draft" : "Untitled case"); return <tr key={item.id}><td data-label="Case"><Link className="cases-row-title" href={`/cases/${item.id}`}>{displayTitle}</Link><p className="cases-row-reference">{item.reference ?? "Reference pending"}</p>{item.record_origin === "HISTORICAL" && <p className="mt-1 text-[10px] font-medium uppercase tracking-wide text-[#7a6240]">Historical · {item.historical_status === "RESPONSE_RECORDED" ? "response recorded" : "verification required"}</p>}</td>{user.role === "ADMIN" && <><td data-label="Owner">{item.registrar_name ?? "Unknown"}</td><td data-label="Registration stage">{item.status === "DRAFT" ? <>Step {item.registration_step + 1} of {steps.length}<span className="block text-xs text-[#626b70]">{steps[item.registration_step] ?? "Step information unavailable"}</span></> : "Registration complete"}</td></>}<td data-label="Source">{item.source === "INTERNAL" ? "Internal RRA" : "External request"}</td><td data-label="Status"><span className={`cases-status cases-status-${item.status.toLowerCase()} whitespace-nowrap`}>{item.record_origin === "HISTORICAL" ? "Historical record" : caseStatusLabel(item.status)}</span></td><td data-label="Updated" className="cases-row-date">{new Date(item.updated_at).toLocaleDateString()}</td><td data-label="Actions" className="text-right">{user.role === "ADMIN" && <button type="button" disabled={deletingCaseId === item.id} aria-label={`Delete case ${item.reference ?? displayTitle}`} title="Delete case permanently" onClick={() => requestDeleteCase(item)} className="inline-flex size-9 items-center justify-center rounded-full text-red-600 transition hover:bg-red-50 hover:text-red-800 focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#17191c] disabled:opacity-50"><Trash2 aria-hidden="true" size={16}/></button>}</td></tr>;})}{!visibleCases.length && <tr className="cases-empty-row"><td colSpan={user.role === "ADMIN" ? 7 : 5}><div className="cases-empty-state"><span aria-hidden="true" className="cases-empty-icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.3"><path d="M3 7.5h6.4l2 2H21v9.8H3z"/><path d="M3 7.5V5h6.2l2 2.5"/></svg></span><p className="cases-empty-title">{error ? "Cases could not be loaded" : "No case records yet"}</p><p className="cases-empty-copy">{error ? "Try again shortly." : user.role === "ADMIN" ? "Case records will appear here." : "Registered cases will appear here. Unfinished registrations are kept in Drafts."}</p>{!error && user.role === "ASSIGNED_STAFF" && <Link href="/cases/new" className="cases-empty-button">Register the first case <span aria-hidden="true">→</span></Link>}</div></td></tr>}</tbody></table></div>
      {deleteTarget && <div className="fixed inset-0 z-50 grid place-items-center bg-[#17191c]/45 p-4"><section role="dialog" aria-modal="true" aria-labelledby="delete-case-title" className="w-full max-w-lg rounded-2xl bg-white p-6 shadow-2xl"><h3 id="delete-case-title" className="font-serif text-2xl text-[#17191c]">Delete Case Record</h3><p className="mt-3 text-sm leading-6 text-[#626b70]">{deleteTarget.status === "DRAFT" ? `Are you sure you want to permanently delete draft “${deleteTarget.title.trim() || "Untitled draft"}”?` : `Are you sure you want to permanently delete case ${deleteTarget.reference ?? deleteTarget.title}?`} This action cannot be undone and will remove all associated documents, opinions, and workflow history.</p>{error && <p role="alert" className="mt-3 text-sm text-red-700">{error}</p>}<div className="mt-6 flex justify-end gap-3"><button type="button" disabled={deletingCaseId === deleteTarget.id} onClick={() => setDeleteTarget(null)} className="case-button case-button-ghost">Cancel</button><button type="button" disabled={deletingCaseId === deleteTarget.id} onClick={() => void confirmDeleteCase()} className="case-button !bg-red-600 text-white hover:!bg-red-800 disabled:opacity-60">{deletingCaseId === deleteTarget.id ? "Deleting…" : "Yes, delete permanently"}</button></div></section></div>}
    </section>;
  }
  if (mode === "edit" && record && record.status !== "DRAFT") return <section className="mx-auto mt-10 max-w-2xl rounded-2xl border border-[#e7e5e1] bg-[#faf9f6] p-7"><p className="section-kicker">Draft unavailable</p><h2 className="mt-3 font-serif text-3xl text-[#17191c]">This registration is no longer a draft</h2><p className="mt-3 text-sm leading-6 text-[#626b70]">It may have been archived or registered in another session. UMURAGE will not overwrite it. Your unsaved changes, if any, remain available in this browser for recovery.</p><div className="mt-5 flex flex-wrap gap-3"><Link href="/drafts" className="case-button case-button-primary">Go to Drafts</Link><Link href="/cases" className="case-button case-button-ghost">Go to {caseListTitle}</Link></div></section>;
  if (mode === "detail" && record) return <>
    <p className="section-kicker"><Link href="/cases" className="hover:underline">{caseListTitle}</Link> / Case details</p>
    <div className="mt-3 flex flex-wrap items-end justify-between gap-4 border-b border-[#d8d4ca] pb-6">
      <div>
        <p className="font-mono text-[11px] text-[#2768f5]">{record.reference ?? "Draft · Reference assigned on registration"}</p>
        <h2 className="mt-2 text-3xl font-semibold tracking-[-.04em]">{record.title || "Untitled case"}</h2>
        <p className="mt-2 text-sm text-[#626b70]">{caseStatusLabel(record.status, record.assigned_officer_name)} · {record.source === "INTERNAL" ? "RRA department request" : "Request from outside RRA"}</p>
      </div>
      {record.status === "DRAFT" && record.registrar_id === user.id && <Link href={`/cases/${record.id}/edit`} className="case-button case-button-primary">Continue draft</Link>}
    </div>

    <WorkflowProgress record={record}/>
    {error && <p role="alert" className="mt-4 text-[11px] text-[#913f36]">{error}</p>}
    {notice && <p role="status" className="mt-4 text-[11px] text-[#2768f5]">{notice}</p>}

    <div role="tablist" aria-label="Case workspace sections" className="mt-5 flex gap-1 overflow-x-auto border-b border-[#e7e5e1]">
      {caseTabs.map((tab) => <button
        key={tab.id}
        id={`${tab.id}-tab`}
        type="button"
        role="tab"
        aria-selected={activeCaseTab === tab.id}
        aria-controls={activeCaseTab === tab.id ? `${tab.id}-panel` : undefined}
        tabIndex={activeCaseTab === tab.id ? 0 : -1}
        onClick={() => selectCaseTab(tab.id)}
        onKeyDown={(event) => handleCaseTabKeyDown(event, tab.id)}
        className={`shrink-0 border-b-2 px-3 py-3 text-sm font-medium transition focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#246bfd] ${activeCaseTab === tab.id ? "border-[#246bfd] text-[#1e2428]" : "border-transparent text-[#626b70] hover:bg-[#f1ebdd] hover:text-[#1e2428]"}`}
      >{tab.label}</button>)}
    </div>

    <div id={`${activeCaseTab}-panel`} role="tabpanel" aria-labelledby={`${activeCaseTab}-tab`} tabIndex={0} className="mt-5 focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#246bfd]">
      {activeCaseTab === "details" && <div className="grid gap-8 lg:grid-cols-[minmax(0,1.5fr)_minmax(280px,.8fr)]">
        <section className="space-y-5">
          <DetailSection id="case-details" title="Case details">
            <Detail label="Case source" value={record.source === "INTERNAL" ? "Internal RRA Department" : `External ${record.submitter_type?.toLowerCase() ?? "submitter"}`} />
            <Detail label="Submitter / requesting officer" value={record.requesting_officer ?? record.submitter_name ?? "Not recorded"} />
            <Detail label="Request type" value={record.request_type} />
            <Detail label="Date received" value={record.received_date ?? "Not recorded"} />
            <Detail label="Description" value={record.description} />
            <Detail label="Main legal question" value={record.legal_question} />
          </DetailSection>
          <DetailSection title="Tax classification">
            <Detail label="Tax type / topic" value={[record.tax_type, record.tax_topic].filter(Boolean).join(" · ") || "Not applicable / not recorded"} />
            <Detail label="Period / financial year" value={[record.tax_period, record.financial_year].filter(Boolean).join(" · ") || "Not recorded"} />
            <Detail label="Amount in dispute" value={record.amount_in_dispute ? `${record.currency ?? "RWF"} ${record.amount_in_dispute}` : "Not applicable / not recorded"} />
          </DetailSection>
          <DetailSection id="case-legal-sources" title="Legal sources">
            {record.legal_sources.length ? record.legal_sources.map((source, index) => <Detail key={source.id ?? index} label={`${source.reference_type.replaceAll("_", " ")} · ${source.law_or_regulation}${source.article ? ` · ${source.article}` : ""}`} value={`${source.description || source.notes || "Reference recorded"}${source.manually_added ? "Manually added source — not verified in central Legal Library" : source.verified_at ? "Verified by authorised Legal staff" : "Suggested reference"}`} />) : <p className="text-[11px] text-[#777b73]">No legal sources recorded.</p>}
            {record.status !== "DRAFT" && (record.assigned_officer_id === user.id || record.supervisor_id === user.id) && <div className="mt-4 grid gap-3 border-t border-[#e4e0d7] pt-4 sm:grid-cols-2">
              <label className={label}>Reference type<select className={field} value={verifiedSource.reference_type} onChange={(event) => setVerifiedSource((value) => ({ ...value, reference_type: event.target.value as LegalSource["reference_type"] }))}>{[["LEGISLATION", "Legislation"], ["REGULATION", "Regulation"], ["JUDGMENT", "Judgment"], ["OPINION", "Earlier opinion"], ["OTHER", "Other"]].map(([code, name]) => <option key={code} value={code}>{name}</option>)}</select></label>
              <TextField id="case-field-verified_legal_source" error={fieldErrors.verified_legal_source} onBlur={() => { if (!verifiedSource.law_or_regulation.trim()) setFieldErrors((previous) => ({ ...previous, verified_legal_source: "Enter the law, judgment or opinion citation." })); }} label="Name or citation" value={verifiedSource.law_or_regulation} onChange={(value) => { setVerifiedSource((source) => ({ ...source, law_or_regulation: value })); if (value.trim()) setFieldErrors((previous) => { const next = { ...previous }; delete next.verified_legal_source; return next; }); }}/>
              <TextField label="Article / provision" value={verifiedSource.article ?? ""} onChange={(value) => setVerifiedSource((source) => ({ ...source, article: value }))}/>
              <TextArea label="Verification notes" value={verifiedSource.description ?? ""} onChange={(value) => setVerifiedSource((source) => ({ ...source, description: value }))}/>
              <button type="button" disabled={submitting} onClick={() => void saveVerifiedSource()} className="case-button case-button-primary sm:col-span-2">Add verified source</button>
            </div>}
          </DetailSection>
          <DetailSection title="Assignment history">
            {record.activities.length ? record.activities.map((activity) => <Detail key={activity.id} label={`${["INITIAL_ASSIGNMENT", "CASE_REGISTERED"].includes(activity.event_type) ? "Initial assignment" : "Assignment updated"} · ${new Date(activity.created_at).toLocaleString()}`} value={`Legal Officer: ${activity.details.assigned_officer_name ?? "Recorded"} · Supervising Officer: ${activity.details.supervisor_name ?? "Recorded"}`} />) : <p className="text-[11px] text-[#777b73]">No assignment history recorded.</p>}
          </DetailSection>
        </section>
        <aside className="h-fit rounded-xl border border-[#e7e5e1] bg-[#f5f5f3] p-5">
          <p className="section-kicker">Registration & assignment</p>
          <Detail label="Case Registrar" value={user.id === record.registrar_id ? `${user.full_name} (you)` : "Authorized registrar"} />
          <Detail label="Assigned Legal Officer" value={assignees.find((assignee) => assignee.id === record.assigned_officer_id)?.full_name ?? "Not assigned"} />
          <Detail label="Supervisor" value={assignees.find((assignee) => assignee.id === record.supervisor_id)?.full_name ?? "Not assigned"} />
          {canAssign && record.status !== "DRAFT" && <div className="mt-5 border-t border-[#d7d0c0] pt-4">
            <p className="mb-3 text-[11px] font-semibold">Record assignment</p>
            <label className={label}>Assigned Legal Officer<Combobox id="case-field-assigned_officer_id" aria-label="Assigned Legal Officer" aria-invalid={Boolean(fieldErrors.assigned_officer_id)} aria-describedby={fieldErrors.assigned_officer_id ? "case-error-assigned_officer_id" : undefined} value={officer} options={assignees.filter((assignee) => assignee.role === "ASSIGNED_STAFF").map((assignee) => ({ value: assignee.id, label: assignee.full_name }))} onChange={(value) => { setOfficer(value); setFieldErrors((previous) => { const next = { ...previous }; delete next.assigned_officer_id; return next; }); }} placeholder="Choose employee" searchPlaceholder="Search assigned legal officers"/><FieldError id="case-error-assigned_officer_id" message={fieldErrors.assigned_officer_id}/></label>
            <label className={label}>Supervisor<Combobox id="case-field-supervisor_id" aria-label="Supervisor" aria-invalid={Boolean(fieldErrors.supervisor_id)} aria-describedby={fieldErrors.supervisor_id ? "case-error-supervisor_id" : undefined} value={supervisor} options={assignees.filter((assignee) => assignee.role === "SUPERVISOR").map((assignee) => ({ value: assignee.id, label: assignee.full_name }))} onChange={(value) => { setSupervisor(value); setFieldErrors((previous) => { const next = { ...previous }; delete next.supervisor_id; return next; }); }} placeholder="Choose supervisor" searchPlaceholder="Search supervisors"/><FieldError id="case-error-supervisor_id" message={fieldErrors.supervisor_id}/></label>
            <button disabled={submitting} onClick={() => void submitAssignment()} className="case-button case-button-primary mt-3 w-full">Save assignment</button>
          </div>}
        </aside>
      </div>}

      {activeCaseTab === "documents" && <section id="case-documents" className="space-y-5">
        <DetailSection title="Documents">
          {record.attachments.length ? <ul className="divide-y divide-[#e4e0d7]">{record.attachments.map((document) => <li key={document.id}><button type="button" className="flex w-full items-center justify-between gap-3 py-4 text-left hover:bg-[#faf9f6] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#246bfd]" onClick={() => void openDocumentPreview(document)} aria-label={`Preview ${document.original_filename}`}><span className="min-w-0"><span className="block break-all text-sm font-medium text-[#1E2428]">{document.original_filename}</span><span className="mt-1 block text-xs text-[#777b86]">{document.content_type} · {Math.ceil(document.size_bytes / 1024)} KB · Click to preview</span></span><span aria-hidden="true" className="shrink-0 text-xs font-medium text-[#2768f5]">Preview →</span></button></li>)}</ul> : <p className="text-[11px] text-[#777b73]">No supporting documents.</p>}
        </DetailSection>
        <CaseDocumentLinksManager record={record} user={user} onUpdate={(updated) => { recordRef.current = updated; setRecord(updated); }}/>
        <CaseDocumentExtractionPanel record={record} user={user} onUpdate={(updated) => { recordRef.current = updated; setRecord(updated); }}/>
      </section>}

      {activeCaseTab === "research" && <RelatedCaseResearch id="case-legal-research-results" record={record}/>}
      {activeCaseTab === "decision" && <CaseWorkflowPanel view="decision" record={record} user={user} onUpdate={(updated) => { recordRef.current = updated; setRecord(updated); }}/>}
      {activeCaseTab === "history" && <CaseWorkflowPanel view="history" record={record} user={user} onUpdate={(updated) => { recordRef.current = updated; setRecord(updated); }}/>}
    </div>
    {previewDocument && <div className="fixed inset-0 z-[60] grid place-items-center bg-[#17191c]/65 p-3 sm:p-6" onKeyDown={(event) => { if (event.key === "Escape") closeDocumentPreview(); }} onMouseDown={(event) => { if (event.target === event.currentTarget) closeDocumentPreview(); }}><section role="dialog" aria-modal="true" aria-labelledby="document-preview-title" className="flex max-h-[92vh] w-full max-w-5xl flex-col overflow-hidden rounded-2xl bg-white shadow-2xl"><header className="flex items-center justify-between gap-4 border-b border-[#e7e5e1] px-4 py-3 sm:px-6"><div className="min-w-0"><h2 id="document-preview-title" className="truncate text-sm font-semibold text-[#17191c] sm:text-base">{previewDocument.original_filename}</h2><p className="mt-1 text-xs text-[#777b86]">Confidential case document · {Math.ceil(previewDocument.size_bytes / 1024)} KB</p></div><div className="flex shrink-0 items-center gap-2"><button type="button" disabled={previewLoading} onClick={() => void downloadDocument(record.id, previewDocument.id, previewDocument.original_filename).catch((cause) => setPreviewError(requestError(cause, "Download failed.") ?? "Download failed."))} className="case-button case-button-ghost !min-h-10 !px-3 !py-2"><Download aria-hidden="true" size={15}/>Download</button><button type="button" aria-label="Close document preview" onClick={closeDocumentPreview} className="inline-flex size-10 items-center justify-center rounded-full text-[#626b70] hover:bg-[#f2f2f3]"><X aria-hidden="true" size={18}/></button></div></header>{previewError && <p role="alert" className="mx-4 mt-3 rounded-lg bg-[#fcf3f1] p-3 text-sm text-[#813a34] sm:mx-6">{previewError}</p>}<div className="min-h-0 flex-1 overflow-auto bg-[#f2f2f3] p-3 sm:p-5">{previewLoading ? <p role="status" className="grid min-h-[50vh] place-items-center text-sm text-[#626b70]">Opening document preview…</p> : previewUrl && previewDocument.content_type === "application/pdf" ? <iframe title={`PDF preview: ${previewDocument.original_filename}`} src={previewUrl} className="h-[70vh] min-h-[420px] w-full rounded-lg bg-white"/> : previewUrl && previewDocument.content_type.startsWith("image/") ? <img src={previewUrl} alt={`Preview of ${previewDocument.original_filename}`} className="mx-auto max-h-[75vh] max-w-full object-contain"/> : previewUrl ? <div className="grid min-h-[45vh] place-items-center text-center"><div><p className="font-medium text-[#1E2428]">Preview is not available for this file type.</p><p className="mt-2 text-sm text-[#626b70]">Use Download to open this document with an app on your device.</p></div></div> : null}</div></section></div>}
  </>;

  const updateSource = (source: "EXTERNAL" | "INTERNAL") => {
    draftDirtyRef.current = true; draftChangeVersion.current += 1;
    // Keep the API payload consistent with CaseInput.check_source_fields.
    // A source switch must clear every field belonging to the other source;
    // leaving even an optional old contact/job title makes autosave return 422.
    setValues((v) => source === "INTERNAL"
      ? {
          ...v,
          source,
          submitter_type: "", submitter_name: "", contact_person: "", contact_person_position: "",
          email: "", telephone: "", address: "", identification_reference: "",
        }
      : {
          ...v,
          source,
          requesting_department_id: "", division_id: "", requesting_officer: "",
          requesting_officer_position: "", requesting_officer_email: "", requesting_officer_telephone: "",
          officer_contact: "", internal_reference: "",
        });
    const sourceFields = ["submitter_type", "submitter_name", "contact_person", "contact_person_position", "email", "telephone", "address", "identification_reference", "requesting_department_id", "division_id", "requesting_officer", "requesting_officer_position", "requesting_officer_email", "requesting_officer_telephone", "officer_contact", "internal_reference", "requester_contact"];
    const inactive = new Set(sourceFields);
    setFieldErrors((previous) => Object.fromEntries(Object.entries(previous).filter(([key]) => !inactive.has(key))));
    setShowErrorSummary(false);
  };
  return <div className="case-registration cases-page-enter">{recoveryConflict && <div className="fixed inset-0 z-[100] grid place-items-center bg-[#17191c]/30 p-5"><section role="alertdialog" aria-modal="true" aria-labelledby="recovery-conflict-title" aria-describedby="recovery-conflict-copy" className="w-full max-w-xl rounded-2xl border border-[#d8c7b6] bg-[#faf8f3] p-6 shadow-xl"><h3 id="recovery-conflict-title" className="font-serif text-xl text-[#17191c]">This draft has newer saved changes</h3><p id="recovery-conflict-copy" className="mt-2 text-sm leading-6 text-[#626b70]">Your unsaved copy is still available. Review the difference before replacing the current server draft. The restore will only succeed if that draft has not changed again.</p><div className="mt-4 flex flex-wrap gap-2"><button type="button" disabled={submitting} onClick={() => void replaceWithRecoveredCopy()} className="case-button case-button-primary">Replace saved draft with my recovered copy</button><button type="button" onClick={() => { clearCaseRecovery(); setRecoveryConflict(null);  setValues(record ? toValues(record) : emptyCase); setStep(record?.registration_step ?? 0); }} className="case-button case-button-ghost">Keep saved version and discard recovery</button></div></section></div>}<div className="case-registration-heading"><div><p className="section-kicker">Legal work / Case management</p><h2>Register a new case</h2><p>A guided record for confidential legal work.</p></div></div>
    <ol className="case-stepper" aria-label="Registration steps">{steps.map((name, index) => { const StepIcon = stepIcons[index] ?? Info; const StatusIcon = index < step ? CheckCircle2 : StepIcon; return <li key={name}><button type="button" onClick={() => { if (index <= step) setStep(index); }} aria-current={step === index ? "step" : undefined} className={`case-step-pill ${step === index ? "is-active" : index < step ? "is-complete" : ""}`}><span className="case-step-number"><StatusIcon aria-hidden="true" size={14} strokeWidth={1.8}/></span><span>{name}</span></button>{index < steps.length - 1 && <ChevronRight aria-hidden="true" className="case-step-chevron" size={15}/>}</li>; })}</ol>
    {error && <p role="alert" className="mb-4 border-l-2 border-[#a84b40] bg-[#f7efec] px-3 py-2.5 text-[11px] text-[#813a34]">{error}</p>}<FieldErrorSummary errors={fieldErrors} visible={showErrorSummary} onSelect={navigateToField}/>{notice && <p role="status" className="mb-4 text-[11px] text-[#2768f5]">{notice}</p>}<p className="mb-1 text-right text-xs text-[#777b86]" role="status" aria-live="polite">{saveStatus === "saving" ? "Saving…" : saveStatus === "failed" ? <><span>Changes not saved. </span><button type="button" className="underline" onClick={() => { draftDirtyRef.current = true; draftChangeVersion.current += 1; setValues((v) => ({ ...v })); }}>Retry</button></> : saveStatus === "saved" && savedAt ? `Saved at ${savedAt.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}` : ""}</p>{saveStatus === "failed" && saveError && <p role="alert" className="mb-3 text-right text-xs text-[#813a34]">{saveError}</p>}
    <section className="case-form-card"><div className="case-form-content"><p className="section-kicker">Step 0{step + 1} / 05</p><h3>{steps[step]}</h3>
    {step === 0 && <div className="mt-6 space-y-7">
      <div><span className={label}>Case source <b className="text-[#246bfd]">*</b></span><div className="mt-3 grid gap-3 sm:grid-cols-2">{([ ["EXTERNAL", "External submitter", "An individual or organisation outside RRA."], ["INTERNAL", "Internal RRA department", "A request originating from another RRA unit."] ] as const).map(([source, title, desc]) => <button key={source} type="button" onClick={() => updateSource(source)} aria-pressed={values.source === source} className={`case-source-choice ${values.source === source ? "case-source-choice-selected" : ""}`}><span className="case-source-choice-mark">{values.source === source && <CheckCircle2 aria-hidden="true" size={15}/>}</span><span className="block text-[14px] font-medium">{title}</span><span className="mt-1 block text-[12px] leading-5 text-[#777b86]">{desc}</span></button>)}</div></div>
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField id="case-field-received_date" error={fieldErrors.received_date} onBlur={() => validateField("received_date")} label="Date received" type="date" value={values.received_date} onChange={(v) => set("received_date", v)} required/>
        <label className={label}>How was the request received? <b className="text-[#246bfd]">*</b><select id="case-field-received_channel" aria-invalid={Boolean(fieldErrors.received_channel)} aria-describedby={fieldErrors.received_channel ? "case-error-received_channel" : undefined} className={field} value={values.received_channel} onBlur={() => validateField("received_channel")} onChange={(e) => set("received_channel", e.target.value)}><option value="">Choose how it arrived</option><option value="OFFICIAL_LETTER">Official letter</option><option value="EMAIL">Email</option><option value="PHYSICAL_DELIVERY">Physical delivery</option><option value="INTERNAL_CORRESPONDENCE">Internal correspondence</option><option value="COURT_DOCUMENT">Court document</option><option value="OTHER">Other</option></select><FieldError id="case-error-received_channel" message={fieldErrors.received_channel}/></label>
      </div>
    </div>}
    {step === 1 && <div className="mt-6 space-y-6">
      <div><h4 className="font-serif text-xl text-[#17191c]">Who sent this request?</h4><p className="mt-2 text-sm leading-6 text-[#777b86]">Tell us which RRA department or outside person or organisation asked Legal for help, and who Legal can contact.</p></div>
      {values.source === "EXTERNAL" ? <div className="grid gap-4 rounded-2xl bg-[#f8f8f8] p-4 sm:grid-cols-2"><p className="section-kicker sm:col-span-2">Requesting party</p><label className={label}>Party type<select className={field} value={values.submitter_type} onChange={(e) => set("submitter_type", e.target.value as CaseValues["submitter_type"])}><option value="">Choose type</option><option value="INDIVIDUAL">Individual</option><option value="ORGANISATION">Organisation</option></select></label><TextField id="case-field-submitter_name" error={fieldErrors.submitter_name} onBlur={() => validateField("submitter_name")} label="Requesting party name" value={values.submitter_name} onChange={(v) => { set("submitter_name", v); set("requesting_party_name", v); }} required/><TextField label={values.submitter_type === "INDIVIDUAL" ? "Contact person (optional)" : "Contact person (if known)"} value={values.contact_person} onChange={(v) => set("contact_person", v)}/><TextField label="Position or job title (optional)" value={values.contact_person_position} onChange={(v) => set("contact_person_position", v)}/><TextField id="case-field-email" error={fieldErrors.email} onBlur={() => validateField("email")} label="Email" type="email" value={values.email} onChange={(v) => set("email", v)}/><TextField id="case-field-telephone" error={fieldErrors.telephone} onBlur={() => validateField("telephone")} label="Telephone" value={values.telephone} onChange={(v) => set("telephone", v)}/><div id="case-field-requester_contact" role="group" aria-label="Requester contact details" aria-invalid={Boolean(fieldErrors.requester_contact)} aria-describedby={fieldErrors.requester_contact ? "case-error-requester_contact" : undefined} tabIndex={-1} className="sm:col-span-2"><FieldError id="case-error-requester_contact" message={fieldErrors.requester_contact}/></div><TextField label="Registration / identification reference" value={values.identification_reference} onChange={(v) => set("identification_reference", v)}/><TextField label="Reference number on the original request (optional)" value={values.incoming_reference} onChange={(v) => set("incoming_reference", v)}/><TextField label="Address" value={values.address} onChange={(v) => set("address", v)}/></div> : cataloguesLoading || cataloguesError || !catalogues?.departments.length ? <div className="rounded-2xl bg-[#f2f2f3] p-5 sm:col-span-2">{cataloguesLoading ? <p role="status" className="text-[13px] text-[#777b86]">Loading RRA departments and offices…</p> : cataloguesError ? <><p role="alert" className="text-[13px] text-[#17191c]">{cataloguesError}</p><button type="button" onClick={() => void reloadCatalogues()} className="mt-3 text-[12px] font-medium text-[#17191c] underline underline-offset-4">Try loading again</button></> : <><p className="text-[13px] text-[#17191c]">No active departments or offices are available yet.</p><p className="mt-1 text-[12px] text-[#777b86]">Ask an administrator to configure the organisational catalogue before registering an internal request.</p></>}</div> : <div className="grid gap-4 rounded-2xl bg-[#f8f8f8] p-4 sm:grid-cols-2"><p className="section-kicker sm:col-span-2">Internal requester</p><label className={label}>Requesting department<Combobox id="case-field-requesting_department_id" loading={cataloguesLoading} aria-invalid={Boolean(fieldErrors.requesting_department_id)} aria-describedby={fieldErrors.requesting_department_id ? "case-error-requesting_department_id" : undefined} value={values.requesting_department_id} options={(catalogues?.departments ?? []).map((d) => ({ value: d.id, label: d.name, description: d.unit_type.replaceAll("_", " ").toLowerCase() }))} onChange={(value) => { set("requesting_department_id", value); set("division_id", ""); }} placeholder="Choose department or office" searchPlaceholder="Search departments" aria-label="Requesting department"/><FieldError id="case-error-requesting_department_id" message={fieldErrors.requesting_department_id}/></label><label className={label}>Division / unit<Combobox value={values.division_id} options={(catalogues?.organizational_units ?? []).filter((unit) => unit.parent_id === values.requesting_department_id).map((unit) => ({ value: unit.id, label: unit.name, description: unit.unit_type.toLowerCase() }))} onChange={(value) => set("division_id", value)} placeholder="Choose division or unit (if applicable)" searchPlaceholder="Search divisions and units" aria-label="Division or unit" disabled={!values.requesting_department_id}/></label><TextField id="case-field-requesting_officer" error={fieldErrors.requesting_officer} onBlur={() => validateField("requesting_officer")} label="Requesting officer" value={values.requesting_officer} onChange={(v) => set("requesting_officer", v)} required/><TextField label="Position or job title (optional)" value={values.requesting_officer_position} onChange={(v) => set("requesting_officer_position", v)}/><TextField id="case-field-requesting_officer_email" error={fieldErrors.requesting_officer_email} onBlur={() => validateField("requesting_officer_email")} label="Official email (optional)" type="email" value={values.requesting_officer_email} onChange={(v) => set("requesting_officer_email", v)}/><TextField id="case-field-requesting_officer_telephone" error={fieldErrors.requesting_officer_telephone} onBlur={() => validateField("requesting_officer_telephone")} label="Phone number (optional)" value={values.requesting_officer_telephone} onChange={(v) => set("requesting_officer_telephone", v)}/><div className="sm:col-span-2"><FieldError id="case-error-requester_contact" message={fieldErrors.requester_contact}/></div><TextField label="Reference number on the original request (optional)" value={values.internal_reference} onChange={(v) => set("internal_reference", v)} placeholder="Reference on the department letter"/></div>}
      <p className="rounded-xl bg-[#f8f6ef] px-4 py-3 text-[11px] leading-5 text-[#777b86]">{catalogues?.catalogue_notice ?? "Organisational selections are provisional public-reference data pending confirmation against RRA's internal directory."}</p>
    </div>}
    {step === 2 && <div className="mt-6 space-y-6">
      <div><h4 className="font-serif text-xl text-[#17191c]">What exactly do you want the Legal Department to do for you?</h4><p className="mt-2 text-sm leading-6 text-[#777b86]">Choose the main kind of legal help requested.</p><label className={`${label} mt-4`}>Main type of help <b className="text-[#246bfd]">*</b><Combobox id="case-field-request_type_code" loading={cataloguesLoading} aria-invalid={Boolean(fieldErrors.request_type_code)} aria-describedby={fieldErrors.request_type_code ? "case-error-request_type_code" : undefined} aria-label="Main type of legal help" value={values.request_type_code} options={(catalogues?.request_types ?? []).map((item) => ({ value: item.code, label: item.name }))} onChange={(code) => { const item = catalogues?.request_types.find((type) => type.code === code); set("request_type_code", code); set("legal_work_category_code", item?.category_code ?? ""); set("request_type", item?.name ?? ""); set("other_request_explanation", ""); }} placeholder="Choose one type of help" searchPlaceholder="Search types of legal help"/><FieldError id="case-error-request_type_code" message={fieldErrors.request_type_code}/></label></div>
      {catalogues?.request_types.find((item) => item.code === values.request_type_code)?.is_other && <TextArea id="case-field-other_request_explanation" error={fieldErrors.other_request_explanation} onBlur={() => validateField("other_request_explanation")} label="Tell us what other help is needed" value={values.other_request_explanation} onChange={(v) => set("other_request_explanation", v)} required/>}
    </div>}
    {step === 3 && <div className="mt-6 space-y-7">
      <div><h4 className="font-serif text-xl text-[#17191c]">Tell us about the matter</h4><p className="mt-2 text-sm leading-6 text-[#777b86]">Give Legal enough background to understand the issue. Add affected parties only when people or organisations are involved.</p></div>
      <section className="space-y-4"><div><p className={label}>Affected parties</p><p className="mt-1 text-[11px] text-[#777b86]">Add each person or organisation involved in the case separately. This section is optional; the requester may be different from the affected parties.</p></div>{values.affected_parties.map((party, index) => {
        const roles = party.roles?.length ? party.roles : [party.role];
        const updateParty = (updates: Partial<CaseParty>) => set("affected_parties", values.affected_parties.map((item, i) => i === index ? { ...item, ...updates } : item));
        const roleOptions = ["TAXPAYER", "CLAIMANT", "RESPONDENT", "THIRD_PARTY", "REPRESENTATIVE", "WITNESS"];
        const identifierOptions = party.party_type === "ORGANISATION" ? [["TIN", "TIN"], ["COMPANY_REGISTRATION", "Company Registration Number"], ["OTHER", "Other"]] : [["TIN", "TIN"], ["NATIONAL_ID", "National ID"], ["PASSPORT", "Passport"], ["OTHER", "Other"]];
        return <div key={party.id ?? index} className="grid gap-4 rounded-2xl bg-[#f8f8f8] p-4 sm:grid-cols-2"><p className="section-kicker sm:col-span-2">Affected party {index + 1}</p>
          <div className="sm:col-span-2"><span className={label}>Party role <span className="normal-case tracking-normal text-[#777b86]">(select all that apply)</span></span><div className="mt-2 flex flex-wrap gap-2">{roleOptions.map((role) => <label key={role} className="flex cursor-pointer items-center gap-2 rounded-full bg-white px-3 py-2 text-[12px] text-[#34383d]"><input type="checkbox" checked={roles.includes(role)} onChange={(e) => { const next = e.target.checked ? [...roles, role] : roles.filter((value) => value !== role); if (!next.length) return; updateParty({ roles: next, role: next[0] }); }}/>{role.replaceAll("_", " ").toLowerCase().replace(/\b\w/g, (c) => c.toUpperCase())}</label>)}</div></div>
          <div className="sm:col-span-2"><span className={label}>Party type</span><div className="mt-2 flex gap-5">{([["INDIVIDUAL", "Individual"], ["ORGANISATION", "Organisation"]] as const).map(([type, title]) => <label key={type} className="flex cursor-pointer items-center gap-2 text-[13px] text-[#34383d]"><input type="radio" name={`party-type-${index}`} checked={party.party_type === type} onChange={() => updateParty({ party_type: type, identifier_type: null, identifier: "" })}/>{title}</label>)}</div></div>
          <TextField id={`case-field-affected_parties.${index}.name`} error={fieldErrors[`affected_parties.${index}.name`]} onBlur={() => validateField(`affected_parties.${index}.name`)} label={party.party_type === "INDIVIDUAL" ? "Full name" : "Full name / organisation name"} value={party.name} onChange={(v) => updateParty({ name: v })} required/>
          <label className={label}>Identifier type<select className={field} value={party.identifier_type ?? ""} onChange={(e) => updateParty({ identifier_type: (e.target.value || null) as CaseParty["identifier_type"] })}><option value="">Choose identifier type</option>{identifierOptions.map(([value, title]) => <option key={value} value={value}>{title}</option>)}</select></label>
          <TextField label={party.identifier_type === "TIN" ? "TIN number" : party.identifier_type === "NATIONAL_ID" ? "National ID number" : party.identifier_type === "PASSPORT" ? "Passport number" : party.identifier_type === "COMPANY_REGISTRATION" ? "Company Registration Number" : "Identification / Registration Number"} value={party.identifier ?? ""} onChange={(v) => updateParty({ identifier: v })} placeholder={party.identifier_type ? "Enter number" : "Choose an identifier type first"}/>
          <TextField id={`case-field-affected_parties.${index}.contact_email`} error={fieldErrors[`affected_parties.${index}.contact_email`]} onBlur={() => validateField(`affected_parties.${index}.contact_email`)} label="Email (optional)" type="email" value={party.contact_email ?? ""} onChange={(v) => updateParty({ contact_email: v })}/><TextField id={`case-field-affected_parties.${index}.contact_telephone`} error={fieldErrors[`affected_parties.${index}.contact_telephone`]} onBlur={() => validateField(`affected_parties.${index}.contact_telephone`)} label="Telephone (optional)" value={party.contact_telephone ?? ""} onChange={(v) => updateParty({ contact_telephone: v })}/>
          <p className="text-[10px] leading-4 text-[#777b86] sm:col-span-2">Identifier types are proposed for data clarity and should be confirmed against RRA requirements. Contact details are optional.</p><div className="sm:col-span-2"><button type="button" className="text-[11px] text-[#777b86] underline" onClick={() => set("affected_parties", values.affected_parties.filter((_, i) => i !== index))}>Remove party</button></div>
        </div>;
      })}<button type="button" className="case-button case-button-ghost" onClick={() => set("affected_parties", [...values.affected_parties, { role: "TAXPAYER", roles: ["TAXPAYER"], name: "", party_type: "ORGANISATION", contact_email: "", contact_telephone: "", identifier: "", identifier_type: null }])}>+ Add affected party</button></section>
      <div className="grid gap-4 sm:grid-cols-2"><TextField id="case-field-title" error={fieldErrors.title} onBlur={() => validateField("title")} label="Case title" value={values.title} onChange={(v) => set("title", v)} required/><TextArea id="case-field-background_facts" error={fieldErrors.background_facts} onBlur={() => validateField("background_facts")} label="Background and facts" value={values.background_facts} onChange={(v) => { set("background_facts", v); set("description", v); }} required/><TextArea id="case-field-legal_question" error={fieldErrors.legal_question} onBlur={() => validateField("legal_question")} label="Main legal question" value={values.legal_question} onChange={(v) => set("legal_question", v)} required/><TextArea label="Assistance requested" value={values.requested_assistance} onChange={(v) => set("requested_assistance", v)}/><TextField label="Expected deliverable" value={values.expected_deliverable} onChange={(v) => set("expected_deliverable", v)} placeholder="e.g. legal opinion, reviewed draft"/><TextArea label="Previous actions or decisions" value={values.previous_actions} onChange={(v) => set("previous_actions", v)}/></div>
      <label className={`${label} flex items-center gap-3 rounded-xl bg-[#f8f8f8] px-4 py-3`}><input type="checkbox" checked={values.tax_related} onChange={(e) => { const enabled = e.target.checked; set("tax_related", enabled); if (!enabled) { set("tax_regime_code", ""); set("tax_type_codes", []); set("tax_periods", []); set("tax_type", ""); set("tax_topic", ""); } }}/><span>Tax-related matter</span><span className="font-normal normal-case tracking-normal text-[#777b86]">Complete the tax details below only when the matter involves tax.</span></label>
      {values.tax_related && <>
      {values.tax_related && <section className="grid gap-4 rounded-2xl bg-[#f8f8f8] p-4 sm:grid-cols-2"><p className="section-kicker sm:col-span-2">Tax classification</p><label className={label}>Tax regime<Combobox id="case-field-tax_regime_code" loading={cataloguesLoading} aria-invalid={Boolean(fieldErrors.tax_regime_code)} aria-describedby={fieldErrors.tax_regime_code ? "case-error-tax_regime_code" : undefined} aria-label="Tax regime" value={values.tax_regime_code} options={(catalogues?.tax_regimes ?? []).map((regime) => ({ value: regime.code, label: regime.name }))} onChange={(code) => { set("tax_regime_code", code); set("tax_type_codes", []); }} placeholder="Choose tax regime" searchPlaceholder="Search tax regimes"/><FieldError id="case-error-tax_regime_code" message={fieldErrors.tax_regime_code}/></label><TextArea label="Tax periods (one per line)" value={values.tax_periods.join("\n")} onChange={(v) => { const periods = v.split("\n").map((line) => line.trim()).filter(Boolean); set("tax_periods", periods); set("tax_period", periods.join(", ")); }}/><div id="case-field-tax_type_codes" role="group" aria-label="Tax types, select all that apply" aria-invalid={Boolean(fieldErrors.tax_type_codes)} aria-describedby={fieldErrors.tax_type_codes ? "case-error-tax_type_codes" : undefined} tabIndex={-1} className="sm:col-span-2"><p className={label}>Tax types · select all that apply</p><input type="search" aria-label="Search tax types" className="mt-2 min-h-12 w-full max-w-md rounded-2xl bg-white px-4 text-sm outline-none focus:ring-2 focus:ring-[#1a1614]" placeholder="Search tax types" value={taxTypeSearch} onChange={(e) => setTaxTypeSearch(e.target.value)}/><div className="mt-2 grid gap-2 sm:grid-cols-2">{(catalogues?.tax_regimes.find((r) => r.code === values.tax_regime_code)?.tax_types ?? []).filter((tax) => tax.name.toLocaleLowerCase().includes(taxTypeSearch.toLocaleLowerCase())).map((tax) => <label key={tax.code} className="flex items-center gap-2 rounded-xl bg-white px-3 py-2 text-[12px]"><input type="checkbox" checked={values.tax_type_codes.includes(tax.code)} onChange={(e) => set("tax_type_codes", e.target.checked ? [...values.tax_type_codes, tax.code] : values.tax_type_codes.filter((code) => code !== tax.code))}/>{tax.name}</label>)}</div><FieldError id="case-error-tax_type_codes" message={fieldErrors.tax_type_codes}/></div><TextField label="Tax topic / issue" value={values.tax_topic} onChange={(v) => set("tax_topic", v)}/><TextField label="Assessment / financial year" value={values.financial_year} onChange={(v) => set("financial_year", v)}/><TextField label="Transaction / assessment reference" value={values.transaction_reference} onChange={(v) => set("transaction_reference", v)}/><TextField label="Disputed principal" type="number" value={values.disputed_principal} onChange={(v) => set("disputed_principal", v)}/><TextField label="Penalties" type="number" value={values.disputed_penalties} onChange={(v) => set("disputed_penalties", v)}/><TextField label="Interest" type="number" value={values.disputed_interest} onChange={(v) => set("disputed_interest", v)}/><TextField label="Currency" value={values.currency} onChange={(v) => set("currency", v.toUpperCase())}/><TextArea label={values.tax_type_codes.some((code) => code.endsWith("OTHER_TAX_OR_STATUTORY_REVENUE_EXPLAIN")) ? "Explain other tax or statutory revenue (required)" : "Other tax context"} value={values.tax_context} onChange={(v) => set("tax_context", v)} required={values.tax_type_codes.some((code) => code.endsWith("OTHER_TAX_OR_STATUTORY_REVENUE_EXPLAIN"))}/></section>}
      </>}
    </div>}    {step === 3 && <section className="mt-6 rounded-2xl border border-[#e7e5e1] bg-[#f8f8f8] p-5" aria-labelledby="case-legal-library-info-title"><h4 id="case-legal-library-info-title" className="font-serif text-xl text-[#17191c]">Looking for applicable laws or articles?</h4><p className="mt-2 max-w-3xl text-sm leading-6 text-[#626b70]">You can search for Rwandan laws, regulations, court decisions and legal articles in the Legal Library. You can return to this case and add the relevant legal authorities later when preparing the Legal Opinion.</p><a href="/legal-library" target="_blank" rel="noopener noreferrer" className="mt-4 inline-flex text-sm font-medium text-[#17191c] underline underline-offset-4">Open Legal Library <span aria-hidden="true" className="ml-1">→</span><span className="sr-only"> (opens in a new tab)</span></a></section>}
    {step === 3 && <div className="mt-6 space-y-6"><div><h4 className="font-serif text-xl text-[#17191c]">Supporting documents</h4><p className="mt-1 max-w-2xl text-sm leading-6 text-[#626b70]">Upload the letters, notices or other papers that help explain the request. You can select more than one file. Only people with access to this case can open them. Each file can be up to 10 MB.</p></div>
      {values.legal_work_category_code === "LITIGATION" && <section className="grid gap-4 rounded-2xl bg-[#f8f8f8] p-4 sm:grid-cols-2"><p className="section-kicker sm:col-span-2">Court and litigation details</p><TextField label="Court / tribunal" value={values.court_name} onChange={(v) => set("court_name", v)}/><TextField label="Court case reference" value={values.court_case_reference} onChange={(v) => set("court_case_reference", v)}/><TextField label="Proceeding stage" value={values.litigation_stage} onChange={(v) => set("litigation_stage", v)}/><TextArea label="Previous actions / orders" value={values.previous_actions} onChange={(v) => set("previous_actions", v)}/></section>}
      {values.legal_work_category_code === "CONTRACTS" && <section className="grid gap-4 rounded-2xl bg-[#f8f8f8] p-4 sm:grid-cols-2"><p className="section-kicker sm:col-span-2">Contract details</p><TextField label="Contract counterparty" value={values.contract_counterparty} onChange={(v) => set("contract_counterparty", v)}/><TextField label="Agreement version" value={values.contract_version} onChange={(v) => set("contract_version", v)}/><TextField label="Contract value (if applicable)" type="number" value={values.contract_value} onChange={(v) => set("contract_value", v)}/></section>}
      {values.legal_work_category_code === "LEGISLATION" && <section className="grid gap-4 rounded-2xl bg-[#f8f8f8] p-4 sm:grid-cols-2"><p className="section-kicker sm:col-span-2">Legislation and policy details</p><TextField label="Draft instrument" value={values.draft_instrument_name} onChange={(v) => set("draft_instrument_name", v)}/><TextField label="Current version" value={values.draft_instrument_version} onChange={(v) => set("draft_instrument_version", v)}/><TextArea label="Purpose of proposed change" value={values.proposed_change_purpose} onChange={(v) => set("proposed_change_purpose", v)}/><TextField label="Proposed effective date" type="date" value={values.proposed_effective_date} onChange={(v) => set("proposed_effective_date", v)}/></section>}
      <section className="rounded-2xl bg-[#f8f8f8] p-4"><p className="section-kicker">Incoming and outgoing correspondence</p><p className="mt-1 text-[11px] text-[#777b86]">Record correspondence metadata. Attachments remain access-controlled case documents.</p>{values.correspondence.map((item, index) => <div key={index} className="mt-4 grid gap-3 border-t border-[#e5e1d7] pt-4 sm:grid-cols-2"><TextField id={`case-field-correspondence.${index}.correspondence_date`} error={fieldErrors[`correspondence.${index}.correspondence_date`]} onBlur={() => validateField(`correspondence.${index}.correspondence_date`)} label="Correspondence date" type="date" value={item.correspondence_date} onChange={(v) => set("correspondence", values.correspondence.map((x, i) => i === index ? { ...x, correspondence_date: v } : x))}/><label className={label}>Direction<select className={field} value={item.direction} onChange={(e) => set("correspondence", values.correspondence.map((x, i) => i === index ? { ...x, direction: e.target.value as "INCOMING" | "OUTGOING" } : x))}><option value="INCOMING">Incoming</option><option value="OUTGOING">Outgoing</option></select></label><TextField id={`case-field-correspondence.${index}.sender`} error={fieldErrors[`correspondence.${index}.sender`]} onBlur={() => validateField(`correspondence.${index}.sender`)} label="Sender" value={item.sender} onChange={(v) => set("correspondence", values.correspondence.map((x, i) => i === index ? { ...x, sender: v } : x))}/><TextField id={`case-field-correspondence.${index}.recipient`} error={fieldErrors[`correspondence.${index}.recipient`]} onBlur={() => validateField(`correspondence.${index}.recipient`)} label="Recipient" value={item.recipient} onChange={(v) => set("correspondence", values.correspondence.map((x, i) => i === index ? { ...x, recipient: v } : x))}/><label className={label}>Channel<select className={field} value={item.channel} onChange={(e) => set("correspondence", values.correspondence.map((x, i) => i === index ? { ...x, channel: e.target.value } : x))}>{["EMAIL", "LETTER", "PORTAL", "PHONE", "MEETING", "OTHER"].map((channel) => <option key={channel} value={channel}>{channel.toLowerCase()}</option>)}</select></label><TextField label="Reference number" value={item.reference_number ?? ""} onChange={(v) => set("correspondence", values.correspondence.map((x, i) => i === index ? { ...x, reference_number: v } : x))}/><TextField id={`case-field-correspondence.${index}.subject`} error={fieldErrors[`correspondence.${index}.subject`]} onBlur={() => validateField(`correspondence.${index}.subject`)} label="Subject" value={item.subject} onChange={(v) => set("correspondence", values.correspondence.map((x, i) => i === index ? { ...x, subject: v } : x))}/><button type="button" className="text-left text-[11px] text-[#777b86] underline" onClick={() => set("correspondence", values.correspondence.filter((_, i) => i !== index))}>Remove correspondence</button></div>)}<button type="button" className="case-button case-button-ghost mt-3" onClick={() => set("correspondence", [...values.correspondence, { correspondence_date: "", direction: "INCOMING", sender: "", recipient: "", channel: "EMAIL", reference_number: "", subject: "", document_id: null }])}>+ Add correspondence</button></section>
      {record && <section className="rounded-2xl bg-[#f8f8f8] p-4"><p className="section-kicker">Supporting documents</p><div className="mt-4 grid gap-3 sm:grid-cols-2"><label className={label}>Document category<select className={field} value={fileCategory} onChange={(e) => setFileCategory(e.target.value)}>{[["REQUEST","Request"],["TAX_NOTICE","Tax notice"],["COURT","Court document"],["CONTRACT","Contract"],["LEGISLATION","Legislation"],["CORRESPONDENCE","Correspondence"],["EVIDENCE","Evidence"],["OTHER","Other"]].map(([code,name]) => <option key={code} value={code}>{name}</option>)}</select></label><TextField label="Document date" type="date" value={fileDate} onChange={setFileDate}/><TextField label="Source / sender" value={fileSource} onChange={setFileSource}/><label className={`${label} sm:col-span-2`}>Choose files<input id="case-field-files" aria-invalid={Boolean(fileError)} aria-describedby={fileError ? "case-error-files" : undefined} className={`${field} file:mr-3 file:border-0 file:bg-[#edf3ff] file:px-3 file:py-1.5 file:text-[10px] ${fileError ? "border-[#a84b40]" : ""}`} type="file" multiple accept="application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document,image/jpeg,image/png,text/plain" onChange={(e) => selectFiles(Array.from(e.target.files ?? []))}/>{fileError && <FieldError id="case-error-files" message={fileError}/>}</label><TextField label="Document description" value={fileDescription} onChange={setFileDescription} placeholder="Briefly describe the files"/></div><button type="button" disabled={!selectedFiles.length || submitting} onClick={() => void saveAndUpload()} className="case-button case-button-primary mt-3 disabled:opacity-50"><ActionLabel busy={busyAction === "upload"} busyText="Uploading documents…">Upload {selectedFiles.length || "selected"} document(s)</ActionLabel></button>{record.attachments.length > 0 && <ul className="mt-5 divide-y divide-[#e5e1d7] border-y border-[#e5e1d7]">{record.attachments.map((doc) => <li key={doc.id} className="flex flex-wrap items-center justify-between gap-3 py-3 text-[11px]"><span>{doc.original_filename}<span className="ml-2 text-[#85867f]">v{doc.version_number} · {doc.document_category.replaceAll("_", " ").toLowerCase()} · {Math.ceil(doc.size_bytes / 1024)} KB</span></span><button type="button" disabled={submitting} onClick={() => void removeDocument(doc.id)} className="text-[9px] font-semibold uppercase tracking-[.08em] text-[#913f36] underline disabled:opacity-50">Remove from draft</button></li>)}</ul>}</section>}
      {record && <section className="rounded-2xl bg-[#f8f8f8] p-4" aria-labelledby="case-document-links-title"><h4 id="case-document-links-title" className="font-serif text-lg text-[#17191c]">Linked supporting materials</h4><p className="mt-1 text-xs leading-5 text-[#777b86]">Add links to official laws, decisions or other online material. UMURAGE shows the website name automatically.</p><label className={label}>Supporting link (URL)<input className={field} value={linkUrl} type="url" maxLength={2048} onChange={(e) => { setLinkUrl(e.target.value); setLinkError(""); }} placeholder="Paste a web address, for example https://example.gov.rw/law"/></label>{linkError && <p role="alert" className="mt-3 text-xs text-[#913f36]">{linkError}</p>}<button type="button" disabled={submitting || !linkUrl.trim()} onClick={() => void saveDocumentLink()} className="case-button case-button-ghost mt-3 disabled:opacity-50">Add link</button>{record.document_links.length > 0 && <ul className="mt-4 divide-y divide-[#e5e1d7] border-y border-[#e5e1d7]">{record.document_links.map((item) => <li key={item.id} className="flex flex-wrap items-start justify-between gap-3 py-3 text-xs"><div className="min-w-0"><a href={item.url} target="_blank" rel="noopener noreferrer" className="font-medium text-[#17191c] underline decoration-[#aaa7a0] underline-offset-2">{domainName(item.url)}<span className="sr-only"> (opens in a new tab)</span></a><p className="mt-1 break-all text-[#777b86]">{item.url}</p></div></li>)}</ul>}</section>}
      {!record && <p className="rounded-xl bg-[#f8f3e7] px-3 py-3 text-[11px] text-[#725d34]">Save the draft before uploading files. The draft is created when you continue from Step 1.</p>}
    </div>}
    {step === 4 && <div className="mt-6 space-y-6">
      <section className="rounded-2xl bg-[#f8f8f8] p-5" aria-labelledby="case-assignment-title"><div className="mb-4"><h4 id="case-assignment-title" className="font-serif text-xl text-[#17191c]">Who will handle this case?</h4><p className="mt-1 text-sm leading-6 text-[#777b86]">Choose the Legal Officer who will work on the case and the Supervisor who will oversee that work. The person registering the case is recorded separately. These assignments do not approve the case.</p></div>{canAssign || canSelectInitialAssignments ? <div className="grid gap-4 sm:grid-cols-2"><label className={label}>Legal Officer<Combobox id="case-field-assigned_officer_id" aria-label="Legal Officer" aria-invalid={Boolean(fieldErrors.assigned_officer_id)} aria-describedby={fieldErrors.assigned_officer_id ? "case-error-assigned_officer_id" : undefined} value={values.assigned_officer_id} options={assignees.filter((a) => a.role === "ASSIGNED_STAFF").map((a) => ({ value: a.id, label: a.full_name }))} loading={assigneesLoading} onChange={(value) => set("assigned_officer_id", value)} placeholder="Choose a Legal Officer" searchPlaceholder="Search Legal Officers"/><FieldError id="case-error-assigned_officer_id" message={fieldErrors.assigned_officer_id}/></label><label className={label}>Supervising Officer<Combobox id="case-field-supervisor_id" aria-label="Supervising Officer" aria-invalid={Boolean(fieldErrors.supervisor_id)} aria-describedby={fieldErrors.supervisor_id ? "case-error-supervisor_id" : undefined} value={values.supervisor_id} options={assignees.filter((a) => a.role === "SUPERVISOR").map((a) => ({ value: a.id, label: a.full_name }))} loading={assigneesLoading} onChange={(value) => set("supervisor_id", value)} placeholder="Choose a Supervisor" searchPlaceholder="Search Supervisors"/><FieldError id="case-error-supervisor_id" message={fieldErrors.supervisor_id}/></label></div> : <p role="alert" className="rounded-xl bg-white px-4 py-3 text-sm text-[#743b34]">This step is available to the Legal Officer registering the case.</p>}</section>
      <div className="grid gap-6 lg:grid-cols-2"><section className="space-y-5">
      <ReviewBlock title="Requesting party and origin"><Detail label="Case source" value={values.source === "INTERNAL" ? "Internal RRA department" : `External ${values.submitter_type.toLowerCase()}`}/><Detail label="Requesting party" value={values.requesting_party_name || values.submitter_name}/><Detail label="Department / division" value={values.source === "INTERNAL" ? `${catalogues?.organizational_units.find((d) => d.id === values.requesting_department_id)?.name ?? ""}${values.division_id ? ` / ${catalogues?.organizational_units.find((d) => d.id === values.division_id)?.name ?? ""}` : ""}` : "External"}/><Detail label="Requesting officer" value={values.requesting_officer}/>{values.affected_parties.map((party, i) => <Detail key={i} label={`Affected party · ${(party.roles?.length ? party.roles : [party.role]).map((role) => role.toLowerCase().replaceAll("_", " ")).join(", ")}`} value={`${party.name}${party.identifier_type ? ` · ${party.identifier_type.replaceAll("_", " ")}` : ""}`}/>)}</ReviewBlock>
      <ReviewBlock title="Case subject"><Detail label="Title" value={values.title}/><Detail label="Background and facts" value={values.background_facts || values.description}/><Detail label="Main legal question" value={values.legal_question}/><Detail label="Assistance / expected deliverable" value={[values.requested_assistance, values.expected_deliverable].filter(Boolean).join(" · ")}/><Detail label="Previous actions" value={values.previous_actions}/><Detail label="Incoming reference" value={values.incoming_reference || values.internal_reference}/></ReviewBlock>
      <ReviewBlock title="Request classification"><Detail label="Category / request type" value={`${catalogues?.legal_work_categories.find((c) => c.code === values.legal_work_category_code)?.name ?? ""} · ${values.request_type}`}/><Detail label="Tax classification" value={values.tax_related ? `${catalogues?.tax_regimes.find((r) => r.code === values.tax_regime_code)?.name ?? ""}: ${catalogues?.tax_types.filter((t) => values.tax_type_codes.includes(t.code)).map((t) => t.name).join(", ") ?? ""}; periods ${values.tax_periods.join(", ")}` : "Not tax-related"}/><Detail label="Disputed tax amounts" value={values.tax_related ? [values.disputed_principal && `Principal ${values.disputed_principal}`, values.disputed_penalties && `Penalties ${values.disputed_penalties}`, values.disputed_interest && `Interest ${values.disputed_interest}`].filter(Boolean).join(" · ") + ` ${values.currency}` : "Not applicable"}/></ReviewBlock>
      <ReviewBlock title="Legal references and correspondence">{values.legal_sources.map((source, i) => <Detail key={i} label={`${source.reference_type.replaceAll("_", " ")} · ${source.law_or_regulation} ${source.article ?? ""}`} value={source.description || source.notes || "Suggested reference"}/>)}{values.correspondence.map((item, i) => <Detail key={i} label={`${item.direction} · ${item.correspondence_date}`} value={`${item.subject} · ${item.sender} · ${item.recipient}`}/>)}</ReviewBlock>
    </section><aside className="h-fit rounded-xl border border-[#e7e5e1] bg-[#f5f5f3] p-5"><p className="section-kicker">Registration & access</p><Detail label="Case Registrar" value={`${user.full_name} (you)`}/><Detail label="Assigned Legal Officer" value={values.assigned_officer_id ? (assignees.find((a) => a.id === values.assigned_officer_id)?.full_name ?? "Selected Legal Officer") : "Not selected"}/><Detail label="Supervising Officer" value={values.supervisor_id ? (assignees.find((a) => a.id === values.supervisor_id)?.full_name ?? "Selected Supervisor") : "Not selected"}/><Detail label="Supporting documents" value={`${record?.attachments.length ?? 0} file(s)`}/><p className="mt-5 border-t border-[#e1dfda] pt-4 text-[10px] leading-5 text-[#6e7169]">The case reference is assigned when registration succeeds. Assignment does not approve the case.</p></aside></div></div>}
    </div><div className="case-form-actions"><button type="button" disabled={step === 0 || submitting} onClick={() => { draftDirtyRef.current = true; draftChangeVersion.current += 1; setStep((v) => Math.max(0, v - 1)); }} className="case-button case-button-ghost" aria-label="Previous step">Previous</button><div><button type="button" onClick={() => void saveDraft()} disabled={submitting} className="case-button case-button-ghost"><ActionLabel busy={busyAction === "draft"} busyText="Saving draft…">Save draft</ActionLabel></button>{step < 4 ? <button type="button" disabled={submitting} onClick={() => void nextStep()} className="case-button case-button-primary disabled:opacity-50"><ActionLabel busy={busyAction === "continue"} busyText="Saving and continuing…">Continue <span aria-hidden="true">→</span></ActionLabel></button> : <button type="button" disabled={submitting} onClick={() => void submitRegistration()} className="case-button case-button-primary disabled:opacity-50"><ActionLabel busy={busyAction === "register"} busyText="Registering case…">Register case</ActionLabel></button>}</div></div>
    </section></div>;
}

function toValues(record: CaseRecord): CaseValues {
  return {
    ...emptyCase, ...record,
    legal_sources: Array.isArray(record.legal_sources) ? record.legal_sources : [], correspondence: Array.isArray(record.correspondence) ? record.correspondence : [],
    submitter_type: record.submitter_type ?? "", submitter_name: record.submitter_name ?? "", contact_person: record.contact_person ?? "", contact_person_position: record.contact_person_position ?? "", email: record.email ?? "", telephone: record.telephone ?? "", address: record.address ?? "", identification_reference: record.identification_reference ?? "",
    requesting_department_id: record.requesting_department_id ?? "", requesting_officer: record.requesting_officer ?? "", requesting_officer_position: record.requesting_officer_position ?? "", requesting_officer_email: record.requesting_officer_email ?? (record.officer_contact?.includes("@") ? record.officer_contact : ""), requesting_officer_telephone: record.requesting_officer_telephone ?? (record.officer_contact && !record.officer_contact.includes("@") ? record.officer_contact : ""), officer_contact: record.officer_contact ?? "", internal_reference: record.internal_reference ?? "", request_type: record.request_type ?? "", title: record.title ?? "", description: record.description ?? "", legal_question: record.legal_question ?? "", received_date: record.received_date ?? "", received_channel: record.received_channel ?? "", due_date: record.due_date ?? "",
    tax_type: record.tax_type ?? "", tax_topic: record.tax_topic ?? "", tax_period: record.tax_period ?? "", financial_year: record.financial_year ?? "", amount_in_dispute: record.amount_in_dispute ?? "", currency: record.currency ?? "RWF", tax_context: record.tax_context ?? "", requesting_party_name: record.requesting_party_name ?? "", division_id: record.division_id ?? "",
    legal_work_category_code: record.legal_work_category_code ?? "", request_type_code: record.request_type_code ?? "", other_request_explanation: record.other_request_explanation ?? "", background_facts: record.background_facts ?? "", additional_legal_questions: record.additional_legal_questions ?? [], requested_assistance: record.requested_assistance ?? "", expected_deliverable: record.expected_deliverable ?? "", previous_actions: record.previous_actions ?? "", incoming_reference: record.incoming_reference ?? "", affected_parties: (record.affected_parties ?? []).map(p => ({ ...p, contact_email: p.contact_email ?? "", contact_telephone: p.contact_telephone ?? "", identifier: p.identifier ?? "" })),
    tax_related: record.tax_related ?? false, tax_regime_code: record.tax_regime_code ?? "", tax_type_codes: record.tax_type_codes ?? [], tax_periods: record.tax_periods ?? (record.tax_period ? [record.tax_period] : []), transaction_reference: record.transaction_reference ?? "", disputed_principal: record.disputed_principal ?? "", disputed_penalties: record.disputed_penalties ?? "", disputed_interest: record.disputed_interest ?? "", assigned_officer_id: record.assigned_officer_id ?? "", supervisor_id: record.supervisor_id ?? "", priority: record.priority ?? "ROUTINE", priority_reason: record.priority_reason ?? "",
    statutory_deadline: record.statutory_deadline ?? "", deadline_basis: record.deadline_basis ?? "", triggering_event_date: record.triggering_event_date ?? "", deadline_verified_by: record.deadline_verified_by ?? "", hearing_date: record.hearing_date ?? "", internal_target_date: record.internal_target_date ?? "", confidentiality: record.confidentiality ?? "INTERNAL", privilege_reviewed: record.privilege_reviewed ?? false, legal_privileged: record.legal_privileged ?? false,
    continuation_of_case_id: record.continuation_of_case_id ?? "", other_related_case_references: record.other_related_case_references ?? [], court_name: record.court_name ?? "", court_case_reference: record.court_case_reference ?? "", litigation_stage: record.litigation_stage ?? "", contract_counterparty: record.contract_counterparty ?? "", contract_value: record.contract_value ?? "", contract_version: record.contract_version ?? "", draft_instrument_name: record.draft_instrument_name ?? "", draft_instrument_version: record.draft_instrument_version ?? "", proposed_change_purpose: record.proposed_change_purpose ?? "", proposed_effective_date: record.proposed_effective_date ?? "", tax_decision_date: record.tax_decision_date ?? "", objection_received_date: record.objection_received_date ?? "",
  };
}

function normalizeValues(input: Partial<CaseValues>): CaseValues {
  const value = { ...emptyCase, ...input };
  return {
    ...value,
    legal_sources: Array.isArray(value.legal_sources) ? value.legal_sources : [],
    affected_parties: Array.isArray(value.affected_parties) ? value.affected_parties : [],
    additional_legal_questions: Array.isArray(value.additional_legal_questions) ? value.additional_legal_questions : [],
    tax_type_codes: Array.isArray(value.tax_type_codes) ? value.tax_type_codes : [],
    tax_periods: Array.isArray(value.tax_periods) ? value.tax_periods : [],
    other_related_case_references: Array.isArray(value.other_related_case_references) ? value.other_related_case_references : [],
    correspondence: Array.isArray(value.correspondence) ? value.correspondence : [],
  };
}
function TextField({ label: title, value, onChange, type = "text", required = false, placeholder, id, error, onBlur }: { label: string; value: string; onChange: (value: string) => void; type?: string; required?: boolean; placeholder?: string; id?: string; error?: string; onBlur?: () => void }) { const errorId = id ? `${id}-error` : undefined; return <label className={label}>{title}{required && <span className="ml-1 text-[#2768f5]">*</span>}<input id={id} aria-invalid={Boolean(error)} aria-describedby={error ? errorId : undefined} className={`${field} ${error ? "border-[#a84b40] focus:border-[#a84b40] focus:ring-2 focus:ring-[#a84b40]/15" : ""}`} type={type} required={required} value={value} placeholder={placeholder} onBlur={onBlur} onChange={(e) => onChange(e.target.value)}/>{errorId && <FieldError id={errorId} message={error}/>}</label>; }
function TextArea({ label: title, value, onChange, required = false, id, error, onBlur }: { label: string; value: string; onChange: (value: string) => void; required?: boolean; id?: string; error?: string; onBlur?: () => void }) { const errorId = id ? `${id}-error` : undefined; return <label className={`${label} block`}>{title}{required && <span className="ml-1 text-[#2768f5]">*</span>}<textarea id={id} aria-invalid={Boolean(error)} aria-describedby={error ? errorId : undefined} className={`${field} min-h-24 resize-y ${error ? "border-[#a84b40] focus:border-[#a84b40] focus:ring-2 focus:ring-[#a84b40]/15" : ""}`} required={required} value={value} onBlur={onBlur} onChange={(e) => onChange(e.target.value)}/>{errorId && <FieldError id={errorId} message={error}/>}</label>; }
function Detail({ label: title, value }: { label: string; value: string | null | undefined }) { return <div className="mt-4"><p className="text-[9px] font-semibold uppercase tracking-[.1em] text-[#747970]">{title}</p><p className="mt-1 whitespace-pre-wrap text-[11px] leading-5 text-[#29322d]">{value || "Not recorded"}</p></div>; }
function DetailSection({ id, title, children }: { id?: string; title: string; children: React.ReactNode }) { return <section id={id} className="scroll-mt-24 rounded-xl border border-[#e7e5e1] bg-white p-4 sm:p-5"><h3 className="text-[13px] font-semibold">{title}</h3><div className="mt-3">{children}</div></section>; }
function caseStatusLabel(status: string, assignedOfficerName?: string | null) { const labels: Record<string, string> = { REGISTERED: "Registered", ASSIGNED: assignedOfficerName ? `Assigned to: ${assignedOfficerName}` : "Assigned", UNDER_REVIEW: "Under review", RETURNED_FOR_CORRECTION: "Returned for changes", COMPLETED: "Completed", DRAFT: "Draft" }; return labels[status] ?? status.replaceAll("_", " ").toLowerCase().replace(/^\w/, (letter) => letter.toUpperCase()); }
function ReviewBlock({ title, children }: { title: string; children: React.ReactNode }) { return <section className="border-t border-[#d8d4ca] pt-4"><h4 className="section-kicker">{title}</h4><div className="mt-1">{children}</div></section>; }

function CaseDocumentLinksManager({ record, user, onUpdate }: { record: CaseRecord; user: { id: string; role: string }; onUpdate: (record: CaseRecord) => void }) {
  const [url, setUrl] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [editingId, setEditingId] = useState("");
  const [editingUrl, setEditingUrl] = useState("");
  const canManage = user.role === "ADMIN" || (record.status === "DRAFT" && record.registrar_id === user.id) || (record.status !== "DRAFT" && record.assigned_officer_id === user.id);

  async function addLink() {
    if (!canManage) return;
    let parsed: URL;
    try { parsed = new URL(url.trim()); } catch { setError("Enter a valid web address starting with https://."); return; }
    if (!["http:", "https:"].includes(parsed.protocol) || parsed.username || parsed.password) { setError("Use a valid http or https link without embedded sign-in details."); return; }
    setBusy(true); setError("");
    try {
      onUpdate(await addCaseDocumentLink(record.id, { url: parsed.toString() }));
      setUrl("");
    } catch (cause) { setError(requestError(cause, "Unable to add this link") ?? "Unable to add this link."); }
    finally { setBusy(false); }
  }

  async function removeLink(id: string) {
    if (!canManage) return;
    setBusy(true); setError("");
    try { onUpdate(await removeCaseDocumentLink(record.id, id)); }
    catch (cause) { setError(requestError(cause, "Unable to remove this link") ?? "Unable to remove this link."); }
    finally { setBusy(false); }
  }

  async function saveLinkEdit(id: string) {
    if (!canManage) return;
    let parsed: URL;
    try { parsed = new URL(editingUrl.trim()); } catch { setError("Enter a valid web address starting with https://."); return; }
    if (!["http:", "https:"].includes(parsed.protocol) || parsed.username || parsed.password) { setError("Use a valid http or https link without embedded sign-in details."); return; }
    setBusy(true); setError("");
    try { onUpdate(await updateCaseDocumentLink(record.id, id, parsed.toString())); setEditingId(""); setEditingUrl(""); }
    catch (cause) { setError(requestError(cause, "Unable to update this link") ?? "Unable to update this link."); }
    finally { setBusy(false); }
  }

  if (!canManage && record.document_links.length === 0) return null;
  return <section className="mt-6 rounded-2xl bg-[#f2f2f3] p-5" aria-labelledby="case-visible-links-title">
    <h3 id="case-visible-links-title" className="font-serif text-xl text-[#17191c]">Linked supporting materials</h3>
    <p className="mt-1 text-xs text-[#626b70]">Only people authorized to access this case can see its links. ADMIN and the assigned Legal Officer can manage them.</p>
    {record.document_links.length > 0 ? <ul className="mt-3 divide-y divide-[#dedee0]">{record.document_links.map((item) => <li key={item.id} className="flex flex-wrap items-start justify-between gap-3 py-3"><div className="min-w-0"><a href={item.url} target="_blank" rel="noopener noreferrer" className="font-medium text-[#17191c] underline underline-offset-2">{domainName(item.url)}<span className="sr-only"> (opens in a new tab)</span></a><p className="mt-1 break-all text-xs text-[#626b70]">{item.url}</p></div>{canManage && <div className="flex gap-3"><button type="button" disabled={busy} onClick={() => { const next = window.prompt("Enter the updated supporting link URL", item.url); if (next?.trim()) void updateCaseDocumentLink(record.id, item.id, next.trim()).then(onUpdate).catch((cause) => setError(requestError(cause, "Unable to update this link") ?? "Unable to update this link.")); }} className="text-xs text-[#777b86] underline">Edit link</button><button type="button" disabled={busy} onClick={() => void removeLink(item.id)} className="text-xs text-[#777b86] underline">Remove link</button></div>}</li>)}</ul> : <p className="mt-3 text-sm text-[#626b70]">No supporting links have been added.</p>}
    {canManage && <div className="mt-4 grid gap-3 border-t border-[#dedee0] pt-4"><label className={label}>Supporting link (URL)<input className={field} type="url" value={url} maxLength={2048} onChange={(e) => { setUrl(e.target.value); setError(""); }} placeholder="Paste a web address, for example https://example.gov.rw/law"/></label>{error && <p role="alert" className="text-xs text-[#913f36]">{error}</p>}<div><button type="button" disabled={busy || !url.trim()} onClick={() => void addLink()} className="case-button case-button-ghost disabled:opacity-50">{busy ? "Saving…" : "Add link"}</button></div></div>}
  </section>;
}

function CaseDocumentExtractionPanel({ record, user, onUpdate }: { record: CaseRecord; user: { id: string; role: string }; onUpdate: (record: CaseRecord) => void }) {
  const [busyId, setBusyId] = useState("");
  const [error, setError] = useState("");
  const canRetry = user.role === "ADMIN" || record.assigned_officer_id === user.id || (record.status === "DRAFT" && record.registrar_id === user.id);
  if (!record.attachments.length) return null;

  async function retry(id: string) {
    setBusyId(id); setError("");
    try {
      const updated = await retryDocumentExtraction(record.id, id);
      onUpdate({ ...record, attachments: record.attachments.map((item) => item.id === id ? updated : item) });
    } catch (cause) { setError(requestError(cause, "Unable to retry document text extraction") ?? "Unable to retry document text extraction."); }
    finally { setBusyId(""); }
  }

  return <section className="mt-6 rounded-2xl border border-[#e7e5e1] bg-white p-5" aria-labelledby="case-extraction-title">
    <h3 id="case-extraction-title" className="font-serif text-xl text-[#17191c]">Document text search</h3>
    <p className="mt-1 text-xs leading-5 text-[#626b70]">Search compares only text successfully extracted from these files. It does not show document excerpts.</p>
    <ul className="mt-3 divide-y divide-[#e7e5e1]">{record.attachments.map((item) => <li key={item.id} className="flex flex-wrap items-center justify-between gap-3 py-3 text-xs"><div><p className="font-medium text-[#17191c]">{item.original_filename}</p><p className="mt-1 text-[#626b70]">Text extraction: {item.extraction_status.toLocaleLowerCase().replaceAll("_", " ")}{item.extraction_method ? ` · ${item.extraction_method.replaceAll("_", " ")}` : ""}</p>{item.extraction_error && <p className="mt-1 text-[#777b86]">{item.extraction_error}</p>}</div>{canRetry && item.extraction_status !== "COMPLETED" && <button type="button" disabled={busyId === item.id} onClick={() => void retry(item.id)} className="case-button case-button-ghost !px-3 !py-2">{busyId === item.id ? "Retrying…" : "Retry extraction"}</button>}</li>)}</ul>
    {error && <p role="alert" className="mt-2 text-xs text-[#913f36]">{error}</p>}
  </section>;
}
