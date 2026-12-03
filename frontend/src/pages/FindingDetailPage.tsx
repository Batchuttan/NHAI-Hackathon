import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, Download, ExternalLink, ShieldAlert } from "lucide-react";
import { api } from "@/services/api";
import { useAppContext } from "@/hooks/useProjectContext";
import { ConfidenceBadge, SeverityBadge, StatusBadge } from "@/components/Badges";
import { EvidencePanel, ReferenceCitation } from "@/components/EvidencePanel";
import { ReviewActionPanel } from "@/components/ReviewActionPanel";

export function FindingDetailPage() {
  const { findingId } = useParams<{ findingId: string }>();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { user, pushToast, refreshAll } = useAppContext();

  const { data: finding, isLoading, error } = useQuery({
    queryKey: ["finding", findingId],
    queryFn: () => (findingId ? api.getFinding(findingId) : Promise.reject(new Error("Missing ID"))),
    enabled: Boolean(findingId),
  });

  const reviewMutation = useMutation({
    mutationFn: (payload: {
      action_type: "mark_reviewed" | "accept" | "reject" | "resolve" | "comment";
      reviewer_name: string;
      comment?: string;
    }) => {
      if (!findingId) throw new Error("Missing finding ID");
      return api.reviewFinding(findingId, payload);
    },
    onSuccess: (updated) => {
      queryClient.setQueryData(["finding", findingId], updated);
      refreshAll();
      pushToast({
        type: "success",
        title: "Review Action Recorded",
        message: `Finding ${updated.finding_code} status is now '${updated.status}'.`,
      });
    },
    onError: (err: Error) => {
      pushToast({ type: "error", title: "Review Error", message: err.message });
    },
  });

  const handleExportFindingJson = () => {
    if (!finding) return;
    const blob = new Blob([JSON.stringify(finding, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${finding.finding_code}_finding_evidence.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  if (isLoading) {
    return <div className="p-8 text-center text-sm text-slate-500">Loading finding evidence...</div>;
  }

  if (error || !finding) {
    return (
      <div className="rounded-lg border border-red-200 bg-red-50 p-6 text-sm text-red-800">
        Could not load finding details.
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <button
          onClick={() => navigate("/findings")}
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#0F2942] hover:underline"
        >
          <ArrowLeft className="h-4 w-4" /> Back to Findings List
        </button>

        <button
          onClick={handleExportFindingJson}
          className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
        >
          <Download className="h-3.5 w-3.5" /> Export Finding (JSON)
        </button>
      </div>

      {/* Mandatory AI Review Banner */}
      <div className="flex items-start gap-2.5 rounded-lg border border-amber-300 bg-amber-50 p-3.5 text-xs text-amber-950">
        <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
        <div>
          <strong>{finding.ai_notice}</strong> Automated observations support NHAI Principal/Domain
          Experts and Appraisal Committees and are never final engineering approvals.
        </div>
      </div>

      {/* Header & Summary Card */}
      <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="rounded bg-[#0F2942] px-2.5 py-1 font-mono text-sm font-bold text-white">
              {finding.finding_code}
            </span>
            <SeverityBadge severity={finding.severity} />
            <span className="rounded bg-slate-100 px-2.5 py-1 text-xs font-semibold text-slate-700">
              {finding.category}
            </span>
          </div>
          <div className="flex items-center gap-2">
            <ConfidenceBadge confidence={finding.confidence} />
            <StatusBadge status={finding.status} />
          </div>
        </div>

        <h1 className="mt-4 text-lg font-bold text-slate-900">{finding.title}</h1>
        <p className="mt-1.5 text-sm text-slate-700">{finding.description}</p>

        {/* Source A vs Source B Comparison Matrix */}
        <div className="mt-5 grid gap-4 md:grid-cols-3">
          <div className="rounded-md border border-blue-200 bg-blue-50/40 p-3.5">
            <p className="text-[11px] font-bold uppercase tracking-wider text-blue-800">Source A (Primary)</p>
            <p className="mt-1 text-sm font-semibold text-slate-900">{finding.source_document_name}</p>
            <p className="mt-0.5 font-mono text-xs text-slate-600">Page: {finding.source_page || "N/A"}</p>
            <p className="mt-2 font-mono text-base font-bold text-blue-900">
              {finding.source_value || "—"}
            </p>
            {finding.source_document_id && (
              <button
                onClick={() =>
                  navigate(`/documents?docId=${finding.source_document_id}&page=${finding.source_page || 1}`)
                }
                className="mt-2 inline-flex items-center gap-1 text-xs font-semibold text-blue-800 hover:underline"
              >
                Open in Document Viewer <ExternalLink className="h-3 w-3" />
              </button>
            )}
          </div>

          <div className="rounded-md border border-amber-200 bg-amber-50/40 p-3.5">
            <p className="text-[11px] font-bold uppercase tracking-wider text-amber-800">
              Source B / Comparison
            </p>
            <p className="mt-1 text-sm font-semibold text-slate-900">
              {finding.related_document_name || "Expected Schema / Cross-Reference"}
            </p>
            <p className="mt-0.5 font-mono text-xs text-slate-600">
              Page: {finding.related_page || "N/A"}
            </p>
            <p className="mt-2 font-mono text-base font-bold text-amber-900">
              {finding.related_value || "—"}
            </p>
            {finding.related_document_id && (
              <button
                onClick={() =>
                  navigate(`/documents?docId=${finding.related_document_id}&page=${finding.related_page || 1}`)
                }
                className="mt-2 inline-flex items-center gap-1 text-xs font-semibold text-amber-800 hover:underline"
              >
                Open in Document Viewer <ExternalLink className="h-3 w-3" />
              </button>
            )}
          </div>

          <div className="rounded-md border border-slate-200 bg-slate-50 p-3.5">
            <p className="text-[11px] font-bold uppercase tracking-wider text-slate-600">
              Observed Discrepancy
            </p>
            <p className="mt-1 font-mono text-lg font-bold text-red-700">
              {finding.difference_summary || "Inconsistency"}
            </p>
            <p className="mt-2 text-xs text-slate-600">
              <strong>Why Flagged:</strong> {finding.why_inconsistent}
            </p>
          </div>
        </div>

        {/* Explainability Breakdown */}
        <div className="mt-5 grid gap-4 md:grid-cols-2">
          <div className="rounded-md border border-slate-200 bg-slate-50 p-3.5">
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-600">
              Grounded Reasoning &amp; AI Explanation
            </h4>
            <p className="mt-1.5 text-xs leading-relaxed text-slate-800">
              {finding.ai_explanation || finding.why_inconsistent}
            </p>
          </div>
          <div className="rounded-md border border-slate-200 bg-slate-50 p-3.5">
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-600">
              Suggested Compliance / Review Action
            </h4>
            <p className="mt-1.5 text-xs leading-relaxed text-slate-800">{finding.suggested_action}</p>
          </div>
        </div>
      </div>

      {/* Reference Requirement */}
      <ReferenceCitation
        applicableRequirement={finding.applicable_requirement}
        citation={finding.reference_citation_json}
      />

      {/* Traceable Source Evidence */}
      <div>
        <h2 className="mb-3 text-sm font-bold uppercase tracking-wider text-slate-700">
          Traceable Source Evidence ({finding.evidences.length})
        </h2>
        <EvidencePanel evidences={finding.evidences} />
      </div>

      {/* Human-in-the-loop Review */}
      <ReviewActionPanel
        finding={finding}
        defaultReviewer={user?.full_name || "NHAI Domain Reviewer"}
        isSubmitting={reviewMutation.isPending}
        onSubmitAction={(actionType, comment, reviewerName) =>
          reviewMutation.mutate({
            action_type: actionType,
            reviewer_name: reviewerName,
            comment: comment || undefined,
          })
        }
      />
    </div>
  );
}
