"use client";

import { useEffect, useMemo, useState } from "react";

import type { CaseRecord, CaseReview, LegalOpinionVersion } from "./case-api";
import { getCaseReviews, getOpinionVersions } from "./case-api";

const stages = [
  { key: "ASSIGNED_STAFF", name: "Assigned Staff (Legal Officer)" },
  { key: "SUPERVISOR", name: "Supervisor" },
  { key: "DIRECTOR", name: "Director" },
  { key: "COMMISSIONER", name: "Commissioner" },
  { key: "COMMISSIONER_GENERAL", name: "Commissioner General" },
];

const descriptions = {
  "Not Started": "No Legal Opinion has been started for this case.",
  "In Preparation": "The Legal Officer is preparing the Legal Opinion. It has not yet been submitted for approval.",
  "Under Review": "The Legal Opinion has been submitted and is currently going through the approval process.",
  "Returned for Correction": "The Legal Opinion has been returned for corrections. The responsible Legal Officer can review the comments and make the necessary changes.",
  "Awaiting Commissioner General": "The Legal Opinion has completed the previous approval stages and is awaiting final approval and signature from the Commissioner General.",
  "Approved and Signed": "The Commissioner General has approved and signed the Legal Opinion. The final approved document is available.",
};

type OpinionStatus = keyof typeof descriptions;

export function WorkflowProgress({ record }: { record: CaseRecord }) {
  const [versions, setVersions] = useState<LegalOpinionVersion[]>([]);
  const [reviews, setReviews] = useState<CaseReview[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    if (record.status === "DRAFT") return;
    let active = true;
    Promise.all([getOpinionVersions(record.id), getCaseReviews(record.id)])
      .then(([nextVersions, nextReviews]) => {
        if (!active) return;
        setVersions(nextVersions);
        setReviews(nextReviews);
      })
      .catch(() => {
        if (active) setError("Legal Opinion progress could not be loaded.");
      });
    return () => { active = false; };
  }, [record.id, record.status, record.version]);

  const submitted = reviews.some((review) => review.stage === "ASSIGNED_STAFF" && review.action === "SUBMIT");
  const latestReturn = useMemo(() => [...reviews].reverse().find((review) => review.action === "RETURN_FOR_CORRECTION"), [reviews]);
  const signed = reviews.some((review) => review.stage === "COMMISSIONER_GENERAL" && review.action === "SIGN");
  const status: OpinionStatus = record.status === "RETURNED_FOR_CORRECTION" && latestReturn
    ? "Returned for Correction"
    : signed
      ? "Approved and Signed"
      : submitted && record.workflow_stage === "COMMISSIONER_GENERAL"
        ? "Awaiting Commissioner General"
        : submitted
          ? "Under Review"
          : versions.length > 0
            ? "In Preparation"
            : "Not Started";
  const showStages = submitted;

  function stateForStage(stage: typeof stages[number]["key"]): "Completed" | "Current stage" | "Pending" | "Returned for Correction" {
    const stageReviews = reviews.filter((review) => review.stage === stage);
    if (record.status === "RETURNED_FOR_CORRECTION" && latestReturn?.stage === stage) return "Returned for Correction";
    if (record.workflow_stage === stage && record.status !== "COMPLETED") return "Current stage";
    if (stage === "ASSIGNED_STAFF" && stageReviews.some((review) => review.action === "SUBMIT")) {
      return "Completed";
    }
    if (stage === "COMMISSIONER_GENERAL" && stageReviews.some((review) => review.action === "SIGN")) return "Completed";
    if (stageReviews.at(-1)?.action === "APPROVE") return "Completed";
    return "Pending";
  }

  return <section className="mt-4 border-b border-[#e7e5e1] pb-5" aria-labelledby="workflow-progress-title">
    <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
      <p className="section-kicker">Legal Opinion progress</p>
      <h3 id="workflow-progress-title" className="text-lg font-semibold text-[#17191c]">{status}</h3>
    </div>
    <p className="mt-1 text-sm leading-6 text-[#626b70]">{descriptions[status]}</p>
    {error && <p role="alert" className="mt-3 text-sm text-[#9b3e35]">{error}</p>}
    {showStages && <div className="mt-4">
      <h4 className="mb-3 text-xs font-semibold uppercase tracking-wide text-[#626b70]">Five-stage approval workflow</h4>
      <ol className="flex overflow-x-auto pb-2" aria-label="Five-stage workflow progress">
        {stages.map(({ key, name }, index) => {
          const state = stateForStage(key);
          const completed = state === "Completed";
          const current = state === "Current stage";
          const returned = state === "Returned for Correction";
          const classes = completed ? "bg-[#287a58] text-white" : current ? "bg-[#246bfd] text-white" : returned ? "border-2 border-[#246bfd] bg-white text-[#1e2428]" : "border border-[#b8b8b8] bg-white text-[#626b70]";
          return <li key={key} className="min-w-[155px] flex-1">
            <div className="flex items-center">
              <span className={`grid size-8 shrink-0 place-items-center rounded-full text-xs font-semibold ${classes}`} aria-label={`${name}: ${state}`}>{completed ? "✓" : index + 1}</span>
              {index < stages.length - 1 && <span aria-hidden="true" className={`h-px min-w-8 flex-1 ${completed ? "bg-[#287a58]" : "bg-[#c8c8c8]"}`}/>}
            </div>
            <p className="mt-2 max-w-[145px] text-xs font-medium text-[#1e2428]">{name}</p>
            <p className={`mt-1 text-[10px] ${returned ? "font-semibold text-[#913f36]" : current ? "font-semibold text-[#246bfd]" : "text-[#626b70]"}`}>{state}</p>
          </li>;
        })}
      </ol>
    </div>}
  </section>;
}
