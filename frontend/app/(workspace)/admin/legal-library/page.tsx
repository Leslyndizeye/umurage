"use client";

import { useEffect, useState } from "react";
import { Archive, BookOpen, Check, Download, FileUp, RotateCcw, Save, Search } from "lucide-react";
import { addLibraryArticle, archiveLibraryArticle, archiveLibraryDocument, createLibraryRelation, getAdminLibraryDocuments, getLibraryDocument, getLibraryImports, getLibraryPdf, getLibraryRelations, retryLibraryExtraction, updateLibraryArticle, updateLibraryDocument, uploadLibraryFile, type LibraryArticle, type LibraryDocument, type LibraryImport, type LibraryRelatedDocument } from "@/features/legal-library/api";

const field = "min-h-10 w-full rounded-xl bg-[#f2f2f3] px-3 text-sm text-[#1E2428] outline-none focus:ring-2 focus:ring-[#1E2428]/25";
const label = "grid gap-1.5 text-xs font-medium text-[#626B70]";
const blankArticle = { article_number: "", heading: "", text: "", detailed_description: "", chapter_or_section: "", page_number: "", language: "", verification_status: "NEEDS_REVIEW" };

export default function AdminLegalLibraryPage() {
  const [documents, setDocuments] = useState<LibraryDocument[]>([]);
  const [imports, setImports] = useState<LibraryImport[]>([]);
  const [selectedId, setSelectedId] = useState("");
  const [selected, setSelected] = useState<LibraryDocument | null>(null);
  const [relations, setRelations] = useState<LibraryRelatedDocument[]>([]);
  const [relatedDocumentId, setRelatedDocumentId] = useState("");
  const [relationType, setRelationType] = useState("LANGUAGE_VERSION");
  const [previewUrl, setPreviewUrl] = useState("");
  const [previewError, setPreviewError] = useState("");
  const [query, setQuery] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [uploadMode, setUploadMode] = useState<"pdf" | "zip">("pdf");
  const [article, setArticle] = useState(blankArticle);
  const [editingArticleId, setEditingArticleId] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const duplicateEntries = selected ? imports.flatMap((record) => record.items).filter((item) => item.status === "DUPLICATE" && item.document_id === selected.id) : [];

  async function downloadOriginal() {
    if (!selected) return;
    try {
      const blob = await getLibraryPdf(selected.id, true);
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = selected.original_filename;
      anchor.click();
      URL.revokeObjectURL(url);
    } catch { setPreviewError("The original PDF could not be downloaded."); }
  }

  async function reload() {
    try { const [docs, history] = await Promise.all([getAdminLibraryDocuments(query), getLibraryImports()]); setDocuments(docs); setImports(history); }
    catch { setError("Legal Library management data could not be loaded."); }
  }
  async function selectDocument(id: string) {
    setSelectedId(id);
    if (!id) { setSelected(null); return; }
    try { const [document, related] = await Promise.all([getLibraryDocument(id), getLibraryRelations(id)]); setSelected(document); setRelations(related); } catch { setError("That law could not be opened."); }
  }
  useEffect(() => { void reload(); }, []);
  useEffect(() => { if (selectedId) void selectDocument(selectedId); }, [selectedId]);
  useEffect(() => {
    let active = true;
    let objectUrl = "";
    setPreviewUrl("");
    setPreviewError("");
    if (!selectedId) return () => { active = false; };
    void getLibraryPdf(selectedId).then((blob) => {
      objectUrl = URL.createObjectURL(blob);
      if (active) setPreviewUrl(objectUrl);
      else URL.revokeObjectURL(objectUrl);
    }).catch(() => { if (active) setPreviewError("The original PDF preview could not be loaded."); });
    return () => { active = false; if (objectUrl) URL.revokeObjectURL(objectUrl); };
  }, [selectedId]);

  async function upload() {
    if (!file) return;
    setBusy(true); setNotice(""); setError("");
    try {
      const result = await uploadLibraryFile(file, uploadMode, uploadMode === "pdf" && selected ? selected.id : undefined);
      setNotice(`Import completed: ${result.summary.documents_awaiting_review ?? 0} document(s) need metadata review; ${result.summary.duplicates ?? 0} duplicate(s); ${result.summary.failed_files ?? 0} failed; ${result.summary.unsupported_files ?? 0} unsupported.`);
      setFile(null); await reload();
      const imported = result.items.find((item) => item.document_id && item.status === "PENDING_REVIEW");
      if (imported?.document_id) await selectDocument(imported.document_id);
    } catch { setError("Upload failed. Check that this is a valid PDF or ZIP within the upload size limits."); }
    finally { setBusy(false); }
  }

  async function saveMetadata(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); if (!selected) return;
    const form = new FormData(event.currentTarget);
    setBusy(true); setError(""); setNotice("");
    try {
      const languages = String(form.get("available_languages") ?? "").split(",").map((value) => value.trim()).filter(Boolean);
      const updated = await updateLibraryDocument(selected.id, { title: String(form.get("title") ?? ""), instrument_number: String(form.get("instrument_number") ?? "") || null, year: String(form.get("year") ?? "") ? Number(form.get("year")) : null, document_type: String(form.get("document_type")), legal_status: String(form.get("legal_status")), language: String(form.get("language") ?? "") || null, available_languages: languages, english_text_status: String(form.get("english_text_status")), english_text: String(form.get("english_text") ?? "") || null, collection_category: String(form.get("collection_category") ?? "") || null, legal_domain: String(form.get("legal_domain") ?? "") || null, issuing_authority: String(form.get("issuing_authority") ?? "") || null, publication_date: String(form.get("publication_date") ?? "") || null, effective_date: String(form.get("effective_date") ?? "") || null, gazette_reference: String(form.get("gazette_reference") ?? "") || null, source_url: String(form.get("source_url") ?? "") || null, import_status: form.get("publish") === "on" ? "PUBLISHED" : "PENDING_REVIEW" });
      setSelected(updated); setNotice(updated.import_status === "PUBLISHED" ? "Law details saved and published to the staff Legal Library." : "Law details saved as a draft for review."); await reload();
    } catch { setError("Could not save these details. A title is required; check the year and source URL."); }
    finally { setBusy(false); }
  }

  async function saveArticle(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); if (!selected) return;
    const payload = { ...article, page_number: article.page_number ? Number(article.page_number) : null };
    setBusy(true); setError("");
    try {
      if (editingArticleId) await updateLibraryArticle(editingArticleId, payload);
      else await addLibraryArticle(selected.id, payload);
      setArticle(blankArticle); setEditingArticleId(""); await selectDocument(selected.id); setNotice("Article saved. Check its wording against the original PDF before marking it verified.");
    } catch { setError("Article could not be saved. Enter the article number and exact source text."); }
    finally { setBusy(false); }
  }

  async function archiveDocument() {
    if (!selected) return;
    setBusy(true);
    try { await archiveLibraryDocument(selected.id, !selected.is_archived); await selectDocument(selected.id); await reload(); setNotice(selected.is_archived ? "Law restored to active library." : "Law archived; existing case references are preserved."); }
    catch { setError("Could not update this law's archive status."); } finally { setBusy(false); }
  }

  async function archiveArticle(value: LibraryArticle) {
    if (!selected) return;
    try { await archiveLibraryArticle(value.id, !value.is_archived); await selectDocument(selected.id); setNotice(value.is_archived ? "Article restored." : "Article archived from active search; references remain intact."); }
    catch { setError("Could not update the article."); }
  }

  async function linkRelatedDocument(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selected || !relatedDocumentId) return;
    setBusy(true); setError("");
    try { await createLibraryRelation(selected.id, relatedDocumentId, relationType); setRelatedDocumentId(""); setRelations(await getLibraryRelations(selected.id)); setNotice(relationType === "LANGUAGE_VERSION" ? "Official language version linked to this legal instrument." : "Legal document relationship saved."); }
    catch { setError("These legal documents could not be linked. Check whether the relationship already exists."); }
    finally { setBusy(false); }
  }

  function editArticle(value: LibraryArticle) {
    setEditingArticleId(value.id);
    setArticle({ article_number: value.article_number, heading: value.heading ?? "", text: value.text, detailed_description: value.detailed_description ?? "", chapter_or_section: value.chapter_or_section ?? "", page_number: value.page_number ? String(value.page_number) : "", language: value.language ?? "", verification_status: value.verification_status });
  }

  return <div className="mx-auto max-w-7xl pb-12">
    <p className="section-kicker">Administration / Central legal materials</p><h2 className="mt-3 font-serif text-4xl text-[#1E2428]">Legal Library Management</h2><p className="mt-2 max-w-3xl text-sm leading-6 text-[#626B70]">Upload original PDFs, review extracted information, maintain articles and publish records for authorised staff. Legal status remains unverified until an Admin records it.</p>
    {(error || notice) && <p role={error ? "alert" : "status"} className={`mt-5 rounded-2xl p-4 text-sm ${error ? "bg-[#f8ece9] text-[#823f35]" : "bg-[#edf5ef] text-[#285d42]"}`}>{error || notice}</p>}
    <div className="mt-7 grid gap-6 xl:grid-cols-[minmax(280px,0.72fr)_minmax(0,1.6fr)]">
      <div className="space-y-5">
        <section className="rounded-2xl bg-[#fbfaf7] p-5"><h3 className="font-serif text-xl text-[#1E2428]">Import documents</h3><p className="mt-1 text-xs leading-5 text-[#626B70]">One PDF creates one law record. ZIP files are reviewed entry by entry; archive paths are never written to disk. Individual PDFs up to 300 MiB can be kept safely; files over 25 MiB skip automatic text extraction and stay pending Admin review.</p><div className="mt-4 flex gap-2"><button type="button" onClick={() => setUploadMode("pdf")} className={`rounded-full px-3 py-2 text-xs ${uploadMode === "pdf" ? "bg-[#1E2428] text-white" : "bg-white text-[#626B70]"}`}>One PDF</button><button type="button" onClick={() => setUploadMode("zip")} className={`rounded-full px-3 py-2 text-xs ${uploadMode === "zip" ? "bg-[#1E2428] text-white" : "bg-white text-[#626B70]"}`}>ZIP archive</button></div><label className={`${label} mt-4`}>Select {uploadMode === "pdf" ? "PDF document" : "ZIP archive"}<input className="block w-full text-xs" type="file" accept={uploadMode === "pdf" ? ".pdf,application/pdf" : ".zip,application/zip"} onChange={(e) => setFile(e.target.files?.[0] ?? null)}/></label>{uploadMode === "pdf" && selected && <p className="mt-3 text-xs text-[#626B70]">Uploaded as a new version linked to the selected law.</p>}<button type="button" disabled={!file || busy} onClick={() => void upload()} className="case-button case-button-primary mt-4 w-full"><FileUp className="size-4"/>{busy ? "Processing…" : "Upload and review"}</button></section>
        <section className="rounded-2xl border border-[#e8e5df] p-5"><div className="flex items-center justify-between"><h3 className="font-serif text-xl text-[#1E2428]">Library records</h3><button type="button" onClick={() => void reload()} aria-label="Refresh records" className="rounded-full p-2 text-[#626B70] hover:bg-[#f2f2f3]"><RotateCcw className="size-4"/></button></div><form onSubmit={(e) => { e.preventDefault(); void reload(); }} className="relative mt-3"><Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-[#777b86]"/><input className={`${field} pl-9`} value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search laws and articles"/></form><div className="mt-3 max-h-[48vh] space-y-2 overflow-auto">{documents.map((doc) => <button key={doc.id} type="button" onClick={() => void selectDocument(doc.id)} className={`w-full rounded-xl p-3 text-left ${selectedId === doc.id ? "bg-[#f1ebdd]" : "bg-[#fbfaf7] hover:bg-[#f2f2f3]"}`}><span className="block text-sm font-medium text-[#1E2428]">{doc.title || doc.suggested_title || doc.original_filename}</span><span className="mt-1 block text-[11px] text-[#626B70]">{doc.instrument_number || "Number not recorded"} ? {doc.year || "Year not recorded"} ? {doc.import_status.replaceAll("_", " ")} ? {doc.legal_status.replaceAll("_", " ")}{doc.is_archived ? " ? Archived" : ""}</span><span className="mt-1 block text-[10px] text-[#777b86]">{doc.language || "Language not reviewed"} ? {doc.extraction_status} ? {doc.collection_category || doc.document_type}{imports.some((record) => record.items.some((entry) => entry.status === "DUPLICATE" && entry.document_id === doc.id)) ? " ? Duplicate upload recorded" : ""}</span></button>)}{documents.length === 0 && <p className="py-4 text-sm text-[#626B70]">No library documents yet. Upload a PDF or ZIP to begin.</p>}</div></section>
        <section className="rounded-2xl border border-[#e8e5df] p-5"><h3 className="font-serif text-xl text-[#1E2428]">Import history</h3><div className="mt-3 max-h-72 space-y-3 overflow-auto">{imports.map((item) => <div key={item.id} className="border-t border-[#e8e5df] pt-3 text-xs"><p className="font-medium text-[#1E2428]">{item.filename} · {item.status.replaceAll("_", " ")}</p><p className="mt-1 text-[#626B70]">{item.summary.documents_awaiting_review ?? 0} review · {item.summary.duplicates ?? 0} duplicate · {item.summary.failed_files ?? 0} failed · {item.summary.unsupported_files ?? 0} unsupported</p>{item.items.filter((entry) => entry.status !== "PENDING_REVIEW").map((entry) => <p key={entry.id} className="mt-1 text-[#823f35]">{entry.filename}: {entry.message || entry.status}{entry.source_url && <> ? <a className="underline underline-offset-2" href={entry.source_url} target="_blank" rel="noreferrer">Source URL</a></>}{entry.sha256 && <span className="block break-all text-[10px] text-[#626B70]">SHA-256: {entry.sha256}</span>}</p>)}</div>)}{imports.length === 0 && <p className="text-sm text-[#626B70]">No imports recorded.</p>}</div></section>
      </div>
      <div className="space-y-6">
        {!selected && <div className="grid min-h-72 place-items-center rounded-2xl bg-[#fbfaf7] p-8 text-center"><div><BookOpen className="mx-auto size-8 text-[#287A58]"/><h3 className="mt-4 font-serif text-2xl text-[#1E2428]">Select a law to manage it</h3><p className="mt-2 text-sm text-[#626B70]">Choose a library record to edit its details and manage individual articles.</p></div></div>}
        {selected && <>
          <section className="rounded-2xl border border-[#e8e5df] p-4 sm:p-5"><div className="flex flex-wrap items-center justify-between gap-3"><div><h3 className="font-serif text-xl text-[#1E2428]">Original PDF preview</h3><p className="mt-1 text-xs text-[#626B70]">This preserved file is the authoritative source for metadata and article review.</p></div><button type="button" onClick={() => void downloadOriginal()} className="case-button case-button-ghost"><Download className="size-4"/>Download original</button></div>{previewError && <p role="alert" className="mt-3 text-sm text-[#823f35]">{previewError}</p>}{previewUrl ? <iframe title={`Original PDF: ${selected.original_filename}`} src={previewUrl} className="mt-4 h-[70vh] min-h-[520px] w-full rounded-xl border border-[#e8e5df] bg-white"/> : !previewError && <p role="status" className="mt-4 rounded-xl bg-[#f2f2f3] p-4 text-sm text-[#626B70]">Loading original PDF preview?</p>}</section>
          {duplicateEntries.length > 0 && <aside role="status" className="rounded-xl border border-[#e6d6bc] bg-[#fbf7ee] p-4 text-sm text-[#554936]"><strong>Duplicate upload warning.</strong> The same PDF content was already in the library. This document was kept as one record.{duplicateEntries.map((entry) => <p key={entry.id} className="mt-1 text-xs">{entry.filename}{entry.source_url ? <> ? <a className="underline" href={entry.source_url} target="_blank" rel="noreferrer">original source</a></> : ""}</p>)}</aside>}
          <form onSubmit={(e) => void saveMetadata(e)} className="rounded-2xl bg-[#fbfaf7] p-5 sm:p-6"><div className="flex flex-wrap items-start justify-between gap-3"><div><p className="section-kicker">{selected.original_filename} · {Math.ceil(selected.size_bytes / 1024)} KB</p><h3 className="mt-2 font-serif text-2xl text-[#1E2428]">Document details</h3></div><button type="button" onClick={() => void archiveDocument()} disabled={busy} className="case-button case-button-ghost">{selected.is_archived ? <RotateCcw className="size-4"/> : <Archive className="size-4"/>}{selected.is_archived ? "Restore" : "Archive"}</button></div><p className="mt-2 text-xs text-[#626B70]">Text extraction: {selected.extraction_status}{selected.extraction_method ? ` · ${selected.extraction_method}` : ""}{selected.extraction_error ? ` · ${selected.extraction_error}` : ""}</p>{selected.source_url && <p className="mt-2 break-all text-xs text-[#626B70]">Recorded source: <a className="underline underline-offset-2" href={selected.source_url} target="_blank" rel="noreferrer">{selected.source_url}</a></p>}<div className="mt-4 grid gap-3 sm:grid-cols-2"><label className={`${label} sm:col-span-2`}>Official title<input name="title" defaultValue={selected.title || selected.suggested_title || ""} className={field} required placeholder="Admin review required"/></label><label className={label}>Law or instrument number<input name="instrument_number" defaultValue={selected.instrument_number ?? ""} className={field}/></label><label className={label}>Year<input name="year" defaultValue={selected.year ?? ""} className={field} inputMode="numeric"/></label><label className={label}>Document type<select name="document_type" defaultValue={selected.document_type} className={field}>{["LAW","REGULATION","ORDER","DECREE","OTHER"].map((x) => <option key={x}>{x}</option>)}</select></label><label className={label}>Recorded legal status<select name="legal_status" defaultValue={selected.legal_status} className={field}>{[["UNKNOWN","Unknown / not verified"],["IN_FORCE","In force"],["NOT_IN_FORCE","Not in force"],["AMENDED","Amended"],["REPEALED","Repealed"],["SUPERSEDED","Superseded"]].map(([x, title]) => <option key={x} value={x}>{title}</option>)}</select></label><label className={label}>Detected / reviewed language<input name="language" defaultValue={selected.language ?? ""} className={field} placeholder="Leave blank until reviewed"/></label><label className={label}>Languages present in this original<input name="available_languages" defaultValue={(selected.available_languages ?? []).join(", ")} className={field} placeholder="English, Kinyarwanda, French"/><span className="text-[11px] font-normal">Only record languages confirmed in the original document.</span></label><label className={label}>English text availability<select name="english_text_status" defaultValue={selected.english_text_status ?? "REVIEW_REQUIRED"} className={field}><option value="REVIEW_REQUIRED">Not yet reviewed</option><option value="AVAILABLE">Official English text confirmed</option><option value="NOT_AVAILABLE">English text not available</option><option value="UNKNOWN">Unknown</option></select></label><label className={`${label} sm:col-span-2`}>Official English text, if confirmed<textarea name="english_text" defaultValue={selected.english_text ?? ""} className={`${field} min-h-28 py-3`} placeholder="Enter only text confirmed as an official English version. Do not paste an automatic translation."/></label><label className={label}>Collection category<input name="collection_category" defaultValue={selected.collection_category ?? ""} className={field}/></label><label className={label}>Legal subject<input name="legal_domain" defaultValue={selected.legal_domain ?? ""} className={field}/></label><label className={label}>Issuing authority<input name="issuing_authority" defaultValue={selected.issuing_authority ?? ""} className={field}/></label><label className={label}>Publication date<input name="publication_date" type="date" defaultValue={selected.publication_date ?? ""} className={field}/></label><label className={label}>Effective date<input name="effective_date" type="date" defaultValue={selected.effective_date ?? ""} className={field}/></label><label className={label}>Gazette reference<input name="gazette_reference" defaultValue={selected.gazette_reference ?? ""} className={field}/></label><label className={`${label} sm:col-span-2`}>Official source URL<input name="source_url" type="url" defaultValue={selected.source_url ?? ""} className={field}/></label></div><label className="mt-4 flex items-start gap-2 text-xs text-[#41484c]"><input name="publish" type="checkbox" defaultChecked={selected.import_status === "PUBLISHED"} className="mt-0.5"/><span>Publish in the staff Legal Library. Only do this after reviewing the source and metadata.</span></label><div className="mt-4 flex flex-wrap gap-2"><button type="submit" disabled={busy} className="case-button case-button-primary"><Save className="size-4"/>Save document details</button>{selected.extraction_status === "FAILED" && <button type="button" disabled={busy} onClick={async () => { await retryLibraryExtraction(selected.id); await selectDocument(selected.id); }} className="case-button case-button-ghost"><RotateCcw className="size-4"/>Retry extraction</button>}</div></form>
          <section className="rounded-2xl border border-[#e8e5df] p-5"><h3 className="font-serif text-xl text-[#1E2428]">Related legal versions</h3><p className="mt-1 text-xs leading-5 text-[#626B70]">Link an official English PDF as a separate library document. This does not translate or replace the original.</p><form onSubmit={(event) => void linkRelatedDocument(event)} className="mt-3 grid gap-2 sm:grid-cols-[1fr_190px_auto]"><label className="sr-only" htmlFor="related-legal-document">Related legal document</label><select id="related-legal-document" className={field} value={relatedDocumentId} onChange={(event) => setRelatedDocumentId(event.target.value)}><option value="">Choose uploaded document</option>{documents.filter((doc) => doc.id !== selected.id).map((doc) => <option key={doc.id} value={doc.id}>{doc.title || doc.original_filename} {doc.language ? `? ${doc.language}` : ""}</option>)}</select><label className="sr-only" htmlFor="legal-document-relation-type">Relationship type</label><select id="legal-document-relation-type" className={field} value={relationType} onChange={(event) => setRelationType(event.target.value)}>{[["LANGUAGE_VERSION","Official language version"],["AMENDS","Amends"],["REPEALS","Repeals"],["REPLACES","Replaces"],["IMPLEMENTS","Implements"],["CONSOLIDATES","Consolidates"],["RELATED_TO","Related to"]].map(([value,label]) => <option key={value} value={value}>{label}</option>)}</select><button type="submit" disabled={busy || !relatedDocumentId} className="case-button case-button-primary">Link document</button></form><div className="mt-3 space-y-2">{relations.map((relation) => <p key={`${relation.relation_type}-${relation.id}`} className="rounded-xl bg-[#fbfaf7] p-3 text-sm text-[#1E2428]">{relation.relation_type.replaceAll("_", " ")} ? {relation.title}{relation.instrument_number ? ` (${relation.instrument_number})` : ""}{relation.language ? ` ? ${relation.language}` : " ? language not reviewed"}{relation.import_status !== "PUBLISHED" ? " ? pending review" : ""}</p>)}{relations.length === 0 && <p className="text-xs text-[#777b86]">No related versions are linked yet.</p>}</div></section>
          <section className="rounded-2xl border border-[#e8e5df] p-5 sm:p-6"><div className="flex flex-wrap items-center justify-between gap-3"><div><h3 className="font-serif text-2xl text-[#1E2428]">Articles</h3><p className="mt-1 text-xs text-[#626B70]">Extracted articles are suggestions. Compare the complete wording with the original PDF before publishing or verifying an article.</p></div><span className="rounded-full bg-[#f2f2f3] px-3 py-1 text-xs text-[#626B70]">{selected.articles.length} active</span></div><form onSubmit={(e) => void saveArticle(e)} className="mt-5 rounded-2xl bg-[#fbfaf7] p-4"><h4 className="mb-3 font-medium text-[#1E2428]">{editingArticleId ? "Edit article" : "Add Article"}</h4><div className="grid gap-3 sm:grid-cols-2"><label className={label}>Article number<input className={field} value={article.article_number} onChange={(e) => setArticle({ ...article, article_number: e.target.value })} required placeholder="Enter exact article number"/></label><label className={label}>Heading<input className={field} value={article.heading} onChange={(e) => setArticle({ ...article, heading: e.target.value })}/></label><label className={label}>Chapter or section<input className={field} value={article.chapter_or_section} onChange={(e) => setArticle({ ...article, chapter_or_section: e.target.value })}/></label><label className={label}>PDF page<input className={field} type="number" min="1" value={article.page_number} onChange={(e) => setArticle({ ...article, page_number: e.target.value })}/></label><label className={label}>Language<input className={field} value={article.language} onChange={(e) => setArticle({ ...article, language: e.target.value })}/></label><label className={label}>Verification status<select className={field} value={article.verification_status} onChange={(e) => setArticle({ ...article, verification_status: e.target.value })}><option value="NEEDS_REVIEW">Needs review</option><option value="DRAFT">Draft</option><option value="VERIFIED">Verified against source</option></select></label><label className={`${label} sm:col-span-2`}>Official article text<textarea className={`${field} min-h-36 py-3`} value={article.text} onChange={(e) => setArticle({ ...article, text: e.target.value })} required placeholder="Copy the complete wording from the original law."/><span className="font-normal">Keep every paragraph, clause and exception. Do not shorten or paraphrase this field.</span></label><label className={`${label} sm:col-span-2`}>Detailed article description<textarea className={`${field} min-h-28 py-3`} value={article.detailed_description} onChange={(e) => setArticle({ ...article, detailed_description: e.target.value })} placeholder="In clear language, describe who this article applies to, what it requires or allows, and any conditions or exceptions. Use only information stated in the article."/><span className="font-normal">This is an explanation for readers, not the official wording or legal advice. Leave blank if it has not been carefully checked.</span></label></div><div className="mt-3 flex gap-2"><button disabled={busy} className="case-button case-button-primary"><Check className="size-4"/>Save Article</button>{editingArticleId && <button type="button" onClick={() => { setEditingArticleId(""); setArticle(blankArticle); }} className="case-button case-button-ghost">Cancel edit</button>}</div></form><div className="mt-5 space-y-3">{selected.articles.map((item) => <article key={item.id} className={`rounded-xl border p-4 ${item.is_archived ? "border-dashed border-[#c7c1b6] bg-[#f8f8f8]" : "border-[#e8e5df]"}`}><div className="flex flex-wrap items-start justify-between gap-3"><div><h4 className="font-medium text-[#1E2428]">Article {item.article_number}{item.heading ? ` — ${item.heading}` : ""}</h4><p className="mt-1 text-[11px] text-[#626B70]">{item.verification_status.replaceAll("_", " ")}{item.chapter_or_section ? ` · ${item.chapter_or_section}` : ""}{item.page_number ? ` · PDF page ${item.page_number}` : ""}{item.is_archived ? " · Archived" : ""}</p></div><div className="flex gap-2"><button type="button" onClick={() => editArticle(item)} className="text-xs underline">Edit</button><button type="button" onClick={() => void archiveArticle(item)} className="text-xs underline">{item.is_archived ? "Restore" : "Archive"}</button></div></div>{item.detailed_description && <div className="mt-3 rounded-xl bg-[#fbfaf7] p-3"><p className="text-[10px] font-semibold uppercase tracking-wide text-[#626B70]">Detailed article description</p><p className="mt-1 whitespace-pre-line text-sm leading-6 text-[#41484c]">{item.detailed_description}</p></div>}<p className="mt-3 line-clamp-4 whitespace-pre-line text-sm leading-6 text-[#41484c]">{item.text}</p></article>)}{selected.articles.length === 0 && <p className="rounded-xl bg-[#fbfaf7] p-4 text-sm text-[#626B70]">No articles have been added. Add an article above or upload text-based PDF content and review extracted suggestions.</p>}</div></section>
        </>}
      </div>
    </div>
  </div>;
}
