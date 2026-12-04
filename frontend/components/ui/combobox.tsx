"use client";

import { Check, ChevronDown, Search } from "lucide-react";
import { useEffect, useId, useMemo, useRef, useState } from "react";

export interface ComboboxOption { value: string; label: string; description?: string }

/** Searchable fixed-option picker styled with UMURAGE's neutral palette. */
export function Combobox({
  id, value, options, onChange, placeholder = "Choose an option", searchPlaceholder = "Search options",
  emptyMessage = "No matching options", loading = false, disabled = false, className = "", "aria-label": ariaLabel,
  "aria-invalid": ariaInvalid, "aria-describedby": ariaDescribedBy,
}: {
  id?: string; value: string; options: ComboboxOption[]; onChange: (value: string) => void;
  placeholder?: string; searchPlaceholder?: string; emptyMessage?: string; loading?: boolean;
  disabled?: boolean; className?: string; "aria-label"?: string; "aria-invalid"?: boolean; "aria-describedby"?: string;
}) {
  const generatedId = useId();
  const searchId = id ?? `combo-${generatedId}`;
  const listId = `${searchId}-options`;
  const rootRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const searchRef = useRef<HTMLInputElement>(null);
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const filtered = useMemo(() => options.filter((option) => `${option.label} ${option.description ?? ""}`.toLocaleLowerCase().includes(query.toLocaleLowerCase())), [options, query]);
  const selected = options.find((option) => option.value === value);

  useEffect(() => {
    if (!open) return;
    searchRef.current?.focus();
    const closeOutside = (event: PointerEvent) => { if (!rootRef.current?.contains(event.target as Node)) setOpen(false); };
    document.addEventListener("pointerdown", closeOutside);
    return () => document.removeEventListener("pointerdown", closeOutside);
  }, [open]);
  useEffect(() => { setActive((index) => Math.min(index, Math.max(0, filtered.length - 1))); }, [filtered.length]);

  return <div ref={rootRef} className={`relative ${className}`}>
    <button ref={triggerRef} id={id} type="button" disabled={disabled} aria-label={ariaLabel} aria-invalid={ariaInvalid} aria-describedby={ariaDescribedBy} aria-haspopup="listbox" aria-expanded={open} aria-controls={listId} onClick={() => { setOpen((shown) => !shown); setQuery(""); }} onKeyDown={(event) => { if (event.key === "ArrowDown" || event.key === "Enter" || event.key === " ") { event.preventDefault(); setOpen(true); } }} className={`mt-2 flex min-h-12 w-full items-center justify-between gap-3 rounded-2xl border border-transparent bg-[#f2f2f3] px-4 py-3 text-left text-[14px] text-[#17191c] outline-none transition-all duration-200 hover:bg-[#ececee] focus-visible:ring-2 focus-visible:ring-[#1a1614]/25 disabled:cursor-not-allowed disabled:opacity-60 ${ariaInvalid ? "ring-1 ring-[#a84b40]" : ""}`}>
      <span className={selected ? "truncate" : "truncate text-[#777b86]"}>{selected?.label ?? placeholder}</span><ChevronDown aria-hidden="true" size={16} className={`shrink-0 text-[#777b86] transition-transform ${open ? "rotate-180" : ""}`}/>
    </button>
    {open && <div className="absolute z-50 mt-2 w-full overflow-hidden rounded-2xl border border-[#e5e2dc] bg-white shadow-[0_12px_32px_-12px_rgba(23,25,28,0.22)]">
      <div className="border-b border-[#eeece8] p-2"><label className="flex min-h-10 items-center gap-2 rounded-xl bg-[#f2f2f3] px-3"><Search aria-hidden="true" size={15} className="shrink-0 text-[#777b86]"/><span className="sr-only">{searchPlaceholder}</span><input ref={searchRef} type="search" value={query} onChange={(event) => { setQuery(event.target.value); setActive(0); }} onKeyDown={(event) => {
        if (event.key === "Escape") { event.preventDefault(); setOpen(false); triggerRef.current?.focus(); }
        else if (event.key === "ArrowDown") { event.preventDefault(); setActive((index) => Math.min(filtered.length - 1, index + 1)); }
        else if (event.key === "ArrowUp") { event.preventDefault(); setActive((index) => Math.max(0, index - 1)); }
        else if (event.key === "Enter" && filtered[active]) { event.preventDefault(); onChange(filtered[active].value); setOpen(false); triggerRef.current?.focus(); }
      }} placeholder={searchPlaceholder} className="min-w-0 flex-1 bg-transparent text-sm text-[#17191c] outline-none placeholder:text-[#a3a6af]"/></label></div>
      <div id={listId} role="listbox" aria-label={ariaLabel ?? placeholder} aria-busy={loading} className="max-h-64 overflow-y-auto p-1.5">
        {loading ? <p role="status" className="px-3 py-4 text-center text-sm text-[#777b86]">Loading options…</p> : filtered.length ? filtered.map((option, index) => <button key={option.value} type="button" role="option" aria-selected={option.value === value} onMouseEnter={() => setActive(index)} onClick={() => { onChange(option.value); setOpen(false); triggerRef.current?.focus(); }} className={`flex w-full items-center gap-2 rounded-xl px-3 py-2.5 text-left text-sm transition-colors ${index === active ? "bg-[#f2f2f3]" : "hover:bg-[#f7f7f8]"}`}><Check aria-hidden="true" size={15} className={option.value === value ? "text-[#1a1614]" : "text-transparent"}/><span className="min-w-0"><span className="block text-[#17191c]">{option.label}</span>{option.description && <span className="mt-0.5 block text-xs text-[#777b86]">{option.description}</span>}</span></button>) : <p className="px-3 py-4 text-center text-sm text-[#777b86]">{emptyMessage}</p>}
      </div>
    </div>}
  </div>;
}
