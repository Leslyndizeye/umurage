import type { CaseValues } from "./case-api";

export interface CaseRecoverySnapshot {
  ownerId: string;
  caseId: string | null;
  baseVersion: number | null;
  step: number;
  savedAt: string;
  values: CaseValues;
}

let recoverySnapshot: CaseRecoverySnapshot | null = null;

export function readCaseRecovery(): CaseRecoverySnapshot | null {
  return recoverySnapshot;
}

export function clearCaseRecovery(): void {
  recoverySnapshot = null;
}

export function saveCaseRecovery(snapshot: CaseRecoverySnapshot): void {
  recoverySnapshot = snapshot;
}
