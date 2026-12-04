"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { BookOpen, Search } from "lucide-react";
import { useEffect, useState } from "react";
import { searchLegalLibraryWithFacets, type LibrarySearchResponse, type LibrarySearchResult } from "@/features/legal-library/api";

const field = "min-h-12 rounded-2xl bg-[#f2f2f3] px-4 text-sm text-[#1E2428] outline-none transition focus:ring-2 focus:ring-[#1E2428]/25";
const applicabilityOptions = [
  { value: "IN_FORCE", label: "In force" },
  { value: "AMENDED_HISTORICAL", label: "Amended / Historical" },
  { value: "ALL_DOCUMENTS", label: "All documents" },
];

function documentBadge(result: LibrarySearchResult) {
  const document = result.document;
  const title = `${document.title} ${document.issuing_authority ?? ""} ${document.collection_category ?? ""}`.toLowerCase();
  if (/commissioner general|\bcg\b.*(rule|rul|instruction)|public ruling|service note/.test(title)) {
    return /instruction/.test(title) ? "INSTRUCTION" : "CG RULE";
  }
  if (/ministerial order|presidential order|prime minister order/.test(title) || ["ORDER", "DECREE"].includes(document.document_type)) return "ORDER";
  if (/judg(?:e)?ment|\brcom(?:aa)?\b|supreme court|court ruling/.test(title) || document.document_type === "JUDGMENT") return "CASE";
  if (result.result_type === "ARTICLE") return "ARTICLE";
  if (/\blaw\s+(?:no\.?|n[º°])\s*\d/.test(title) || /01_primary_tax_legislation|02_amendment_laws/.test(title)) return "LAW";
  if (document.document_type === "REGULATION") return "REGULATION";
  return document.document_type.replaceAll("_", " ");
}

export default function LegalLibraryPage() {
  const params = useSearchParams();
  const [query, setQuery] = useState(params.get("q") ?? "");
  const [applicability, setApplicability] = useState("IN_FORCE");
  const [taxDomain, setTaxDomain] = useState("");
  const [documentType, setDocumentType] = useState("");
  const [effectiveTaxYear, setEffectiveTaxYear] = useState("");
  const [results, setResults] = useState<LibrarySearchResult[]>([]);
  const [counts, setCounts] = useState<LibrarySearchResponse["applicability_counts"]>({ IN_FORCE: 0, AMENDED_HISTORICAL: 0, ALL_DOCUMENTS: 0 });
  const [loading, setLoading] = useState(false);
  const [searched, setSearched] = useState(false);
  const [error, setError] = useState("");

  async function runSearch(value = query, selectedApplicability = applicability, selectedTaxDomain = taxDomain, selectedDocumentType = documentType, selectedTaxYear = effectiveTaxYear) {
    setLoading(true); setError(""); setSearched(true);
    const filters = { applicability: selectedApplicability, tax_domain: selectedTaxDomain, document_type: selectedDocumentType, effective_tax_year: selectedTaxYear };
    try {
      let response = await searchLegalLibraryWithFacets(value, filters);
      setCounts(response.applicability_counts);
      // If this catalog has no records marked in force, use the available
      // documents instead of leaving staff on an empty screen by default.
      if (selectedApplicability === "IN_FORCE" && response.applicability_counts.IN_FORCE === 0 && response.applicability_counts.ALL_DOCUMENTS > 0) {
        setApplicability("ALL_DOCUMENTS");
        response = await searchLegalLibraryWithFacets(value, { ...filters, applicability: "ALL_DOCUMENTS" });
      }
      setResults(response.results);
    } catch { setError("The Legal Library could not be loaded. Please try again."); setResults([]); }
    finally { setLoading(false); }
  }

  useEffect(() => { const initialQuery = params.get("q") ?? ""; void runSearch(initialQuery); }, []);

  const visibleApplicabilityOptions = applicabilityOptions.filter((option) => counts[option.value as keyof typeof counts] > 0);

  return <div className="mx-auto max-w-6xl pb-12">
    <p className="section-kicker">Legal work / reference materials</p>
    <div className="mt-3 flex items-start gap-4"><span className="grid size-12 shrink-0 place-items-center rounded-2xl bg-[#f1ebdd]"><BookOpen className="size-5 text-[#1E2428]" aria-hidden="true"/></span><div><h2 className="font-serif text-4xl tracking-tight text-[#1E2428]">Legal Library</h2><p className="mt-2 max-w-2xl text-sm leading-6 text-[#626B70]">Search Rwandan laws and find individual articles.</p></div></div>
    <form className="mt-8 rounded-3xl bg-[#fbfaf7] p-5 sm:p-7" onSubmit={(event) => { event.preventDefault(); void runSearch(); }}>
      <label htmlFor="library-search" className="mb-2 block text-xs font-semibold uppercase tracking-wider text-[#626B70]">Search laws and articles</label>
      <div className="flex flex-col gap-3 sm:flex-row"><div className="relative min-w-0 flex-1"><Search className="absolute left-4 top-1/2 size-4 -translate-y-1/2 text-[#777b86]" aria-hidden="true"/><input id="library-search" className={`${field} w-full pl-11`} value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Try ‘tax laws’ or ‘Income Tax Law No. 027/2022’"/><button className="sr-only" type="submit">Search Legal Library</button></div><button type="submit" disabled={loading} className="case-button case-button-primary">{loading ? "Searching…" : "Search"}</button></div>
      <p className="mt-2 text-xs text-[#626B70]">Search a topic, law name, number, year, article number or words from a law.</p>
      <div className="mt-4 grid gap-3 md:grid-cols-3">
        <label className="grid gap-1 text-xs text-[#626B70]">Applicability<select aria-label="Applicability" className={field} value={visibleApplicabilityOptions.length ? applicability : ""} onChange={(event) => { setApplicability(event.target.value); void runSearch(query, event.target.value); }}>
          {visibleApplicabilityOptions.map((option) => <option key={option.value} value={option.value}>{option.label} ({counts[option.value as keyof typeof counts]})</option>)}
          {!visibleApplicabilityOptions.length && <option value="">No documents available</option>}
        </select></label>
        <label className="grid gap-1 text-xs text-[#626B70]">Tax domain<select aria-label="Tax Domain" className={field} value={taxDomain} onChange={(event) => { setTaxDomain(event.target.value); void runSearch(query, applicability, event.target.value, documentType); }}><option value="">All Tax Domains</option><option value="INCOME_TAX">Income Tax</option><option value="VAT_EXEMPTIONS">VAT &amp; Exemptions</option><option value="TAX_PROCEDURES_FEES">Tax Procedures &amp; Fees</option><option value="EXCISE_SPECIAL_LEVIES">Excise &amp; Special Levies</option><option value="CUSTOMS_INTERNATIONAL">Customs &amp; International</option></select></label>
        <label className="grid gap-1 text-xs text-[#626B70]">Document type<select aria-label="Document Type" className={field} value={documentType} onChange={(event) => { setDocumentType(event.target.value); void runSearch(query, applicability, taxDomain, event.target.value); }}><option value="">All Types</option><option value="PRIMARY_AMENDING_LAWS">Primary &amp; Amending Laws</option><option value="ORDERS">Ministerial &amp; Presidential Orders</option><option value="CG_RULES_RULINGS_INSTRUCTIONS">CG Rules, Rulings &amp; Instructions</option><option value="COURT_JUDGMENTS_GUIDES">Court Judgments &amp; Guides</option></select></label>
      </div>
      <details className="mt-4 rounded-2xl border border-[#e8e5df] bg-white/70 p-4"><summary className="cursor-pointer text-sm font-medium text-[#1E2428]">Advanced filters</summary>
        <label className="mt-4 grid max-w-sm gap-1 text-xs text-[#626B70]">Effective in Tax Year<input aria-label="Effective in Tax Year" className={field} inputMode="numeric" value={effectiveTaxYear} onChange={(event) => { const year = event.target.value.replace(/\D/g, "").slice(0, 4); setEffectiveTaxYear(year); void runSearch(query, applicability, taxDomain, documentType, year); }} placeholder="Any tax year"/></label>
        <p className="mt-2 text-xs text-[#626B70]">Matches documents with a recorded effective date in that calendar year.</p>
      </details>
    </form>
    <div className="mt-8 flex items-center justify-between"><h3 className="font-serif text-2xl text-[#1E2428]">{searched ? "Search results" : "Browse the library"}</h3>{searched && <span className="text-xs text-[#626B70]">{results.length} result{results.length === 1 ? "" : "s"}</span>}</div>
    {error && <p role="alert" className="mt-4 rounded-2xl bg-[#f8ece9] p-4 text-sm text-[#823f35]">{error}</p>}
    {loading && <p role="status" className="mt-4 text-sm text-[#626B70]">Loading laws and articles…</p>}
    {searched && !loading && !error && results.length === 0 && <div className="mt-4 rounded-3xl bg-[#fbfaf7] px-6 py-12 text-center"><BookOpen className="mx-auto size-8 text-[#777b86]" aria-hidden="true"/><h4 className="mt-4 font-serif text-xl text-[#1E2428]">No matching laws or articles</h4><p className="mt-2 text-sm text-[#626B70]">Try a shorter search, like “tax laws”, or enter a law number such as “027/2022”.</p></div>}
    <div className="mt-4 space-y-3">{results.map((result, index) => <article key={`${result.result_type}-${result.article?.id ?? result.document.id}-${index}`} className="rounded-2xl border border-[#e8e5df] bg-white p-5 sm:p-6"><div className="flex flex-wrap items-start justify-between gap-3"><div><div className="flex flex-wrap gap-2"><span className="rounded-full bg-[#f2f2f3] px-3 py-1 text-[10px] font-semibold uppercase tracking-wider text-[#626B70]">{documentBadge(result)}</span><span className="rounded-full bg-[#f1ebdd] px-3 py-1 text-[10px] font-semibold text-[#554936]">{result.document.legal_status.replaceAll("_", " ")}</span>{result.exact_reference_match && <span className="rounded-full bg-[#eaf3ee] px-3 py-1 text-[10px] font-semibold text-[#287A58]">Exact law number</span>}</div><h4 className="mt-3 font-serif text-xl text-[#1E2428]">{result.article ? `Article ${result.article.article_number}${result.article.heading ? ` — ${result.article.heading}` : ""}` : result.document.title || result.document.suggested_title || result.document.original_filename}</h4><p className="mt-1 text-sm text-[#626B70]">{result.document.title || result.document.suggested_title || result.document.original_filename}{result.document.instrument_number ? ` · ${result.document.instrument_number}` : ""}{result.document.year ? ` · ${result.document.year}` : ""}</p></div><Link href={`/legal-library/${result.document.id}${result.article ? `?article=${result.article.id}&q=${encodeURIComponent(query)}` : `?q=${encodeURIComponent(query)}`}`} className="case-button case-button-ghost">{result.article ? "Open article" : "Open document"}<span aria-hidden="true"> →</span></Link></div>{result.excerpt && <p className="mt-4 max-w-4xl whitespace-pre-line border-l-2 border-[#287A58]/40 pl-4 text-sm leading-6 text-[#41484c]">{result.excerpt}{result.document.extraction_method?.includes("ocr") && <span className="mt-2 block text-xs text-[#626B70]">OCR text: check the original PDF for exact wording.</span>}</p>}{result.article && result.article.verification_status !== "VERIFIED" && <p className="mt-3 text-xs text-[#626B70]">Article text is extracted and still needs checking against the source PDF.</p>}</article>)}</div>
  </div>;
}
