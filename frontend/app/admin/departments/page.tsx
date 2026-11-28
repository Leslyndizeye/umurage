import { UserMenu } from "@/components/user-menu";
import { DepartmentCatalogue } from "@/features/departments/department-catalogue";

export default function DepartmentsPage() {
  return (
    <main className="min-h-screen">
      <header className="bg-ink px-6 py-4 text-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between">
          <h1 className="text-xl font-bold">UMURAGE Department Catalogue</h1>
          <UserMenu />
        </div>
      </header>
      <div className="mx-auto max-w-6xl px-6 py-8">
        <DepartmentCatalogue />
      </div>
    </main>
  );
}
