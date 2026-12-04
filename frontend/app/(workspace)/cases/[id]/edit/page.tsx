import { CaseWorkspace } from "@/features/cases/case-workspace";

export default async function EditCasePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <CaseWorkspace mode="edit" caseId={id}/>;
}
