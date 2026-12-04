"use client";

import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { ArrowLeft, Download, FileText, Search } from "lucide-react";
import { useEffect, useMemo, useRef, useState, type CSSProperties } from "react";
import { apiFetch } from "@/lib/api";
import { getLibraryDocument, getLibraryRelations, type LibraryDocument, type LibraryRelatedDocument } from "@/features/legal-library/api";

export default function LibraryDocumentPage() {
  const params = useParams<{ id: string }>();
  const searchParams = useSearchParams();
  const [document, setDocument] = useState<LibraryDocument | null>(null);
  const [relations, setRelations] = useState<LibraryRelatedDocument[]>([]);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  const [pdfUrl, setPdfUrl] = useState("");
  const [pdfRotation, setPdfRotation] = useState(0);
  const [pdfFrameSize, setPdfFrameSize] = useState({ width: 0, height: 0 });
  const [copiedArticleId, setCopiedArticleId] = useState("");
  const pdfFrameRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let current = true;
    void Promise.all([getLibraryDocument(params.id), getLibraryRelations(params.id), apiFetch(`/api/legal-library/documents/${params.id}/file`)]).then(async ([record, related, fileResponse]) => {
      if (!fileResponse.ok) throw new Error("Original PDF could not be opened.");
      const blob = await fileResponse.blob();
      if (!current) return;
      setDocument(record);
      setRelations(related);
      setPdfUrl(URL.createObjectURL(blob));
    }).catch(() => { if (current) setError("This legal document is unavailable or you do not have permission to read it."); });
    return () => { current = false; };
  }, [params.id]);

  useEffect(() => () => { if (pdfUrl) URL.revokeObjectURL(pdfUrl); }, [pdfUrl]);
  useEffect(() => {
    const container = pdfFrameRef.current;
    if (!container) return;
    const observer = new ResizeObserver(([entry]) => {
      setPdfFrameSize({ width: entry.contentRect.width, height: entry.contentRect.height });
    });
    observer.observe(container);
    return () => observer.disconnect();
  }, [document]);
  const filteredArticles = useMemo(() => (document?.articles ?? []).filter((article) => !query.trim() || `${article.article_number} ${article.heading ?? ""} ${article.text}`.toLocaleLowerCase().includes(query.toLocaleLowerCase())), [document, query]);
  const selectedArticle = searchParams.get("article");
  const selectedArticlePage = document?.articles.find((article) => article.id === selectedArticle)?.page_number;

  useEffect(() => {
    if (!selectedArticle || !document) return;
    const frame = window.requestAnimationFrame(() => {
      window.document.getElementById(`article-${selectedArticle}`)?.scrollIntoView({ block: "center", behavior: "smooth" });
    });
    return () => window.cancelAnimationFrame(frame);
  }, [selectedArticle, document]);

  function downloadOriginal() {
    if (!pdfUrl || !document) return;
    const link = window.document.createElement("a"); link.href = pdfUrl; link.download = document.original_filename; link.click();
  }

  async function copyArticle(articleId: string, articleNumber: string, text: string) {
    const citation = `${document?.title || "Legal document"}${document?.instrument_number ? ` (${document.instrument_number})` : ""}, Article ${articleNumber}`;
    try {
      await navigator.clipboard.writeText(`${citation}\n\n${text}`);
      setCopiedArticleId(articleId);
      window.setTimeout(() => setCopiedArticleId(""), 1800);
    } catch {
      setError("Your browser could not copy the article. Select and copy the text instead.");
    }
  }

  const rotated = pdfRotation % 180 !== 0;
  const pdfViewStyle: CSSProperties = {
    position: "absolute",
    left: "50%",
    top: "50%",
    width: rotated ? pdfFrameSize.height : pdfFrameSize.width,
    height: rotated ? pdfFrameSize.width : pdfFrameSize.height,
    maxWidth: "none",
    transform: `translate(-50%, -50%) rotate(${pdfRotation}deg)`,
    transformOrigin: "center",
  };

  if (error) return <main role="alert" className="mx-auto max-w-4xl rounded-2xl bg-[#f8ece9] p-6 text-sm text-[#823f35]">{error}<p className="mt-4"><Link href={`/legal-library?q=${encodeURIComponent(searchParams.get("q") ?? "")}`} className="underline">Return to search results</Link></p></main>;
  if (!document) return <p className="mx-auto max-w-4xl py-16 text-sm text-[#626B70]">Loading legal document…</p>;

  return <div className="mx-auto max-w-7xl pb-12">
    <Link href={`/legal-library?q=${encodeURIComponent(searchParams.get("q") ?? "")}`} className="inline-flex items-center gap-2 text-sm text-[#626B70] hover:text-[#1E2428]"><ArrowLeft className="size-4"/>Back to search</Link>
    <div className="mt-5 grid gap-7 xl:grid-cols-[minmax(0,1fr)_minmax(400px,0.9fr)]">
      <section className="min-w-0">
        <p className="section-kicker">{document.document_type.replaceAll("_", " ")} {document.year ? `· ${document.year}` : ""}</p>
        <h2 className="mt-3 font-serif text-3xl leading-tight text-[#1E2428]">{document.title || document.suggested_title || "Legal document"}</h2>
        <p className="mt-2 text-sm text-[#626B70]">{[document.instrument_number, document.year, document.gazette_reference].filter(Boolean).join(" · ") || document.original_filename}</p>
        <div className="mt-4 flex flex-wrap gap-2"><span className="rounded-full bg-[#f1ebdd] px-3 py-1.5 text-xs text-[#554936]">Recorded status: {document.legal_status.replaceAll("_", " ")}</span>{(document.available_languages?.length ? document.available_languages : [document.language].filter(Boolean)).map((language) => <span key={language} className="rounded-full bg-[#f2f2f3] px-3 py-1.5 text-xs text-[#626B70]">{language}</span>)}</div>
        <dl className="mt-5 grid gap-3 rounded-2xl bg-[#fbfaf7] p-4 text-sm sm:grid-cols-2">{[["Issued by",document.issuing_authority],["Published",document.publication_date],["Effective",document.effective_date],["Source",document.source_url]].filter((item) => item[1]).map(([label,value]) => <div key={label}><dt className="text-xs uppercase tracking-wide text-[#777b86]">{label}</dt><dd className="mt-1 break-words text-[#1E2428]">{label === "Source" ? <a className="underline" href={value!} target="_blank" rel="noreferrer">Official source</a> : value}</dd></div>)}</dl>
        {document.english_text_status === "AVAILABLE" && document.english_text && <section className="mt-4 rounded-2xl border border-[#e8e5df] p-4"><h3 className="font-medium text-[#1E2428]">Official English text</h3><p className="mt-2 whitespace-pre-line text-sm leading-6 text-[#41484c]">{document.english_text}</p></section>}
        {relations.length > 0 && <section className="mt-4 rounded-2xl bg-[#fbfaf7] p-4"><h3 className="font-medium text-[#1E2428]">Related versions and instruments</h3><ul className="mt-2 space-y-2">{relations.map((relation) => <li key={`${relation.relation_type}-${relation.id}`}><Link className="text-sm text-[#1E2428] underline underline-offset-2" href={`/legal-library/${relation.id}?q=${encodeURIComponent(searchParams.get("q") ?? "")}`}>{relation.relation_type.replaceAll("_", " ")} · {relation.title}{relation.instrument_number ? ` (${relation.instrument_number})` : ""}{relation.language ? ` · ${relation.language}` : ""}</Link><span className="ml-2 text-xs text-[#626B70]">{relation.legal_status.replaceAll("_", " ")}</span></li>)}</ul></section>}
        <div className="mt-7 flex items-center justify-between gap-3"><h3 className="font-serif text-2xl text-[#1E2428]">Articles</h3><span className="text-xs text-[#626B70]">{filteredArticles.length} available</span></div>
        <label className="relative mt-3 block"><Search className="absolute left-4 top-1/2 size-4 -translate-y-1/2 text-[#777b86]" aria-hidden="true"/><input aria-label="Search within articles" className="min-h-11 w-full rounded-2xl bg-[#f2f2f3] pl-11 pr-4 text-sm outline-none focus:ring-2 focus:ring-[#1E2428]/25" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search article number or text"/></label>
        <nav aria-label="Articles in this legal document" className="mt-4 space-y-3">{filteredArticles.map((article) => <article id={`article-${article.id}`} key={article.id} className={`scroll-mt-6 rounded-2xl border p-4 ${selectedArticle === article.id ? "border-[#287A58]/50 bg-[#f5faf6]" : "border-[#e8e5df] bg-white"}`}><div className="flex flex-wrap items-baseline justify-between gap-2"><h4 className="font-semibold text-[#1E2428]">Article {article.article_number}{article.heading ? ` — ${article.heading}` : ""}</h4><div className="flex flex-wrap items-center gap-3">{article.page_number && <span className="text-xs text-[#626B70]">PDF page {article.page_number}</span>}<span className="text-xs text-[#626B70]">{article.verification_status === "VERIFIED" ? "Source checked" : "Compare text with PDF"}</span></div></div>{article.chapter_or_section && <p className="mt-2 text-xs text-[#626B70]">{article.chapter_or_section}</p>}{article.detailed_description ? <div className="mt-3 rounded-xl bg-[#f5f2eb] p-3"><p className="text-[10px] font-semibold uppercase tracking-wide text-[#626B70]">About this article</p><p className="mt-1 whitespace-pre-line text-sm leading-6 text-[#41484c]">{article.detailed_description}</p><p className="mt-2 text-xs text-[#626B70]">The full wording from the law is below.</p></div> : null}<details open={selectedArticle === article.id} className="mt-3 rounded-xl bg-[#fbfaf7] p-3"><summary className="cursor-pointer text-sm font-medium text-[#1E2428]">Read the full article</summary><p className="mt-3 whitespace-pre-wrap text-sm leading-6 text-[#41484c]">{article.text}</p><button type="button" onClick={() => void copyArticle(article.id, article.article_number, article.text)} className="mt-3 text-xs font-medium text-[#1E2428] underline underline-offset-4">{copiedArticleId === article.id ? "Citation and text copied" : "Copy citation and full text"}</button></details></article>)}{filteredArticles.length === 0 && <p className="rounded-2xl bg-[#fbfaf7] p-5 text-sm text-[#626B70]">No articles match this search. Try another word or check the original PDF.</p>}</nav>
      </section>
      <aside className="min-w-0">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-3"><div className="flex items-center gap-2"><FileText className="size-4 text-[#287A58]"/><h3 className="font-serif text-xl text-[#1E2428]">Original document</h3></div><div className="flex flex-wrap gap-2">{pdfUrl && <a href={`${pdfUrl}#toolbar=1&navpanes=0`} target="_blank" rel="noreferrer" className="case-button case-button-ghost">Open PDF controls</a>}<button type="button" onClick={() => setPdfRotation((value) => (value + 270) % 360)} disabled={!pdfUrl} className="case-button case-button-ghost" aria-label="Rotate document view counterclockwise">Rotate left</button><button type="button" onClick={() => setPdfRotation((value) => (value + 90) % 360)} disabled={!pdfUrl} className="case-button case-button-ghost" aria-label="Rotate document view clockwise">Rotate right</button><button type="button" onClick={downloadOriginal} disabled={!pdfUrl} className="case-button case-button-ghost"><Download className="size-4"/>Download original</button></div></div>
        <p className="mb-2 text-xs leading-5 text-[#626B70]">If this file appears sideways, rotate this viewing copy. The original law PDF is never changed.</p>
        <div ref={pdfFrameRef} className="relative h-[75vh] min-h-[560px] w-full overflow-hidden rounded-2xl border border-[#e8e5df] bg-[#f2f2f3]">{pdfUrl ? <iframe title={`Original PDF: ${document.title || document.original_filename}`} src={`${pdfUrl}#toolbar=1&navpanes=0${selectedArticlePage ? `&page=${selectedArticlePage}` : ""}`} style={pdfViewStyle} className="border-0"/> : <div className="grid h-full place-items-center text-sm text-[#626B70]">Loading original PDF…</div>}</div>
        {document.extraction_status === "FAILED" && <p className="mt-3 rounded-xl bg-[#fbfaf7] p-3 text-xs leading-5 text-[#626B70]">Searchable text could not be extracted. Read the original PDF for authoritative content.</p>}
        {document.extraction_method?.includes("ocr") && <p className="mt-3 rounded-xl bg-[#fbfaf7] p-3 text-xs leading-5 text-[#626B70]">Some text was read using OCR. OCR may contain errors; verify exact wording against the original PDF.</p>}
      </aside>
    </div>
  </div>;
}
