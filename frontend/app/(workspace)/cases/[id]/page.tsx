import { CaseWorkspace } from "@/features/cases/case-workspace";

export default async function CaseDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <CaseWorkspace mode="detail" caseId={id}/>;
}
