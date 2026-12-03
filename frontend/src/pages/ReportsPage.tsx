import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, Download, FileSpreadsheet, FileText } from "lucide-react";
import { api } from "@/services/api";
import { useAppContext } from "@/hooks/useProjectContext";
import { ReportPreview } from "@/components/SummaryWidgets";

export function ReportsPage() {
  const { activeProjectId, activeProject, pushToast } = useAppContext();
  const [downloading, setDownloading] = useState<string | null>(null);

  const { data: report, isLoading, error, refetch } = useQuery({
    queryKey: ["report", activeProjectId],
    queryFn: () => (activeProjectId ? api.getReportJson(activeProjectId) : Promise.reject(new Error("No project"))),
    enabled: Boolean(activeProjectId),
  });

  const handleExport = async (format: "pdf" | "csv" | "json") => {
    if (!activeProjectId) return;
    setDownloading(format);
    try {
      await api.downloadReport(activeProjectId, format);
      pushToast({ type: "success", title: `Exported ${format.toUpperCase()} Report` });
    } catch (err) {
      pushToast({
        type: "error",
        title: "Export Failed",
        message: err instanceof Error ? err.message : "Could not export report",
      });
    } finally {
      setDownloading(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900">NHAI DPR Appraisal Reports</h1>
          <p className="text-sm text-slate-600">
            {activeProject
              ? `Generate and export evidence-backed review report for ${activeProject.name}`
              : "Select a project to generate an appraisal report."}
          </p>
        </div>

        {activeProjectId && (
          <div className="flex flex-wrap gap-2">
            <button
              disabled={Boolean(downloading)}
              onClick={() => handleExport("pdf")}
              className="inline-flex items-center gap-1.5 rounded-md bg-[#0F2942] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#193d60] disabled:opacity-50"
            >
              <FileText className="h-4 w-4" /> {downloading === "pdf" ? "Generating PDF..." : "Export PDF"}
            </button>
            <button
              disabled={Boolean(downloading)}
              onClick={() => handleExport("csv")}
              className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              <FileSpreadsheet className="h-4 w-4" /> {downloading === "csv" ? "Exporting..." : "Export CSV"}
            </button>
            <button
              disabled={Boolean(downloading)}
              onClick={() => handleExport("json")}
              className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              <Download className="h-4 w-4" /> Export JSON
            </button>
            <button
              onClick={() => refetch()}
              className="rounded-md border border-slate-300 bg-slate-50 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100"
            >
              Refresh Preview
            </button>
          </div>
        )}
      </div>

      {report?.report_status === "partial_extraction_warnings" && (
        <div className="flex items-center gap-2 rounded-lg border border-amber-300 bg-amber-50 p-3 text-xs text-amber-950">
          <AlertTriangle className="h-4 w-4 shrink-0 text-amber-700" />
          <span>
            <strong>Partial Report Warning:</strong> One or more documents in this project have incomplete OCR or failed extraction. Verify before final submission.
          </span>
        </div>
      )}

      {!activeProjectId ? (
        <div className="rounded-lg border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-500">
          Please select an active project first.
        </div>
      ) : error ? (
        <div className="rounded-lg border border-red-200 bg-red-50 p-6 text-sm text-red-800">
          Failed to generate report preview.{" "}
          <button onClick={() => refetch()} className="ml-2 font-semibold underline">
            Retry
          </button>
        </div>
      ) : isLoading ? (
        <div className="rounded-lg border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
          Compiling DPR Review Report...
        </div>
      ) : report ? (
        <ReportPreview report={report} />
      ) : null}
    </div>
  );
}
