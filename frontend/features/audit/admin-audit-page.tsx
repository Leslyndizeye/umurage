"use client";

import { useCallback, useEffect, useState } from "react";
import { Search } from "lucide-react";
import { getAuditPage, type AuditPage } from "./audit-api";

const empty: AuditPage = { items: [], page: 1, page_size: 25, total: 0, pages: 0, action_types: [] };
const dateLabel = (value: string) => new Intl.DateTimeFormat("en-GB", { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).format(new Date(value)).replace(",", " ·");
function detailsLabel(details: Record<string, unknown>) {
  return Object.entries(details).map(([key, value]) => `${key.replaceAll("_", " ")}: ${Array.isArray(value) ? value.join(", ") : typeof value === "object" ? JSON.stringify(value) : String(value ?? "—")}`).join(" · ") || "—";
}
function recordLabel(type: string, reference: string | null) {
  const readableType = type.replace(/([a-z])([A-Z])/g, "$1 $2").replaceAll("_", " ");
  return reference ? `${readableType} · ${reference}` : readableType;
}

export function AdminAuditPage() {
  const [data, setData] = useState(empty);
  const [query, setQuery] = useState("");
  const [action, setAction] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const reload = useCallback(async () => {
    setLoading(true); setError("");
    try { setData(await getAuditPage({ q: query, action, page })); }
    catch { setError("Audit history could not be loaded. Check your connection and try again."); }
    finally { setLoading(false); }
  }, [query, action, page]);
  useEffect(() => { void reload(); }, [reload]);

  return <div className="dashboard-page">
    <header className="cases-page-heading">
      <div><p className="section-kicker">Administration / Security history</p><h1 className="cases-title">Audit Log</h1><p className="cases-subtitle">Review important changes made in UMURAGE.</p></div>
    </header>
    <section className="mt-5 flex flex-wrap items-end justify-between gap-3" aria-label="Audit log filters">
      <form className="flex min-w-[280px] flex-1 gap-2" onSubmit={(event) => { event.preventDefault(); setPage(1); setQuery(search); }}>
        <label className="sr-only" htmlFor="audit-search">Search by user or case reference</label>
        <div className="cases-search flex min-w-0 flex-1 items-center gap-2"><Search aria-hidden="true" className="h-4 w-4 shrink-0 text-[#777b86]"/><input id="audit-search" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search by user or case reference"/></div>
        <button className="dashboard-primary-action !min-w-0 !min-h-10 !rounded-lg !px-4" type="submit">Search</button>
      </form>
      <label className="flex min-w-52 flex-col gap-1 text-xs text-[#626b70]">Action type<select className="cases-filter-select" value={action} onChange={(event) => { setAction(event.target.value); setPage(1); }}><option value="">All actions</option>{data.action_types.map((item) => <option key={item} value={item}>{item}</option>)}</select></label>
    </section>
    {error && <div role="alert" className="cases-error mt-3">{error}</div>}
    <p className="mt-4 text-xs text-[#777b86]">{loading ? "Loading audit history…" : `${data.total} recorded action${data.total === 1 ? "" : "s"}`}</p>
    <div className="mt-2 overflow-x-auto rounded-xl bg-white">
        <table className="audit-log-table w-full min-w-[1000px] table-fixed border-collapse text-left">
          <thead className="bg-[#fafafb]"><tr>
            <th className="w-[15%] border-b border-[#ececef] px-4 py-3 text-left align-middle text-xs font-medium uppercase tracking-wide text-[#777b86]">Timestamp</th>
            <th className="w-[20%] border-b border-[#ececef] px-4 py-3 text-left align-middle text-xs font-medium uppercase tracking-wide text-[#777b86]">Actor</th>
            <th className="w-[15%] border-b border-[#ececef] px-4 py-3 text-left align-middle text-xs font-medium uppercase tracking-wide text-[#777b86]">Action</th>
            <th className="w-[20%] border-b border-[#ececef] px-4 py-3 text-left align-middle text-xs font-medium uppercase tracking-wide text-[#777b86]">Record</th>
            <th className="w-[30%] border-b border-[#ececef] px-4 py-3 text-left align-middle text-xs font-medium uppercase tracking-wide text-[#777b86]">Details</th>
          </tr></thead>
          <tbody className="text-sm">
            {!loading && data.items.map((row) => {
              const details = detailsLabel(row.details ?? {});
              const timestamp = dateLabel(row.timestamp);
              const record = recordLabel(row.entity_type, row.entity_reference);
              return <tr key={row.id} className="hover:bg-[#fafafb]">
                <td className="w-[15%] border-b border-gray-100 px-4 py-2 align-middle text-sm text-[#555963]"><span className="block truncate" title={timestamp}>{timestamp}</span></td>
                <td className="w-[20%] border-b border-gray-100 px-4 py-2 align-middle text-sm text-[#555963]"><span className="block truncate" title={row.actor_name}>{row.actor_name}</span></td>
                <td className="w-[15%] truncate border-b border-gray-100 px-4 py-2 align-middle text-sm text-[#555963]" title={row.action_type}><span className="inline-block max-w-full truncate whitespace-nowrap rounded-full bg-[#f1ebdd] px-2 py-0.5 text-[11px] font-semibold tracking-wide text-[#5d2a1a]">{row.action_type}</span></td>
                <td className="w-[20%] truncate border-b border-gray-100 px-4 py-2 align-middle text-sm text-[#555963]" title={record}>{record}</td>
                <td className="w-[30%] truncate border-b border-gray-100 px-4 py-2 align-middle text-sm text-gray-600" title={details}>{details}</td>
              </tr>;
            })}
            {!loading && !error && data.items.length === 0 && <tr className="border-b border-gray-100"><td colSpan={5} className="px-4 py-2 text-center align-middle text-sm"><div className="py-8"><h2 className="text-sm font-semibold text-[#17191c]">No audit records found</h2><p className="mt-1 text-sm text-[#777b86]">Try another name, case reference or action.</p></div></td></tr>}
            {loading && <tr className="border-b border-gray-100"><td colSpan={5} className="px-4 py-2 text-center align-middle text-sm">Loading audit history…</td></tr>}
          </tbody>
        </table>
    </div>
    <nav aria-label="Audit pages" className="mt-4 flex items-center justify-between gap-3 text-sm"><span className="text-xs text-[#777b86]">Page {data.pages ? page : 0} of {data.pages}</span><div className="flex gap-2"><button type="button" className="cases-empty-button !mt-0" disabled={page <= 1 || loading} onClick={() => setPage((value) => Math.max(1, value - 1))}>Previous</button><button type="button" className="cases-empty-button !mt-0" disabled={page >= data.pages || loading} onClick={() => setPage((value) => Math.min(data.pages, value + 1))}>Next</button></div></nav>
  </div>;
}
