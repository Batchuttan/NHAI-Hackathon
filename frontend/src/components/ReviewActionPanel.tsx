import { useState } from "react";
import { Check, Eye, MessageSquarePlus, X } from "lucide-react";
import type { Finding } from "@/types";
import { formatDateTime } from "@/lib/utils";

export function ReviewActionPanel({
  finding,
  defaultReviewer,
  onSubmitAction,
  isSubmitting,
}: {
  finding: Finding;
  defaultReviewer: string;
  onSubmitAction: (actionType: "mark_reviewed" | "accept" | "reject" | "resolve" | "comment", comment: string, reviewer: string) => void;
  isSubmitting: boolean;
}) {
  const [comment, setComment] = useState("");
  const [reviewerName, setReviewerName] = useState(defaultReviewer || "NHAI Domain Reviewer");

  const handleAction = (actionType: "mark_reviewed" | "accept" | "reject" | "resolve" | "comment") => {
    onSubmitAction(actionType, comment.trim(), reviewerName.trim() || "NHAI Domain Reviewer");
    if (actionType === "comment" || comment.trim()) {
      setComment("");
    }
  };

  return (
    <div className="rounded-lg border border-slate-200 bg-white p-4 shadow-xs">
      <div className="flex items-center justify-between border-b border-slate-100 pb-3">
        <div>
          <h4 className="text-sm font-semibold text-slate-900">Expert Review & Sign-Off</h4>
          <p className="text-xs text-slate-500">
            This system assists NHAI reviewers and does not replace Principal/Domain Experts or Appraisal Committees.
          </p>
        </div>
      </div>

      <div className="mt-3 space-y-3">
        <div>
          <label className="block text-xs font-medium text-slate-700">Reviewer Name / Role</label>
          <input
            type="text"
            value={reviewerName}
            onChange={(e) => setReviewerName(e.target.value)}
            className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm focus:border-[#0F2942] focus:outline-none"
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-700">Reviewer Notes / Compliance Remarks</label>
          <textarea
            rows={2}
            value={comment}
            onChange={(e) => setComment(e.target.value)}
            placeholder="Record verification notes, IRC/MoRTH clause check, or instruction to DPR consultant..."
            className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-[#0F2942] focus:outline-none"
          />
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            disabled={isSubmitting}
            onClick={() => handleAction("mark_reviewed")}
            className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            <Eye className="h-3.5 w-3.5" /> Mark Reviewed
          </button>
          <button
            disabled={isSubmitting}
            onClick={() => handleAction("accept")}
            className="inline-flex items-center gap-1.5 rounded-md bg-emerald-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-800 disabled:opacity-50"
          >
            <Check className="h-3.5 w-3.5" /> Accept Finding
          </button>
          <button
            disabled={isSubmitting}
            onClick={() => handleAction("reject")}
            className="inline-flex items-center gap-1.5 rounded-md border border-red-200 bg-red-50 px-3 py-1.5 text-xs font-semibold text-red-700 hover:bg-red-100 disabled:opacity-50"
          >
            <X className="h-3.5 w-3.5" /> Reject Finding
          </button>
          <button
            disabled={isSubmitting}
            onClick={() => handleAction("resolve")}
            className="inline-flex items-center gap-1.5 rounded-md bg-[#0F2942] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#193d60] disabled:opacity-50"
          >
            Mark Resolved
          </button>
          <button
            disabled={isSubmitting || !comment.trim()}
            onClick={() => handleAction("comment")}
            className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-50"
          >
            <MessageSquarePlus className="h-3.5 w-3.5" /> Add Comment
          </button>
        </div>
      </div>

      {finding.review_actions && finding.review_actions.length > 0 && (
        <div className="mt-4 border-t border-slate-100 pt-3">
          <h5 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Audit Trail ({finding.review_actions.length})
          </h5>
          <div className="mt-2 space-y-2">
            {finding.review_actions.map((act) => (
              <div key={act.id} className="rounded border border-slate-100 bg-slate-50 px-3 py-2 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold text-slate-800">{act.reviewer_name}</span>
                  <span className="font-mono text-slate-500">{formatDateTime(act.created_at)}</span>
                </div>
                <p className="mt-0.5 text-slate-600">
                  Action: <span className="font-medium capitalize">{act.action_type.replace("_", " ")}</span>{" "}
                  ({act.previous_status} → <strong>{act.new_status}</strong>)
                </p>
                {act.comment && <p className="mt-1 text-slate-800">“{act.comment}”</p>}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
