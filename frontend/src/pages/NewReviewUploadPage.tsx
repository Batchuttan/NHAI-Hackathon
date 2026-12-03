import { useEffect, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { AlertCircle, FileUp, Play, RefreshCw, Trash2, UploadCloud, XCircle } from "lucide-react";
import { api } from "@/services/api";
import { useAppContext } from "@/hooks/useProjectContext";
import { DOCUMENT_CATEGORIES } from "@/types";
import { formatBytes } from "@/lib/utils";
import { ProcessingStatus } from "@/components/Badges";

interface PendingFileItem {
  id: string;
  file: File;
  classification: string;
}

export function NewReviewUploadPage() {
  const navigate = useNavigate();
  const { activeProjectId, activeProject, pushToast, refreshAll } = useAppContext();
  const [queuedFiles, setQueuedFiles] = useState<PendingFileItem[]>([]);
  const [uploading, setUploading] = useState(false);
  const [uploadPct, setUploadPct] = useState(0);
  const [autoValidate, setAutoValidate] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);

  const { data: projectDocs = [], refetch: refetchDocs } = useQuery({
    queryKey: ["documents", activeProjectId],
    queryFn: () => (activeProjectId ? api.listDocuments(activeProjectId) : Promise.resolve([])),
    enabled: Boolean(activeProjectId),
    refetchInterval: (query) => {
      const list = query.state.data || [];
      return list.some((d) => ["queued", "parsing", "extracting"].includes(d.processing_status))
        ? 1500
        : false;
    },
  });

  const { data: jobs = [], refetch: refetchJobs } = useQuery({
    queryKey: ["jobs", activeProjectId],
    queryFn: () => (activeProjectId ? api.listProjectJobs(activeProjectId) : Promise.resolve([])),
    enabled: Boolean(activeProjectId),
    refetchInterval: (query) => {
      const list = query.state.data || [];
      return list.some((j) => ["Uploaded", "Queued", "Processing", "Extracting", "OCR Processing"].includes(j.status))
        ? 1500
        : false;
    },
  });

  useEffect(() => {
    refreshAll();
  }, [projectDocs.length, refreshAll]);

  const validateMutation = useMutation({
    mutationFn: () => {
      if (!activeProjectId) throw new Error("Select a project first");
      return api.runValidation(activeProjectId, "Full Validation");
    },
    onSuccess: (run) => {
      refreshAll();
      pushToast({
        type: "success",
        title: "Full Validation Completed",
        message: `${run.total_checks} checks executed (${run.failed_checks} failed, ${run.warning_checks} warnings).`,
      });
      navigate("/validation");
    },
    onError: (err: Error) => {
      pushToast({ type: "error", title: "Validation Error", message: err.message });
    },
  });

  const retryJobMutation = useMutation({
    mutationFn: api.retryJob,
    onSuccess: () => {
      refetchDocs();
      refetchJobs();
      refreshAll();
      pushToast({ type: "success", title: "Processing Retried" });
    },
    onError: (err: Error) => pushToast({ type: "error", title: "Retry Failed", message: err.message }),
  });

  const cancelJobMutation = useMutation({
    mutationFn: api.cancelJob,
    onSuccess: () => {
      refetchJobs();
      pushToast({ type: "info", title: "Job Cancelled" });
    },
  });

  const handleSelectFiles = (fileList: FileList | null) => {
    if (!fileList) return;
    setUploadError(null);
    const next: PendingFileItem[] = Array.from(fileList).map((file) => ({
      id: `${file.name}-${file.size}-${Math.random().toString(36).slice(2, 6)}`,
      file,
      classification: "Auto",
    }));
    setQueuedFiles((prev) => [...prev, ...next]);
  };

  const handleUploadAll = async () => {
    if (!activeProjectId) {
      pushToast({ type: "error", title: "No Active Project", message: "Create or select a project first." });
      return;
    }
    if (queuedFiles.length === 0) return;

    setUploading(true);
    setUploadPct(0);
    setUploadError(null);
    try {
      const groups: Record<string, File[]> = {};
      queuedFiles.forEach((item) => {
        groups[item.classification] = groups[item.classification] || [];
        groups[item.classification].push(item.file);
      });

      const entries = Object.entries(groups);
      for (let i = 0; i < entries.length; i++) {
        const [docType, files] = entries[i];
        await api.uploadDocumentsWithProgress(
          activeProjectId,
          files,
          docType,
          (pct) => setUploadPct(Math.round(((i + pct / 100) / entries.length) * 100)),
          autoValidate && i === entries.length - 1
        );
      }

      setQueuedFiles([]);
      await refetchDocs();
      await refetchJobs();
      refreshAll();
      pushToast({
        type: "success",
        title: "Documents Uploaded",
        message: "Parsing, OCR (if needed), and structured entity extraction started.",
      });
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to upload documents";
      setUploadError(msg);
      pushToast({ type: "error", title: "Upload Failed", message: msg });
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">New DPR Review &amp; Ingestion</h1>
          <p className="text-sm text-slate-600">
            Upload DPR volumes, Technical Schedules, GADs, Drawings, BOQs, and Cost Estimates for automated parsing.
          </p>
        </div>

        {projectDocs.length > 0 && (
          <button
            onClick={() => validateMutation.mutate()}
            disabled={validateMutation.isPending}
            className="inline-flex items-center gap-2 rounded-md bg-[#0F2942] px-4 py-2 text-xs font-semibold text-white hover:bg-[#193d60] disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5" />
            {validateMutation.isPending ? "Running Validation..." : "Proceed to Full Validation"}
          </button>
        )}
      </div>

      {!activeProject ? (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-5 text-sm text-amber-900">
          Please select or create a project on the <strong>Projects</strong> page before uploading DPR files.
        </div>
      ) : (
        <div className="rounded-lg border border-slate-200 bg-white p-5">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Target Project: <span className="text-slate-900">{activeProject.name}</span>
          </p>

          {uploadError && (
            <div className="mt-3 flex items-center justify-between gap-3 rounded-md border border-red-200 bg-red-50 p-3 text-xs text-red-800">
              <div className="flex items-center gap-2">
                <AlertCircle className="h-4 w-4 shrink-0 text-red-600" />
                <span>{uploadError}</span>
              </div>
              {queuedFiles.length > 0 && (
                <button
                  onClick={handleUploadAll}
                  className="inline-flex items-center gap-1 rounded border border-red-300 bg-white px-2.5 py-1 font-semibold text-red-700 hover:bg-red-50"
                >
                  <RefreshCw className="h-3 w-3" /> Retry
                </button>
              )}
            </div>
          )}

          <label className="mt-3 flex cursor-pointer flex-col items-center justify-center rounded-lg border-2 border-dashed border-slate-300 bg-slate-50 p-8 text-center transition hover:border-[#0F2942] hover:bg-slate-100/60">
            <UploadCloud className="h-10 w-10 text-[#0F2942]" />
            <p className="mt-2 text-sm font-semibold text-slate-900">
              Drop DPR documents here or click to browse
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Supported: PDF, DOCX, XLSX, XLS, CSV, PNG, JPG, TXT (max 50 MB per file • MIME/signature verified)
            </p>
            <input
              type="file"
              multiple
              accept=".pdf,.docx,.xlsx,.xls,.csv,.png,.jpg,.jpeg,.txt"
              onChange={(e) => handleSelectFiles(e.target.files)}
              className="hidden"
            />
          </label>

          {uploading && (
            <div className="mt-3">
              <div className="flex justify-between text-xs text-slate-600">
                <span>Uploading files to secure storage...</span>
                <span className="font-mono font-semibold">{uploadPct}%</span>
              </div>
              <div className="mt-1 h-2 w-full overflow-hidden rounded bg-slate-200">
                <div className="h-full bg-[#0F2942] transition-all" style={{ width: `${uploadPct}%` }} />
              </div>
            </div>
          )}

          {queuedFiles.length > 0 && (
            <div className="mt-5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-semibold text-slate-900">
                  Selected Files ({queuedFiles.length})
                </h3>
                <div className="flex items-center gap-4">
                  <label className="inline-flex items-center gap-1.5 text-xs text-slate-700">
                    <input
                      type="checkbox"
                      checked={autoValidate}
                      onChange={(e) => setAutoValidate(e.target.checked)}
                      className="rounded border-slate-300"
                    />
                    Auto-run validation after processing
                  </label>
                  <button
                    onClick={handleUploadAll}
                    disabled={uploading}
                    className="inline-flex items-center gap-2 rounded-md bg-emerald-700 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-800 disabled:opacity-50"
                  >
                    <FileUp className="h-4 w-4" />
                    {uploading ? "Uploading & Queuing..." : "Upload & Process All"}
                  </button>
                </div>
              </div>

              <div className="overflow-x-auto rounded border border-slate-200">
                <table className="min-w-full divide-y divide-slate-200 text-xs">
                  <thead className="bg-slate-50 text-left font-semibold text-slate-600">
                    <tr>
                      <th className="px-3 py-2">File Name</th>
                      <th className="px-3 py-2">Type</th>
                      <th className="px-3 py-2">Size</th>
                      <th className="px-3 py-2">Classification</th>
                      <th className="px-3 py-2 text-right">Remove</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {queuedFiles.map((item) => (
                      <tr key={item.id}>
                        <td className="px-3 py-2 font-medium text-slate-900">{item.file.name}</td>
                        <td className="px-3 py-2 font-mono text-slate-500">
                          {item.file.name.split(".").pop()?.toUpperCase()}
                        </td>
                        <td className="px-3 py-2 font-mono text-slate-600">{formatBytes(item.file.size)}</td>
                        <td className="px-3 py-2">
                          <select
                            value={item.classification}
                            onChange={(e) =>
                              setQueuedFiles((prev) =>
                                prev.map((p) => (p.id === item.id ? { ...p, classification: e.target.value } : p))
                              )
                            }
                            className="rounded border border-slate-300 px-2 py-1 text-xs"
                          >
                            <option value="Auto">Auto-Classify (Recommended)</option>
                            {DOCUMENT_CATEGORIES.map((c) => (
                              <option key={c} value={c}>
                                {c}
                              </option>
                            ))}
                          </select>
                        </td>
                        <td className="px-3 py-2 text-right">
                          <button
                            onClick={() => setQueuedFiles((prev) => prev.filter((p) => p.id !== item.id))}
                            className="text-slate-400 hover:text-red-600"
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Uploaded Documents & Live Jobs */}
      {projectDocs.length > 0 && (
        <div className="rounded-lg border border-slate-200 bg-white p-5">
          <h3 className="text-sm font-semibold text-slate-900">
            Uploaded Documents ({projectDocs.length})
          </h3>
          <div className="mt-3 overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50 text-left font-semibold text-slate-600">
                <tr>
                  <th className="px-3 py-2">File Name</th>
                  <th className="px-3 py-2">Classification</th>
                  <th className="px-3 py-2">Size</th>
                  <th className="px-3 py-2">Pages</th>
                  <th className="px-3 py-2">Tables</th>
                  <th className="px-3 py-2">Text Status</th>
                  <th className="px-3 py-2">Processing Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {projectDocs.map((doc) => (
                  <tr key={doc.id}>
                    <td className="px-3 py-2 font-medium text-slate-900">{doc.original_filename}</td>
                    <td className="px-3 py-2">
                      <span className="rounded bg-slate-100 px-2 py-0.5 font-medium text-slate-700">
                        {doc.doc_type}
                      </span>
                      {doc.classification_confidence > 0 && (
                        <span className="ml-1 font-mono text-[10px] text-slate-500">
                          ({Math.round(doc.classification_confidence * 100)}%)
                        </span>
                      )}
                    </td>
                    <td className="px-3 py-2 font-mono text-slate-600">{formatBytes(doc.file_size_bytes)}</td>
                    <td className="px-3 py-2 font-mono">{doc.page_count}</td>
                    <td className="px-3 py-2 font-mono">{doc.tables_detected}</td>
                    <td className="px-3 py-2 capitalize">{doc.extracted_text_status.replace("_", " ")}</td>
                    <td className="px-3 py-2">
                      <ProcessingStatus status={doc.processing_status} progress={doc.processing_progress} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {jobs.length > 0 && (
        <div className="rounded-lg border border-slate-200 bg-white p-5">
          <h3 className="text-sm font-semibold text-slate-900">Background Processing Jobs ({jobs.length})</h3>
          <div className="mt-3 overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50 text-left font-semibold text-slate-600">
                <tr>
                  <th className="px-3 py-2">Job ID</th>
                  <th className="px-3 py-2">Stage</th>
                  <th className="px-3 py-2">Status</th>
                  <th className="px-3 py-2">Progress</th>
                  <th className="px-3 py-2">Pages</th>
                  <th className="px-3 py-2">Duration</th>
                  <th className="px-3 py-2 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {jobs.slice(0, 12).map((job) => (
                  <tr key={job.id}>
                    <td className="px-3 py-2 font-mono text-slate-700">{job.id.slice(0, 8)}</td>
                    <td className="px-3 py-2 text-slate-800">{job.current_stage}</td>
                    <td className="px-3 py-2 font-semibold">{job.status}</td>
                    <td className="px-3 py-2 font-mono">{job.progress}%</td>
                    <td className="px-3 py-2 font-mono">
                      {job.pages_processed}/{job.total_pages}
                    </td>
                    <td className="px-3 py-2 font-mono">{job.duration_ms ? `${job.duration_ms} ms` : "—"}</td>
                    <td className="px-3 py-2 text-right">
                      <div className="inline-flex gap-1">
                        {job.status === "Failed" && (
                          <button
                            onClick={() => retryJobMutation.mutate(job.id)}
                            className="inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-0.5 text-[11px] font-medium hover:bg-slate-50"
                          >
                            <RefreshCw className="h-3 w-3" /> Retry
                          </button>
                        )}
                        {["Uploaded", "Queued", "Processing"].includes(job.status) && (
                          <button
                            onClick={() => cancelJobMutation.mutate(job.id)}
                            className="inline-flex items-center gap-1 rounded border border-red-200 px-2 py-0.5 text-[11px] font-medium text-red-700 hover:bg-red-50"
                          >
                            <XCircle className="h-3 w-3" /> Cancel
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
