"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";

import { departmentSchema, type DepartmentValues } from "@/lib/schemas";
import { createDepartment, listDepartments, type Department } from "./department-api";

export function DepartmentCatalogue() {
  const [departments, setDepartments] = useState<Department[]>([]);
  const [error, setError] = useState("");
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<DepartmentValues>({
    resolver: zodResolver(departmentSchema),
  });

  useEffect(() => {
    listDepartments()
      .then(setDepartments)
      .catch((requestError) => setError(requestError instanceof Error ? requestError.message : "Unable to load departments"));
  }, []);

  async function onSubmit(values: DepartmentValues) {
    setError("");
    try {
      await createDepartment(values);
      reset();
      setDepartments(await listDepartments());
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unable to create department");
    }
  }

  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_2fr]">
      <section className="rounded-lg bg-white p-6 shadow-sm">
        <h2 className="mb-4 text-lg font-bold text-ink">Add department</h2>
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div>
            <label htmlFor="name" className="mb-1 block text-sm font-semibold">Name</label>
            <input id="name" className="w-full rounded border border-ink/20 px-3 py-2" {...register("name")} />
            {errors.name && <p className="mt-1 text-sm text-ink">{errors.name.message}</p>}
          </div>
          <div>
            <label htmlFor="code" className="mb-1 block text-sm font-semibold">Code</label>
            <input id="code" className="w-full rounded border border-ink/20 px-3 py-2" {...register("code")} />
          </div>
          <button type="submit" disabled={isSubmitting} className="rounded bg-blue px-4 py-2 font-semibold text-white">
            {isSubmitting ? "Adding..." : "Add department"}
          </button>
        </form>
      </section>

      <section className="rounded-lg bg-white p-6 shadow-sm">
        <h2 className="mb-4 text-lg font-bold text-ink">Department catalogue</h2>
        {error && <p role="alert" className="mb-4 rounded bg-sand px-3 py-2 text-sm">{error}</p>}
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left">
            <thead>
              <tr className="border-b border-ink/20 text-sm">
                <th className="py-2">Name</th>
                <th className="py-2">Code</th>
                <th className="py-2">Status</th>
              </tr>
            </thead>
            <tbody>
              {departments.map((department) => (
                <tr key={department.id} className="border-b border-ink/10">
                  <td className="py-3">{department.name}</td>
                  <td className="py-3">{department.code ?? "—"}</td>
                  <td className="py-3">{department.is_active ? "Active" : "Inactive"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
