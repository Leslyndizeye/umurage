import { WorkspaceLayout } from "@/components/workspace-layout";

export const dynamic = "force-dynamic";
export const revalidate = 0;
export const fetchCache = "force-no-store";

export default function AuthenticatedLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <WorkspaceLayout>{children}</WorkspaceLayout>;
}
