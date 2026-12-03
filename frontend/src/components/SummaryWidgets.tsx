import type { Project, ReportPayload, ValidationRun } from "@/types";
import { CheckCircle2, FileWarning, FolderKanban, ShieldCheck } from "lucide-react";

export function ProjectCard({
  project,
  isActive,
  onSelect,
}: {
  project: Project;
  isActive: boolean;
  onSelect: () => void;
}) {
  return (
    <div
      onClick={onSelect}
      className={`cursor-pointer rounded-lg border bg-white p-4 transition ${
        isActive ? "border-[#0F2942] ring-2 ring-[#0F2942]/15" : "border-slate-200 hover:border-slate-300"
      }`}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2">
          <FolderKanban className="h-4 w-4 text-[#0F2942]" />
          <h4 className="text-sm font-semibold text-slate-900">{project.name}</h4>
        </div>
        {project.is_synthetic_demo && (
          <span className="rounded bg-amber-100 px-2 py-0.5 text-[10px] font-bold uppercase text-amber-800">
            Synthetic Demo
          </span>
        )}
      </div>
      <p className="mt-1 text-xs text-slate-500">
        {project.highway_number} {project.state ? `• ${project.state}` : ""}{" "}
        {project.length_km ? `• ${project.length_km} km` : ""}
      </p>
      <div className="mt-3 grid grid-cols-3 gap-2 border-t border-slate-100 pt-2.5 text-center text-xs">
        <div>
          <p className="font-mono font-bold text-slate-900">{project.counts.total_documents}</p>
          <p className="text-[11px] text-slate-500">Docs</p>
        </div>
        <div>
          <p className="font-mono font-bold text-slate-900">{project.counts.total_findings}</p>
          <p className="text-[11px] text-slate-500">Findings</p>
        </div>
        <div>
          <p className="font-mono font-bold text-red-700">
            {project.counts.critical_findings + project.counts.major_findings}
          </p>
          <p className="text-[11px] text-slate-500">Crit/Major</p>
        </div>
      </div>
    </div>
  );
}

export function ValidationSummary({ run }: { run: ValidationRun | null }) {
  if (!run) {
    return (
      <div className="rounded-lg border border-dashed border-slate-300 bg-white p-6 text-center text-sm text-slate-500">
        No validation run recorded yet for this project. Click <strong>Run Full Validation</strong> to begin automated checks.
      </div>
    );
  }
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-4 shadow-xs">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
        <div className="flex items-center gap-2">
          <ShieldCheck className="h-5 w-5 text-[#0F2942]" />
          <div>
            <h3 className="text-sm font-semibold text-slate-900">Latest Run: {run.module_name}</h3>
            <p className="text-xs text-slate-500">Completed in {run.duration_ms} ms</p>
          </div>
        </div>
        <div className="flex flex-wrap gap-3 text-xs">
          <span className="font-mono font-semibold text-slate-700">Total: {run.total_checks}</span>
          <span className="inline-flex items-center gap-1 font-mono font-semibold text-emerald-700">
            <CheckCircle2 className="h-3.5 w-3.5" /> Passed: {run.passed_checks}
          </span>
          <span className="inline-flex items-center gap-1 font-mono font-semibold text-amber-700">
            <FileWarning className="h-3.5 w-3.5" /> Warnings: {run.warning_checks}
          </span>
          <span className="font-mono font-semibold text-red-700">Failed: {run.failed_checks}</span>
        </div>
      </div>
    </div>
  );
}

export function ReportPreview({ report }: { report: ReportPayload }) {
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-6 shadow-xs">
      <div className="border-b-2 border-[#0F2942] pb-4">
        <p className="text-xs font-bold uppercase tracking-widest text-[#0F2942]">
          National Highways Authority of India — Appraisal Support Output
        </p>
        <h2 className="mt-1 text-xl font-bold text-slate-900">{report.report_title}</h2>
        {report.project.is_synthetic_demo && (
          <p className="mt-2 inline-block rounded bg-amber-100 px-2.5 py-1 text-xs font-semibold text-amber-900">
            SYNTHETIC DEMO DATA — For Hackathon Demonstration Only (Not Official NHAI Submission)
          </p>
        )}
      </div>

      <div className="mt-4 grid gap-3 rounded-md bg-slate-50 p-4 text-xs sm:grid-cols-3">
        <div>
          <span className="text-slate-500">Project:</span>{" "}
          <strong className="text-slate-900">{report.project.name}</strong>
        </div>
        <div>
          <span className="text-slate-500">Highway:</span>{" "}
          <strong className="text-slate-900">{report.project.highway_number}</strong>
        </div>
        <div>
          <span className="text-slate-500">Review Date:</span>{" "}
          <strong className="text-slate-900">{report.project.review_date}</strong>
        </div>
      </div>

      <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div className="rounded border border-slate-200 p-3 text-center">
          <p className="text-xs text-slate-500">Total Checks</p>
          <p className="font-mono text-lg font-bold">{report.validation_summary.total_checks}</p>
        </div>
        <div className="rounded border border-slate-200 p-3 text-center">
          <p className="text-xs text-slate-500">Passed</p>
          <p className="font-mono text-lg font-bold text-emerald-700">{report.validation_summary.passed}</p>
        </div>
        <div className="rounded border border-slate-200 p-3 text-center">
          <p className="text-xs text-slate-500">Warnings</p>
          <p className="font-mono text-lg font-bold text-amber-700">{report.validation_summary.warnings}</p>
        </div>
        <div className="rounded border border-slate-200 p-3 text-center">
          <p className="text-xs text-slate-500">Failed</p>
          <p className="font-mono text-lg font-bold text-red-700">{report.validation_summary.failed}</p>
        </div>
      </div>

      <div className="mt-5">
        <h3 className="text-sm font-semibold text-slate-900">
          Detailed Findings ({report.detailed_findings.length})
        </h3>
        <div className="mt-2 space-y-2.5">
          {report.detailed_findings.map((f) => (
            <div key={f.finding_code} className="rounded border border-slate-200 p-3 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-mono font-bold text-[#0F2942]">
                  {f.finding_code} • {f.severity} • {f.category}
                </span>
                <span className="text-slate-500">
                  Confidence: {f.confidence}% | Status: <strong>{f.review_status}</strong>
                </span>
              </div>
              <p className="mt-1 font-medium text-slate-900">{f.description}</p>
              <p className="mt-1 text-slate-600">
                <strong>Source:</strong> {f.source} | <strong>Comparison:</strong> {f.comparison}
              </p>
              <p className="mt-1 text-slate-600">
                <strong>Suggested Action:</strong> {f.suggested_action}
              </p>
              {f.reviewer_comments && f.reviewer_comments.length > 0 && (
                <div className="mt-1.5 rounded bg-slate-50 px-2 py-1 text-[11px] text-slate-700">
                  <strong>Reviewer Comments:</strong>{" "}
                  {f.reviewer_comments.map((rc, i) => (
                    <span key={i}>
                      {i > 0 ? " | " : ""}
                      {rc.reviewer} ({rc.action}): {rc.comment || rc.status}
                    </span>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      </div>

      <div className="mt-5 rounded border border-amber-200 bg-amber-50 p-3 text-xs text-amber-950">
        <strong>{report.disclaimer}</strong>
      </div>
    </div>
  );
}
