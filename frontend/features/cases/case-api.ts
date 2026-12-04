import { apiFetch, apiRequest } from "@/lib/api";

export interface LegalSource { id?: string; law_or_regulation: string; reference_type: "LEGISLATION" | "REGULATION" | "JUDGMENT" | "OPINION" | "OTHER"; article?: string; description?: string; notes?: string; library_document_id?: string | null; library_article_id?: string | null; manually_added?: boolean; exact_text?: string | null; summary?: string | null; source_url?: string | null; language?: string | null; additional_notes?: string | null; verified_by_id?: string | null; verified_at?: string | null }
export interface CaseDocument { id: string; original_filename: string; content_type: string; size_bytes: number; description: string | null; document_category: string; document_date: string | null; source_party: string | null; version_number: number; extraction_status: "PENDING" | "COMPLETED" | "FAILED"; extraction_method: string | null; extraction_error: string | null; extraction_attempted_at: string | null; created_at: string }
export interface CaseDocumentLink { id: string; title: string; url: string; description: string | null; added_by_id: string; created_at: string }
export interface CaseParty { id?: string; role: string; roles?: string[]; name: string; party_type: "INDIVIDUAL" | "ORGANISATION"; contact_email: string | null; contact_telephone: string | null; identifier: string | null; identifier_type?: "TIN" | "NATIONAL_ID" | "PASSPORT" | "COMPANY_REGISTRATION" | "OTHER" | null }
export interface CaseCorrespondence { id?: string; correspondence_date: string; direction: "INCOMING" | "OUTGOING"; sender: string; recipient: string; channel: string; reference_number: string; subject: string; document_id: string | null; responsible_staff_id?: string }
export interface CaseActivity { id: string; actor_id: string; event_type: string; details: Record<string, string>; created_at: string }
export interface LegalOpinionSections { legal_framework: string; legal_analysis: string; conclusion: string; recommendations: string }
export interface LegalOpinionVersion { id: string; case_id: string; version_number: number; body: string; sections?: Partial<LegalOpinionSections>; created_by_id: string; created_at: string }
export interface CaseReview { id: string; stage: string; action: string; actor_id: string; opinion_version_id: string | null; comment: string | null; signed_document_version?: number | null; signed_document_hash?: string | null; signature_version?: number | null; created_at: string }
export interface LegalOfficerDraft { id: string; reference: string | null; title: string; status: string; workflow_stage: string | null; registration_step: number; updated_at: string; draft_type: "REGISTRATION" | "LEGAL_OPINION" | "RETURNED"; draft_label: string; has_saved_opinion: boolean; href: string }
export interface CatalogueUnit { id: string; name: string; code: string | null; is_sample: boolean; unit_type: string; parent_id: string | null; verification_status: string }
export interface CatalogueRequestType { code: string; category_code: string; name: string; is_other: boolean }
export interface CatalogueCategory { code: string; name: string; is_other: boolean; verification_status: string }
export interface CatalogueTaxRegime { code: string; name: string; tax_types: { code: string; name: string }[] }
export interface CaseRecord {
  id: string; reference: string | null; status: string; workflow_stage: string | null; record_origin?: "WORKFLOW" | "HISTORICAL"; historical_status?: "RESPONSE_RECORDED" | "VERIFICATION_REQUIRED" | null; historical_evidence?: { description?: string; status?: string }[]; registrar_name?: string | null; assigned_officer_name?: string | null; source: "EXTERNAL" | "INTERNAL";
  registration_step: number;
  version: number;
  submitter_type: "INDIVIDUAL" | "ORGANISATION" | null; submitter_name: string | null; contact_person: string | null; contact_person_position: string | null;
  email: string | null; telephone: string | null; address: string | null; identification_reference: string | null;
  requesting_department_id: string | null; requesting_officer: string | null; requesting_officer_position: string | null; requesting_officer_email: string | null; requesting_officer_telephone: string | null; officer_contact: string | null; internal_reference: string | null;
  request_type: string; title: string; description: string; legal_question: string; received_date: string | null; received_channel: string | null; due_date: string | null;
  tax_type: string | null; tax_topic: string | null; tax_period: string | null; financial_year: string | null;
  amount_in_dispute: string | null; currency: string | null; tax_context: string | null; registrar_id: string;
  assigned_officer_id: string | null; supervisor_id: string | null; created_at: string; updated_at: string; submitted_at: string | null;
  legal_sources: LegalSource[]; attachments: CaseDocument[]; document_links: CaseDocumentLink[];
  requesting_party_name: string | null; division_id: string | null; legal_work_category_code: string | null; request_type_code: string | null;
  other_request_explanation: string | null; background_facts: string | null; additional_legal_questions: string[]; requested_assistance: string | null;
  expected_deliverable: string | null; previous_actions: string | null; incoming_reference: string | null; affected_parties: CaseParty[];
  tax_related: boolean; tax_regime_code: string | null; tax_type_codes: string[]; tax_periods: string[]; transaction_reference: string | null;
  disputed_principal: string | null; disputed_penalties: string | null; disputed_interest: string | null; priority: string; priority_reason: string | null;
  statutory_deadline: string | null; deadline_basis: string | null; triggering_event_date: string | null; deadline_verified_by: string | null;
  hearing_date: string | null; internal_target_date: string | null; confidentiality: string; privilege_reviewed: boolean; legal_privileged: boolean;
  continuation_of_case_id: string | null; other_related_case_references: string[];
  court_name: string | null; court_case_reference: string | null; litigation_stage: string | null; contract_counterparty: string | null;
  contract_value: string | null; contract_version: string | null; draft_instrument_name: string | null; draft_instrument_version: string | null;
  proposed_change_purpose: string | null; proposed_effective_date: string | null; tax_decision_date: string | null; objection_received_date: string | null;
  correspondence: CaseCorrespondence[]; activities: CaseActivity[];
}
export interface CaseValues {
  source: "EXTERNAL" | "INTERNAL"; submitter_type: "INDIVIDUAL" | "ORGANISATION" | ""; submitter_name: string; contact_person: string; contact_person_position: string;
  email: string; telephone: string; address: string; identification_reference: string; requesting_department_id: string;
  requesting_officer: string; requesting_officer_position: string; requesting_officer_email: string; requesting_officer_telephone: string; officer_contact: string; internal_reference: string; request_type: string; title: string;
  description: string; legal_question: string; received_date: string; received_channel: string; due_date: string; tax_type: string; tax_topic: string;
  tax_period: string; financial_year: string; amount_in_dispute: string; currency: string; tax_context: string; legal_sources: LegalSource[];
  requesting_party_name: string; division_id: string; legal_work_category_code: string; request_type_code: string; other_request_explanation: string;
  background_facts: string; additional_legal_questions: string[]; requested_assistance: string; expected_deliverable: string; previous_actions: string;
  incoming_reference: string; affected_parties: CaseParty[]; tax_related: boolean; tax_regime_code: string; tax_type_codes: string[]; tax_periods: string[];
  assigned_officer_id: string; supervisor_id: string;
  transaction_reference: string; disputed_principal: string; disputed_penalties: string; disputed_interest: string; priority: string; priority_reason: string;
  statutory_deadline: string; deadline_basis: string; triggering_event_date: string; deadline_verified_by: string; hearing_date: string; internal_target_date: string;
  confidentiality: string; privilege_reviewed: boolean; legal_privileged: boolean; continuation_of_case_id: string; other_related_case_references: string[];
  court_name: string; court_case_reference: string; litigation_stage: string; contract_counterparty: string; contract_value: string; contract_version: string;
  draft_instrument_name: string; draft_instrument_version: string; proposed_change_purpose: string; proposed_effective_date: string; tax_decision_date: string;
  objection_received_date: string; correspondence: CaseCorrespondence[];
}
export interface Catalogues { request_types: CatalogueRequestType[]; legal_work_categories: CatalogueCategory[]; tax_types: { code: string; regime_code: string; name: string }[]; tax_regimes: CatalogueTaxRegime[]; tax_topics: string[]; departments: CatalogueUnit[]; organizational_units: CatalogueUnit[]; catalogue_notice: string }
export interface Assignee { id: string; full_name: string; role: string; department_id: string | null }

/** Older drafts and partial backend responses may predate collection fields. */
function normalizeCase(record: CaseRecord): CaseRecord {
  const value = (record && typeof record === "object" ? record : {}) as CaseRecord;
  return {
    ...value,
    legal_sources: Array.isArray(value.legal_sources) ? value.legal_sources : [],
    attachments: Array.isArray(value.attachments) ? value.attachments : [],
    document_links: Array.isArray(value.document_links) ? value.document_links : [],
    affected_parties: Array.isArray(value.affected_parties) ? value.affected_parties : [],
    correspondence: Array.isArray(value.correspondence) ? value.correspondence : [],
    activities: Array.isArray(value.activities) ? value.activities : [],
    additional_legal_questions: Array.isArray(value.additional_legal_questions) ? value.additional_legal_questions : [],
    tax_type_codes: Array.isArray(value.tax_type_codes) ? value.tax_type_codes : [],
    tax_periods: Array.isArray(value.tax_periods) ? value.tax_periods : [],
    other_related_case_references: Array.isArray(value.other_related_case_references) ? value.other_related_case_references : [],
  };
}

const caseRequest = async (path: string, options?: RequestInit) => normalizeCase(await apiRequest<CaseRecord>(path, options));
const normalizeCatalogue = (data: Catalogues): Catalogues => ({
  ...data,
  request_types: Array.isArray(data?.request_types) ? data.request_types : [],
  legal_work_categories: Array.isArray(data?.legal_work_categories) ? data.legal_work_categories : [],
  tax_types: Array.isArray(data?.tax_types) ? data.tax_types : [],
  tax_regimes: Array.isArray(data?.tax_regimes) ? data.tax_regimes.map((regime) => ({ ...regime, tax_types: Array.isArray(regime.tax_types) ? regime.tax_types : [] })) : [],
  tax_topics: Array.isArray(data?.tax_topics) ? data.tax_topics : [],
  departments: Array.isArray(data?.departments) ? data.departments : [],
  organizational_units: Array.isArray(data?.organizational_units) ? data.organizational_units : [],
});

export const emptyCase: CaseValues = {
  source: "EXTERNAL", submitter_type: "", submitter_name: "", contact_person: "", contact_person_position: "", email: "", telephone: "", address: "", identification_reference: "",
  requesting_department_id: "", requesting_officer: "", requesting_officer_position: "", requesting_officer_email: "", requesting_officer_telephone: "", officer_contact: "", internal_reference: "", request_type: "", title: "", description: "", legal_question: "",
  received_date: "", received_channel: "", due_date: "", tax_type: "", tax_topic: "", tax_period: "", financial_year: "", amount_in_dispute: "", currency: "RWF", tax_context: "", legal_sources: [],
  requesting_party_name: "", division_id: "", legal_work_category_code: "", request_type_code: "", other_request_explanation: "", background_facts: "",
  additional_legal_questions: [], requested_assistance: "", expected_deliverable: "", previous_actions: "", incoming_reference: "", affected_parties: [],
  tax_related: false, tax_regime_code: "", tax_type_codes: [], tax_periods: [], transaction_reference: "", disputed_principal: "", disputed_penalties: "", disputed_interest: "", assigned_officer_id: "", supervisor_id: "",
  priority: "ROUTINE", priority_reason: "", statutory_deadline: "", deadline_basis: "", triggering_event_date: "", deadline_verified_by: "",
  hearing_date: "", internal_target_date: "", confidentiality: "INTERNAL", privilege_reviewed: false, legal_privileged: false,
  continuation_of_case_id: "", other_related_case_references: [],
  court_name: "", court_case_reference: "", litigation_stage: "", contract_counterparty: "", contract_value: "", contract_version: "",
  draft_instrument_name: "", draft_instrument_version: "", proposed_change_purpose: "", proposed_effective_date: "", tax_decision_date: "", objection_received_date: "", correspondence: [],
};

function body(values: CaseValues, registrationStep = 0, expectedVersion?: number) {
  // These fields are non-null strings in CaseInput. A draft can be created
  // before request type selection, so preserve empty strings for the API.
  const requiredStringFields = new Set(["request_type", "title", "description", "legal_question"]);
  return { ...Object.fromEntries(Object.entries(values).map(([key, value]) => [
    key,
    value === "" && !requiredStringFields.has(key) ? null : value,
  ])), registration_step: registrationStep, ...(expectedVersion === undefined ? {} : { expected_version: expectedVersion }) };
}
export const getCatalogues = async () => normalizeCatalogue(await apiRequest<Catalogues>("/api/cases/catalogues"));
export const getCases = async (q = "", source = "", state = "", scope = "") => {
  const params = new URLSearchParams(); if (q) params.set("q", q); if (source) params.set("source", source); if (state) params.set("state", state); if (scope) params.set("scope", scope);
  const records = await apiRequest<CaseRecord[] | null>(`/api/cases${params.size ? `?${params.toString()}` : ""}`);
  return Array.isArray(records) ? records.filter(Boolean).map(normalizeCase) : [];
};
export const getLegalOfficerDrafts = async () => {
  const drafts = await apiRequest<LegalOfficerDraft[] | null>("/api/cases/drafts");
  return Array.isArray(drafts) ? drafts.filter(Boolean).map((draft) => ({
    ...draft,
    title: typeof draft.title === "string" ? draft.title : "",
    registration_step: Number.isFinite(draft.registration_step) ? draft.registration_step : 0,
  })) : [];
};
export const getCase = async (id: string) => normalizeCase(await apiRequest<CaseRecord>(`/api/cases/${id}`));
export const deleteCase = (id: string) => apiRequest<void>(`/api/cases/${id}`, { method: "DELETE" });
export const deleteAdminCase = (id: string) => apiRequest<void>(`/api/admin/cases/${id}`, { method: "DELETE" });
export const createCase = (values: CaseValues, step = 0) => caseRequest("/api/cases", { method: "POST", body: JSON.stringify(body(values, step)) });
export const updateCase = (id: string, values: CaseValues, step = 0, expectedVersion?: number) => caseRequest(`/api/cases/${id}`, { method: "PATCH", body: JSON.stringify(body(values, step, expectedVersion)) });
export const submitCase = (id: string) => caseRequest(`/api/cases/${id}/submit`, { method: "POST" });
export const getAssignees = () => apiRequest<Assignee[]>("/api/cases/assignees");
export const assignCase = (id: string, assigned_officer_id: string, supervisor_id: string) => caseRequest(`/api/cases/${id}/assignment`, { method: "POST", body: JSON.stringify({ assigned_officer_id, supervisor_id }) });
export const getOpinionVersions = (id: string) => apiRequest<LegalOpinionVersion[]>(`/api/cases/${id}/opinion`);
export const saveOpinionVersion = (id: string, sections: LegalOpinionSections) => apiRequest<LegalOpinionVersion>(`/api/cases/${id}/opinion`, { method: "PUT", body: JSON.stringify(sections) });
export const submitOpinion = (id: string) => caseRequest(`/api/cases/${id}/opinion/submit`, { method: "POST" });
export const getCaseReviews = (id: string) => apiRequest<CaseReview[]>(`/api/cases/${id}/reviews`);
export const submitApprovalAction = (id: string, action: "APPROVE" | "RETURN_FOR_CORRECTION" | "SIGN", comment?: string) => caseRequest(`/api/cases/${id}/approval-action`, { method: "POST", body: JSON.stringify({ action, comment }) });
export interface SignatureStatus { configured: boolean; version: number | null; updated_at: string | null; content_type: string | null }
export const getSigningSignature = () => apiRequest<SignatureStatus>("/api/auth/me/signature");
export async function saveSigningSignature(file: File) {
  const form = new FormData(); form.append("file", file);
  return apiRequest<SignatureStatus>("/api/auth/me/signature", { method: "PUT", body: form });
}
export interface RelatedLegalMaterial { document_id: string; article_id: string; document_title: string; instrument_number: string | null; article_number: string; heading: string | null; excerpt: string; language: string | null; legal_status: string; source_url: string | null; score: number }
export const searchLegalMaterialsForCase = async (id: string) => {
  const response = await apiRequest<{ legal_materials: RelatedLegalMaterial[] }>("/api/cases/related/search", { method: "POST", body: JSON.stringify({ case_id: id }) });
  return response.legal_materials;
};
export const addVerifiedLegalSource = (id: string, source: LegalSource) => apiRequest<LegalSource>(`/api/cases/${id}/legal-sources`, { method: "POST", body: JSON.stringify(source) });
export async function uploadDocument(id: string, file: File, description: string, documentCategory: string, documentDate: string, sourceParty: string) {
  const data = new FormData(); data.append("file", file); data.append("description", description); data.append("document_category", documentCategory); if (documentDate) data.append("document_date", documentDate); if (sourceParty) data.append("source_party", sourceParty);
  return caseRequest(`/api/cases/${id}/documents`, { method: "POST", body: data });
}
export async function uploadDocuments(id: string, files: File[], description: string, documentCategory: string, documentDate: string, sourceParty: string) {
  const data = new FormData();
  for (const file of files) data.append("files", file);
  data.append("description", description); data.append("document_category", documentCategory);
  if (documentDate) data.append("document_date", documentDate);
  if (sourceParty) data.append("source_party", sourceParty);
  return caseRequest(`/api/cases/${id}/documents/bulk`, { method: "POST", body: data });
}
export const addCaseDocumentLink = (id: string, link: { url: string }) => caseRequest(`/api/cases/${id}/document-links`, { method: "POST", body: JSON.stringify(link) });
export const updateCaseDocumentLink = (id: string, linkId: string, url: string) => caseRequest(`/api/cases/${id}/document-links/${linkId}`, { method: "PATCH", body: JSON.stringify({ url }) });
export const removeCaseDocumentLink = (id: string, linkId: string) => caseRequest(`/api/cases/${id}/document-links/${linkId}`, { method: "DELETE" });
export async function downloadDocument(caseId: string, documentId: string, filename: string) {
  const blob = await getDocumentBlob(caseId, documentId);
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a"); anchor.href = url; anchor.download = filename; anchor.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
export async function getDocumentBlob(caseId: string, documentId: string): Promise<Blob> {
  const response = await apiFetch(`/api/cases/${caseId}/documents/${documentId}`);
  if (!response.ok) throw new Error("Unable to retrieve this confidential document");
  return response.blob();
}
export const deleteDocument = (caseId: string, documentId: string) => apiRequest<void>(`/api/cases/${caseId}/documents/${documentId}`, { method: "DELETE" });
export const retryDocumentExtraction = (caseId: string, documentId: string) => apiRequest<CaseDocument>(`/api/cases/${caseId}/documents/${documentId}/extract`, { method: "POST" });
