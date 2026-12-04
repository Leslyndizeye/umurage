import { apiFetch, apiRequest } from "@/lib/api";

export interface LibraryArticle {
  id: string;
  document_id: string;
  article_number: string;
  heading: string | null;
  text: string;
  detailed_description: string | null;
  chapter_or_section: string | null;
  page_number: number | null;
  language: string | null;
  verification_status: "DRAFT" | "NEEDS_REVIEW" | "VERIFIED";
  is_archived: boolean;
  sort_order: number;
  created_at: string;
  updated_at: string;
}

export interface LibraryDocument {
  id: string;
  title: string;
  suggested_title: string | null;
  instrument_number: string | null;
  year: number | null;
  document_type: string;
  enacted_date: string | null;
  publication_date: string | null;
  effective_date: string | null;
  gazette_reference: string | null;
  issuing_authority: string | null;
  language: string | null;
  available_languages: string[];
  english_text: string | null;
  english_text_status: "AVAILABLE" | "NOT_AVAILABLE" | "REVIEW_REQUIRED" | "UNKNOWN";
  collection_category: string | null;
  legal_domain: string | null;
  legal_status: string;
  source_url: string | null;
  original_filename: string;
  size_bytes: number;
  extraction_status: "PENDING" | "COMPLETED" | "FAILED";
  extraction_method: string | null;
  extraction_error: string | null;
  import_status: "PENDING_REVIEW" | "PUBLISHED";
  is_archived: boolean;
  previous_version_id: string | null;
  created_at: string;
  updated_at: string;
  article_count: number;
  articles: LibraryArticle[];
}

export interface LibrarySearchResult {
  result_type: "DOCUMENT" | "ARTICLE";
  document: LibraryDocument;
  article: LibraryArticle | null;
  excerpt: string;
  exact_reference_match: boolean;
}

export interface LibrarySearchResponse {
  results: LibrarySearchResult[];
  applicability_counts: { IN_FORCE: number; AMENDED_HISTORICAL: number; ALL_DOCUMENTS: number };
}

export interface LibraryRelatedDocument {
  id: string;
  title: string;
  instrument_number: string | null;
  year: number | null;
  language: string | null;
  legal_status: string;
  import_status: string;
  is_archived: boolean;
  relation_type: string;
}

export interface LibraryImport {
  id: string;
  filename: string;
  import_type: string;
  status: string;
  summary: Record<string, number>;
  created_at: string;
  items: { id: string; filename: string; status: string; message: string | null; document_id: string | null; source_url: string | null; sha256: string | null; source_metadata: Record<string, unknown> }[];
}

export function searchLegalLibraryWithFacets(query: string, filters: { document_type?: string; legal_status?: string; applicability?: string; tax_domain?: string; effective_tax_year?: string; collection_category?: string; year?: string; language?: string; published_after?: string; published_before?: string; effective_after?: string; effective_before?: string; published_only?: boolean } = {}) {
  const params = new URLSearchParams();
  if (query.trim()) params.set("q", query.trim());
  for (const [key, value] of Object.entries(filters)) if (value) params.set(key, String(value));
  return apiRequest<LibrarySearchResponse>(`/api/legal-library/search?${params.toString()}`);
}

export async function searchLegalLibrary(query: string, filters: Parameters<typeof searchLegalLibraryWithFacets>[1] = {}) {
  return (await searchLegalLibraryWithFacets(query, filters)).results;
}

export const getLibraryDocument = (id: string) => apiRequest<LibraryDocument>(`/api/legal-library/documents/${id}`);
export const getLibraryRelations = (id: string) => apiRequest<LibraryRelatedDocument[]>(`/api/legal-library/documents/${id}/relations`);
export const createLibraryRelation = (id: string, relatedDocumentId: string, relationType: string) => apiRequest<LibraryRelatedDocument>(`/api/legal-library/admin/documents/${id}/relations`, { method: "POST", body: JSON.stringify({ related_document_id: relatedDocumentId, relation_type: relationType }) });
export async function getLibraryPdf(id: string, download = false): Promise<Blob> {
  const response = await apiFetch(`/api/legal-library/documents/${id}/file?download=${download}`);
  if (!response.ok) throw new Error(`The original PDF could not be loaded (${response.status}).`);
  return response.blob();
}
export const getAdminLibraryDocuments = (q = "") => apiRequest<LibraryDocument[]>(`/api/legal-library/admin/documents?q=${encodeURIComponent(q)}`);
export const getLibraryImports = () => apiRequest<LibraryImport[]>("/api/legal-library/admin/imports");
export const updateLibraryDocument = (id: string, body: Record<string, unknown>) => apiRequest<LibraryDocument>(`/api/legal-library/admin/documents/${id}`, { method: "PATCH", body: JSON.stringify(body) });
export const archiveLibraryDocument = (id: string, restore = false) => apiRequest<LibraryDocument>(`/api/legal-library/admin/documents/${id}/archive?restore=${restore}`, { method: "POST" });
export const addLibraryArticle = (id: string, body: Record<string, unknown>) => apiRequest<LibraryArticle>(`/api/legal-library/admin/documents/${id}/articles`, { method: "POST", body: JSON.stringify(body) });
export const updateLibraryArticle = (id: string, body: Record<string, unknown>) => apiRequest<LibraryArticle>(`/api/legal-library/admin/articles/${id}`, { method: "PATCH", body: JSON.stringify(body) });
export const archiveLibraryArticle = (id: string, restore = false) => apiRequest<LibraryArticle>(`/api/legal-library/admin/articles/${id}/archive?restore=${restore}`, { method: "POST" });
export const retryLibraryExtraction = (id: string) => apiRequest<LibraryDocument>(`/api/legal-library/admin/documents/${id}/extract`, { method: "POST" });

export async function uploadLibraryFile(file: File, mode: "pdf" | "zip", previousVersionId?: string) {
  const form = new FormData();
  form.append("file", file);
  const suffix = mode === "zip" ? "zip" : `pdf${previousVersionId ? `?previous_version_id=${encodeURIComponent(previousVersionId)}` : ""}`;
  return apiRequest<LibraryImport>(`/api/legal-library/admin/import/${suffix}`, { method: "POST", body: form });
}
