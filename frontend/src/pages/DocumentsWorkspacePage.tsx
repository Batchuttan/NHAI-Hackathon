import { useEffect, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useNavigate, useSearchParams } from "react-router-dom";
import { FileText, RefreshCw, Trash2 } from "lucide-react";
import { api } from "@/services/api";
import { useAppContext } from "@/hooks/useProjectContext";
import { DOCUMENT_CATEGORIES } from "@/types";
import { formatBytes, formatDateTime } from "@/lib/utils";
import { ProcessingStatus } from "@/components/Badges";
import { DocumentViewer } from "@/components/DocumentViewer";

export function DocumentsWorkspacePage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { activeProjectId, activeProject, pushToast, refreshAll } = useAppContext();
  const [selectedDocId, setSelectedDocId] = useState<string | null>(searchParams.get("docId"));
  const initialPage = Number(searchParams.get("page") || "1");

  const { data: docs = [], isLoading } = useQuery({
    queryKey: ["documents", activeProjectId],
    queryFn: () => (activeProjectId ? api.listDocuments(activeProjectId) : Promise.resolve([])),
    enabled: Boolean(activeProjectId),
  });

  const { data: findings = [] } = useQuery({
    queryKey: ["findings", activeProjectId],
    queryFn: () => (activeProjectId ? api.listFindings(activeProjectId) : Promise.resolve([])),
    enabled: Boolean(activeProjectId),
  });

  useEffect(() => {
    const paramDoc = searchParams.get("docId");
    if (paramDoc) {
      setSelectedDocId(paramDoc);
    } else if (docs.length > 0 && (!selectedDocId || !docs.some((d) => d.id === selectedDocId))) {
      setSelectedDocId(docs[0].id);
    }
  }, [docs, selectedDocId, searchParams]);

  const classifyMutation = useMutation({
    mutationFn: ({ docId, docType }: { docId: string; docType: string }) =>
      api.classifyDocument(docId, docType),
    onSuccess: () => {
      refreshAll();
      pushToast({ type: "success", title: "Classification Updated" });
    },
  });

  const reprocessMutation = useMutation({
    mutationFn: api.reprocessDocument,
    onSuccess: () => {
      refreshAll();
      pushToast({ type: "success", title: "Document Reprocessed" });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: api.deleteDocument,
    onSuccess: () => {
      refreshAll();
      pushToast({ type: "info", title: "Document Removed" });
    },
  });

  const selectedDoc = docs.find((d) => d.id === selectedDocId) || null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Document Workspace</h1>
          <p className="text-sm text-slate-600">
            {activeProject
              ? `Inspect parsed pages, tables, extracted entities, and findings for ${activeProject.name}`
              : "Select a project to view uploaded DPR submissions."}
          </p>
        </div>
        <button
          onClick={() => navigate("/upload")}
          className="rounded-md bg-[#0F2942] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#193d60]"
        >
          Upload More Documents
        </button>
      </div>

      {/* Document Inventory Table */}
      <div className="overflow-hidden rounded-lg border border-slate-200 bg-white shadow-xs">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-xs">
            <thead className="bg-slate-50 text-left font-semibold uppercase tracking-wider text-slate-600">
              <tr>
                <th className="px-3 py-3">Document Name</th>
                <th className="px-3 py-3">Classification</th>
                <th className="px-3 py-3">Pages</th>
                <th className="px-3 py-3">Status</th>
                <th className="px-3 py-3">Extracted Text</th>
                <th className="px-3 py-3">Tables</th>
                <th className="px-3 py-3">Images/Drgs</th>
                <th className="px-3 py-3">Last Processed</th>
                <th className="px-3 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {isLoading ? (
                <tr>
                  <td colSpan={9} className="px-4 py-8 text-center text-slate-500">
                    Loading documents...
                  </td>
                </tr>
              ) : docs.length === 0 ? (
                <tr>
                  <td colSpan={9} className="px-4 py-8 text-center text-slate-500">
                    No documents uploaded in this project yet.
                  </td>
                </tr>
              ) : (
                docs.map((d) => (
                  <tr
                    key={d.id}
                    onClick={() => setSelectedDocId(d.id)}
                    className={`cursor-pointer transition ${
                      selectedDocId === d.id ? "bg-blue-50/60" : "hover:bg-slate-50"
                    }`}
                  >
                    <td className="px-3 py-2.5">
                      <div className="flex items-center gap-2">
                        <FileText className="h-4 w-4 shrink-0 text-[#0F2942]" />
                        <div>
                          <p className="font-semibold text-slate-900">{d.original_filename}</p>
                          <p className="font-mono text-[11px] text-slate-500">
                            {formatBytes(d.file_size_bytes)}
                          </p>
                        </div>
                      </div>
                    </td>
                    <td className="px-3 py-2.5" onClick={(e) => e.stopPropagation()}>
                      <select
                        value={d.doc_type}
                        onChange={(e) =>
                          classifyMutation.mutate({ docId: d.id, docType: e.target.value })
                        }
                        className="rounded border border-slate-300 bg-white px-2 py-1 text-xs"
                      >
                        {DOCUMENT_CATEGORIES.map((c) => (
                          <option key={c} value={c}>
                            {c}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td className="px-3 py-2.5 font-mono">{d.page_count}</td>
                    <td className="px-3 py-2.5">
                      <ProcessingStatus status={d.processing_status} progress={d.processing_progress} />
                    </td>
                    <td className="px-3 py-2.5 capitalize text-slate-700">{d.extracted_text_status}</td>
                    <td className="px-3 py-2.5 font-mono">{d.tables_detected}</td>
                    <td className="px-3 py-2.5 font-mono">{d.images_detected}</td>
                    <td className="px-3 py-2.5 font-mono text-[11px] text-slate-500">
                      {formatDateTime(d.last_processed_at)}
                    </td>
                    <td className="px-3 py-2.5 text-right" onClick={(e) => e.stopPropagation()}>
                      <div className="inline-flex gap-1">
                        <button
                          onClick={() => reprocessMutation.mutate(d.id)}
                          title="Reprocess document"
                          className="rounded border border-slate-200 p-1 text-slate-600 hover:bg-slate-100"
                        >
                          <RefreshCw className="h-3.5 w-3.5" />
                        </button>
                        <button
                          onClick={() => deleteMutation.mutate(d.id)}
                          title="Delete document"
                          className="rounded border border-slate-200 p-1 text-slate-500 hover:bg-red-50 hover:text-red-600"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* 3-Pane Document Viewer */}
      {selectedDoc && (
        <DocumentViewer
          document={selectedDoc}
          projectFindings={findings}
          initialPage={initialPage}
          onSelectFinding={(f) => navigate(`/findings/${f.id}`)}
        />
      )}
    </div>
  );
}
