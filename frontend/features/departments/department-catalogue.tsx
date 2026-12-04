"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { CircleAlert } from "lucide-react";
import { Combobox } from "@/components/ui/combobox";

import { departmentSchema, type DepartmentValues } from "@/lib/schemas";
import { createDepartment, listDepartments, updateDepartment, type Department } from "./department-api";

export function DepartmentCatalogue() {
  const [departments, setDepartments] = useState<Department[]>([]);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [search, setSearch] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [unitType, setUnitType] = useState("DEPARTMENT");
  const [parentId, setParentId] = useState("");
  const { register, handleSubmit, reset, formState: { errors, isSubmitting } } = useForm<DepartmentValues>({ resolver: zodResolver(departmentSchema), mode: "onBlur", reValidateMode: "onChange" });

  useEffect(() => {
    listDepartments()
      .then(setDepartments)
      .catch((requestError) => setError(requestError instanceof Error ? requestError.message : "Unable to load departments"))
      .finally(() => setIsLoading(false));
  }, []);

  async function onSubmit(values: DepartmentValues) {
    setError("");
    setSuccess("");
    try {
      await createDepartment({ ...values, unit_type: unitType, parent_id: parentId || null });
      reset();
      setSuccess("Organizational unit added. Confirm its name and reporting line against RRA's internal directory.");
      try {
        setDepartments(await listDepartments());
      } catch {
        setError("The department was added, but the directory could not be refreshed. Reload the page to see the latest list.");
      }
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unable to create department");
    }
  }

  async function changeUnit(id: string, values: Parameters<typeof updateDepartment>[1]) {
    setError("");
    try { await updateDepartment(id, values); setDepartments(await listDepartments()); }
    catch (requestError) { setError(requestError instanceof Error ? requestError.message : "Unable to update organizational unit"); }
  }

  async function renameUnit(department: Department) {
    const name = window.prompt("Organizational unit name", department.name)?.trim();
    if (name && name !== department.name) await changeUnit(department.id, { name });
  }

  const filteredDepartments = departments.filter((department) =>
    `${department.name} ${department.code ?? ""}`.toLowerCase().includes(search.trim().toLowerCase()),
  );

  return (
    <div>
      <section className="relative mb-8 overflow-hidden border-b border-[#d8d4ca] pb-6 pt-1">
        <p className="section-kicker">Directory <span className="px-1.5 text-[#a09c90]">/</span> Administration</p>
        <div className="relative mt-3 flex flex-wrap items-end justify-between gap-4">
          <div><h2 className="text-[27px] font-semibold leading-tight tracking-[-.04em] text-[#1e2428] sm:text-[32px]">Department catalogue</h2><p className="mt-2 max-w-xl text-[12px] leading-5 text-[#70746d]">Maintain the department directory for the Rwanda Revenue Authority Law Department.</p></div>
          <span className="flex items-center gap-2 border-l border-[#c8c2b5] pl-3 text-[10px] font-medium text-[#666c64]"><span className="h-1.5 w-1.5 rotate-45 bg-[#307e99]"/>{departments.length} {departments.length === 1 ? "department" : "departments"}</span>
        </div>
      </section>

      <div className="grid items-start gap-7 xl:grid-cols-[minmax(270px,.7fr)_minmax(0,1.65fr)]">
        <section className="relative overflow-hidden rounded-xl border border-[#e7e5e1] bg-[#f8f9f8] p-5 sm:p-6">
          <p className="section-kicker relative">Directory setup <span className="ml-2 text-[#9c988d]">01</span></p>
          <h3 className="mt-3 text-[18px] font-semibold tracking-[-.025em] text-[#1e2428]">Add organizational unit</h3>
          <p className="mt-1.5 max-w-[260px] text-[11px] leading-5 text-[#686d65]">New entries remain marked awaiting confirmation until verified against RRA's internal directory.</p>
          <form onSubmit={handleSubmit(onSubmit)} className="relative mt-6 space-y-4">
            <div><label htmlFor="name" className="mb-1.5 block text-[11px] font-semibold text-[#343b36]">Department name <span className="text-[#307e99]">*</span></label><input id="name" aria-invalid={Boolean(errors.name)} aria-describedby={errors.name ? "department-name-error" : undefined} className={`w-full border bg-[#fffefa] px-3 py-2.5 text-[12px] text-[#1e2428] outline-none transition focus:border-[#246bfd] focus:ring-2 focus:ring-[#246bfd]/20 ${errors.name ? "border-[#a84b40]" : "border-[#d2cdc1]"}`} {...register("name")}/>{errors.name && <p id="department-name-error" role="alert" className="mt-1.5 flex items-start gap-1.5 text-[10px] leading-4 text-[#913f36]"><CircleAlert aria-hidden="true" size={12} className="mt-0.5 shrink-0"/>{errors.name.message}</p>}</div>
            <div><label htmlFor="code" className="mb-1.5 block text-[11px] font-semibold text-[#343b36]">Department code <span className="font-normal text-[#7c8078]">· Optional</span></label><input id="code" aria-invalid={Boolean(errors.code)} aria-describedby={errors.code ? "department-code-error" : undefined} className={`w-full border bg-[#fffefa] px-3 py-2.5 text-[12px] text-[#1e2428] outline-none transition focus:border-[#246bfd] focus:ring-2 focus:ring-[#246bfd]/20 ${errors.code ? "border-[#a84b40]" : "border-[#d2cdc1]"}`} {...register("code")}/>{errors.code && <p id="department-code-error" role="alert" className="mt-1.5 flex items-start gap-1.5 text-[10px] leading-4 text-[#913f36]"><CircleAlert aria-hidden="true" size={12} className="mt-0.5 shrink-0"/>{errors.code.message}</p>}</div>
            <div><label htmlFor="unit-type" className="mb-1.5 block text-[11px] font-semibold text-[#343b36]">Organizational level</label><select id="unit-type" value={unitType} onChange={(event) => { setUnitType(event.target.value); if (!["DIVISION", "UNIT"].includes(event.target.value)) setParentId(""); }} className="w-full border border-[#d2cdc1] bg-[#fffefa] px-3 py-2.5 text-[12px]"><option value="EXECUTIVE_OFFICE">Executive office</option><option value="DEPARTMENT">Department</option><option value="DIVISION">Division</option><option value="UNIT">Unit</option></select></div>
            {["DIVISION", "UNIT"].includes(unitType) && <div><label htmlFor="unit-parent" className="mb-1.5 block text-[11px] font-semibold text-[#343b36]">Parent department</label><Combobox id="unit-parent" aria-label="Parent department" value={parentId} options={[{ value: "", label: "No parent specified" }, ...departments.filter((department) => department.is_active && ["DEPARTMENT", "EXECUTIVE_OFFICE"].includes(department.unit_type)).map((department) => ({ value: department.id, label: department.name }))]} onChange={setParentId} placeholder="No parent specified" searchPlaceholder="Search parent departments" className="w-full"/></div>}
            {success && <p role="status" className="border-l-2 border-[#307e99] bg-[#fffefa]/80 px-3 py-2.5 text-[10px] leading-5 text-[#286344]">{success}</p>}
            <button type="submit" disabled={isSubmitting} className="flex min-h-10 w-full items-center justify-between bg-[#1e2428] px-4 text-[10px] font-semibold uppercase tracking-[.12em] text-white transition-colors hover:bg-[#307e99] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#246bfd] disabled:cursor-not-allowed disabled:opacity-60"><span>{isSubmitting ? "Adding unit…" : "Add organizational unit"}</span><span aria-hidden="true" className="text-base">→</span></button>
          </form>
        </section>

        <section className="min-w-0 overflow-hidden rounded-xl border border-[#e7e5e1] bg-white">
          <div className="flex flex-wrap items-end justify-between gap-4 px-5 py-4 sm:px-6">
            <div><p className="section-kicker">Official directory</p><h3 className="mt-1.5 text-[15px] font-semibold tracking-[-.02em] text-[#1e2428]">Department records</h3></div>
            <label className="relative block w-full sm:w-[220px]"><span className="sr-only">Search departments</span><svg aria-hidden="true" viewBox="0 0 24 24" className="absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#787c74]" fill="none" stroke="currentColor" strokeWidth="1.5"><circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 5 5"/></svg><input type="search" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search by name or code" className="h-9 w-full border border-[#dedbd2] bg-[#faf9f5] pl-8 pr-3 text-[10px] outline-none transition focus:border-[#246bfd] focus:ring-2 focus:ring-[#246bfd]/15"/></label>
          </div>
          {error && <p role="alert" className="mx-5 mb-3 border-l-2 border-[#a84b40] bg-[#f7efec] px-3 py-2.5 text-[10px] leading-5 text-[#813a34] sm:mx-6">{error}</p>}
          <div className="table-scroll border-t border-[#e3dfd5]">
            <table className="w-full border-collapse text-left">
              <thead><tr className="border-b border-[#dedbd2] bg-[#f5f3ed] text-[9px] font-semibold uppercase tracking-[.14em] text-[#73766e]"><th scope="col" className="px-5 py-3 font-semibold sm:px-6">Organizational unit</th><th scope="col" className="px-5 py-3 font-semibold">Code / reporting line</th><th scope="col" className="px-5 py-3 font-semibold">Catalogue status</th><th scope="col" className="px-5 py-3 font-semibold">Manage</th></tr></thead>
              <tbody>
                {filteredDepartments.map((department) => <tr key={department.id} className="border-b border-[#ebe8e0] last:border-0 hover:bg-[#f8f6ef]"><td className="px-5 py-4 text-[12px] font-medium text-[#29322d] sm:px-6"><span>{department.name}</span><span className="mt-1 block text-[9px] text-[#85867f]">{department.unit_type.replaceAll("_", " ")}</span></td><td className="px-5 py-4 text-[10px] text-[#6d726b]"><span className="font-mono">{department.code ?? "—"}</span><Combobox aria-label={`Reporting line for \${department.name}`} className="mt-1 max-w-52" value={department.parent_id ?? ""} disabled={!['DIVISION', 'UNIT'].includes(department.unit_type)} options={[{ value: "", label: "No parent specified" }, ...departments.filter((parent) => parent.is_active && ["DEPARTMENT", "EXECUTIVE_OFFICE"].includes(parent.unit_type) && parent.id !== department.id).map((parent) => ({ value: parent.id, label: parent.name }))]} onChange={(value) => void changeUnit(department.id, { parent_id: value || null })} placeholder="No parent specified" searchPlaceholder="Search parent departments"/></td><td className="px-5 py-4"><select aria-label={`Verification status for ${department.name}`} className="max-w-44 bg-transparent text-[10px] text-[#777a72]" value={department.verification_status} onChange={(event) => void changeUnit(department.id, { verification_status: event.target.value })}><option value="AWAITING_CONFIRMATION">Awaiting confirmation</option><option value="PUBLIC_REFERENCE">Public reference</option><option value="CONFIRMED_INTERNAL">Confirmed internally</option></select><span className="mt-1 block text-[9px] text-[#85867f]">{department.is_active ? "Active" : "Inactive"}</span></td><td className="px-5 py-4"><div className="flex flex-wrap gap-2"><button type="button" className="text-[10px] text-[#2768f5] underline" onClick={() => void renameUnit(department)}>Rename</button><button type="button" className="text-[10px] text-[#777b86] underline" onClick={() => void changeUnit(department.id, { is_active: !department.is_active })}>{department.is_active ? "Deactivate" : "Reactivate"}</button></div></td></tr>)}
                {isLoading && <tr><td colSpan={4} role="status" className="px-5 py-12 text-center text-[10px] text-[#777b73] sm:px-6">Loading organizational records…</td></tr>}
                {!isLoading && filteredDepartments.length === 0 && <tr><td colSpan={4} className="px-5 py-12 text-center sm:px-6"><p className="text-[12px] font-medium text-[#414840]">{departments.length ? "No matching units" : "No organizational records"}</p><p className="mt-1.5 text-[10px] text-[#85867f]">{departments.length ? "Try another search term." : "New records will be listed here."}</p></td></tr>}
              </tbody>
            </table>
          </div>
          <div className="flex items-center justify-between border-t border-[#e3dfd5] px-5 py-3 text-[9px] text-[#86877e] sm:px-6"><span>RRA · Law Department</span><span>{filteredDepartments.length} shown</span></div>
        </section>
      </div>
    </div>
  );
}
