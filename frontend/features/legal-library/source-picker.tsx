"use client";

import { useState } from "react";
import { Search } from "lucide-react";

import { searchLegalLibrary, type LibrarySearchResult } from "@/features/legal-library/api";
import type { LegalSource } from "@/features/cases/case-api";

type Props = { onSelect: (source: LegalSource) => void };

export function LegalLibrarySourcePicker({ onSelect }: Props) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<LibrarySearchResult[]>([]);
  const [searched, setSearched] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function search() {
    if (!query.trim()) {
      setError("Enter a law name, number or article to search.");
      return;
    }
    setLoading(true);
    setError("");
    setSearched(true);
    try {
      setResults(await searchLegalLibrary(query, { published_only: true }));
    } catch {
      setResults([]);
      setError("The Legal Library could not be searched. Please try again.");
    } finally {
      setLoading(false);
    }
  }

  function add(result: LibrarySearchResult) {
    const document = result.document;
    const article = result.article;
    const referenceType: LegalSource["reference_type"] = document.document_type === "REGULATION" || document.document_type === "ORDER" || document.document_type === "DECREE"
      ? "REGULATION"
      : document.document_type === "JUDGMENT"
        ? "JUDGMENT"
        : "LEGISLATION";
    onSelect({
      law_or_regulation: [document.title, document.instrument_number, document.year].filter(Boolean).join(" · "),
      reference_type: referenceType,
      article: article ? `Article ${article.article_number}${article.heading ? ` — ${article.heading}` : ""}` : "",
      description: "",
      notes: result.excerpt,
      library_document_id: document.id,
      library_article_id: article?.id ?? null,
      manually_added: false,
      source_url: document.source_url,
      language: article?.language ?? document.language,
    });
  }

  return <section className="mt-5 rounded-2xl border border-[#e7e5e1] bg-[#fbfaf7] p-4" aria-labelledby="library-source-picker-title">
    <h5 id="library-source-picker-title" className="text-sm font-semibold text-[#1E2428]">Find a law or article in the Legal Library</h5>
    <p className="mt-1 text-xs leading-5 text-[#626B70]">Search by name, law number or article. Select a result to attach its library reference to this case.</p>
    <form className="mt-3 flex flex-col gap-2 sm:flex-row" onSubmit={(event) => { event.preventDefault(); void search(); }}>
      <label className="relative min-w-0 flex-1"><span className="sr-only">Search the Legal Library for a law or article</span><Search aria-hidden="true" className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-[#777b86]"/><input className="min-h-11 w-full rounded-xl border border-[#e7e5e1] bg-white pl-10 pr-3 text-sm text-[#1E2428] outline-none focus-visible:ring-2 focus-visible:ring-[#1E2428]/25" value={query} onChange={(event) => { setQuery(event.target.value); setError(""); }} placeholder="For example, Income Tax Law or Article 12"/></label>
      <button type="submit" disabled={loading} className="case-button case-button-ghost !min-h-11 !py-2 disabled:opacity-60">{loading ? "Searching…" : "Search library"}</button>
    </form>
    {error && <p role="alert" className="mt-3 text-sm text-[#913f36]">{error}</p>}
    {searched && !loading && !error && results.length === 0 && <p role="status" className="mt-3 rounded-xl bg-white px-3 py-3 text-sm text-[#626B70]">No published laws or articles matched. Try a shorter search or add a source manually below.</p>}
    {results.length > 0 && <ul className="mt-3 space-y-2">{results.slice(0, 6).map((result, index) => <li key={`${result.result_type}-${result.article?.id ?? result.document.id}-${index}`} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#e7e5e1] bg-white p-3">
      <div className="min-w-0"><p className="text-sm font-medium text-[#1E2428]">{result.article ? `Article ${result.article.article_number}${result.article.heading ? ` — ${result.article.heading}` : ""}` : result.document.title}</p><p className="mt-1 text-xs text-[#626B70]">{result.document.title}{result.document.instrument_number ? ` · ${result.document.instrument_number}` : ""}{result.document.year ? ` · ${result.document.year}` : ""}</p><p className="mt-1 line-clamp-2 text-xs leading-5 text-[#626B70]">{result.excerpt}</p></div>
      <button type="button" onClick={() => add(result)} className="shrink-0 text-sm font-semibold text-[#1E2428] underline underline-offset-4">Add to case</button>
    </li>)}</ul>}
  </section>;
}
