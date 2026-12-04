"use client";

import { useRouter } from "next/navigation";

import { useWorkspaceUser } from "@/components/workspace-layout";
import { DepartmentCatalogue } from "@/features/departments/department-catalogue";

const DEPARTMENT_ADMIN_ROLES = ["ADMIN", "COMMISSIONER_GENERAL"];

export default function DepartmentsPage() {
  const router = useRouter();
  const user = useWorkspaceUser();

  if (!DEPARTMENT_ADMIN_ROLES.includes(user.role)) {
    return (
      <section className="mx-auto mt-10 w-full max-w-lg rounded-xl border border-[#e7e5e1] bg-white px-6 py-8 shadow-sm sm:px-9">
          <p className="section-kicker">UMURAGE <span className="px-1 text-[#9f9a8d]">/</span> Access</p>
          <h1 className="mt-4 text-[25px] font-semibold tracking-[-.035em] text-[#1e2428]">Access Denied</h1>
          <p className="mt-3 text-[12px] leading-6 text-[#666c64]">
            Your account does not have permission to manage departments.
          </p>
          <button
            type="button"
            onClick={() => router.push("/dashboard")}
            className="mt-6 min-h-10 bg-[#1e2428] px-4 text-[10px] font-semibold uppercase tracking-[.12em] text-white transition-colors hover:bg-[#307e99]"
          >
            Return to dashboard
          </button>
      </section>
    );
  }

  return <DepartmentCatalogue />;
}
