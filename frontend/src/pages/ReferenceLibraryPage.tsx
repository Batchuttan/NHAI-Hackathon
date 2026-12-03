import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { BookMarked, ChevronDown, ChevronUp, Search, ShieldCheck, Trash2, UploadCloud } from "lucide-react";
import { api } from "@/services/api";
import { useAppContext } from "@/hooks/useProjectContext";

export function ReferenceLibraryPage() {
  const { pushToast, refreshAll } = useAppContext();
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [org, setOrg] = useState("Authorized Technical Source");
  const [docCode, setDocCode] = useState("");
  const [versionDate, setVersionDate] = useState("2025");
  const [searchQuery, setSearchQuery] = useState("");
  const [expandedRefId, setExpandedRefId] = useState<string | null>(null);
  const [searchResults, setSearchResults] = useState<
    { reference_title: string; document_code: string; section: string; clause_id?: string; page_number: number; excerpt: string; score: number }[]
  >([]);

  const { data: references = [] } = useQuery({
    queryKey: ["references"],
    queryFn: api.listReferences,
  });

  const { data: chunks = [] } = useQuery({
    queryKey: ["reference-chunks", expandedRefId],
    queryFn: () => (expandedRefId ? api.listReferenceChunks(expandedRefId) : Promise.resolve([])),
    enabled: Boolean(expandedRefId),
  });

  const uploadMutation = useMutation({
    mutationFn: () => {
      if (!file || !title || !docCode) {
        throw new Error("File, title, and document code are required.");
      }
      return api.uploadReference(file, {
        title,
        issuing_organization: org,
        document_code: docCode,
        version_date: versionDate,
      });
    },
    onSuccess: (ref) => {
      setFile(null);
      setTitle("");
      setDocCode("");
      refreshAll();
      pushToast({
        type: "success",
        title: "Reference Indexed",
        message: `${ref.document_code} indexed into ${ref.chunks_count} searchable RAG chunks.`,
      });
    },
    onError: (err: Error) => {
      pushToast({ type: "error", title: "Upload Error", message: err.message });
    },
  });

  const toggleAuthMutation = useMutation({
    mutationFn: ({ id, isAuthorized }: { id: string; isAuthorized: boolean }) =>
      api.updateReference(id, { is_authorized: isAuthorized }),
    onSuccess: () => refreshAll(),
  });

  const deleteMutation = useMutation({
    mutationFn: api.deleteReference,
    onSuccess: () => {
      refreshAll();
      pushToast({ type: "info", title: "Reference Removed" });
    },
  });

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!searchQuery.trim()) return;
    try {
      const res = await api.searchReferences(searchQuery.trim());
      setSearchResults(res);
    } catch (err) {
      pushToast({
        type: "error",
        title: "Search Failed",
        message: err instanceof Error ? err.message : "Error searching references",
      });
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Authorized Reference Library (RAG)</h1>
        <p className="text-sm text-slate-600">
          Upload authorized IRC, MoRTH, or NHAI reference documents locally. Validation findings only
          cite authorized clauses verified in this library and never fabricate standard numbers.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-[1fr_1.4fr]">
        {/* Upload Form */}
        <div className="rounded-lg border border-slate-200 bg-white p-5">
          <div className="flex items-center gap-2 border-b border-slate-100 pb-3">
            <UploadCloud className="h-4 w-4 text-[#0F2942]" />
            <h2 className="text-sm font-semibold text-slate-900">Index Authorized Reference</h2>
          </div>

          <div className="mt-4 space-y-3 text-xs">
            <div>
              <label className="block font-semibold text-slate-700">Document Title *</label>
              <input
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g., Highway Geometric Design Manual (Authorized Copy)"
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block font-semibold text-slate-700">Document Code *</label>
                <input
                  value={docCode}
                  onChange={(e) => setDocCode(e.target.value)}
                  placeholder="e.g., IRC-SP-84 / REF-01"
                  className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-700">Version / Year</label>
                <input
                  value={versionDate}
                  onChange={(e) => setVersionDate(e.target.value)}
                  className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
                />
              </div>
            </div>
            <div>
              <label className="block font-semibold text-slate-700">Issuing Organization</label>
              <input
                value={org}
                onChange={(e) => setOrg(e.target.value)}
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
              />
            </div>
            <div>
              <label className="block font-semibold text-slate-700">Reference File (PDF, DOCX, TXT) *</label>
              <input
                type="file"
                accept=".pdf,.docx,.txt"
                onChange={(e) => setFile(e.target.files?.[0] || null)}
                className="mt-1 w-full rounded-md border border-slate-300 p-1.5 text-xs"
              />
            </div>
            <button
              disabled={uploadMutation.isPending || !file || !title || !docCode}
              onClick={() => uploadMutation.mutate()}
              className="w-full rounded-md bg-[#0F2942] px-4 py-2 text-sm font-semibold text-white hover:bg-[#193d60] disabled:opacity-50"
            >
              {uploadMutation.isPending ? "Indexing Chunks..." : "Upload & Index Reference"}
            </button>
          </div>
        </div>

        {/* Indexed References & Search */}
        <div className="space-y-4">
          <div className="rounded-lg border border-slate-200 bg-white p-5">
            <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
              <BookMarked className="h-4 w-4 text-[#0F2942]" /> Indexed Reference Documents ({references.length})
            </h3>
            {references.length === 0 ? (
              <p className="mt-3 text-xs text-slate-500">
                No reference documents indexed yet. Validation findings will report{" "}
                <em>“Reference requirement unavailable — expert verification required.”</em> until authorized references are added.
              </p>
            ) : (
              <div className="mt-3 space-y-2">
                {references.map((r) => (
                  <div key={r.id} className="rounded border border-slate-200 bg-slate-50 p-3 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <div>
                        <p className="font-semibold text-slate-900">
                          <span className="font-mono text-[#0F2942]">{r.document_code}</span> — {r.title}
                        </p>
                        <p className="text-slate-500">
                          {r.issuing_organization} ({r.version_date || "N/A"}) • {r.page_count} pages •{" "}
                          {r.chunks_count} RAG chunks
                        </p>
                      </div>
                      <div className="flex items-center gap-2">
                        <label className="inline-flex items-center gap-1 text-[11px] font-medium text-slate-700">
                          <input
                            type="checkbox"
                            checked={r.is_authorized}
                            onChange={(e) =>
                              toggleAuthMutation.mutate({ id: r.id, isAuthorized: e.target.checked })
                            }
                          />
                          <ShieldCheck className="h-3.5 w-3.5 text-emerald-700" /> Authorized
                        </label>
                        <button
                          onClick={() => setExpandedRefId(expandedRefId === r.id ? null : r.id)}
                          className="rounded border border-slate-300 bg-white px-2 py-1 text-[11px] font-medium text-slate-700"
                        >
                          {expandedRefId === r.id ? (
                            <span className="inline-flex items-center gap-1">
                              Clauses <ChevronUp className="h-3 w-3" />
                            </span>
                          ) : (
                            <span className="inline-flex items-center gap-1">
                              Clauses <ChevronDown className="h-3 w-3" />
                            </span>
                          )}
                        </button>
                        <button
                          onClick={() => deleteMutation.mutate(r.id)}
                          className="rounded p-1 text-slate-400 hover:bg-red-50 hover:text-red-600"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </div>

                    {expandedRefId === r.id && (
                      <div className="mt-3 max-h-48 space-y-1.5 overflow-y-auto border-t border-slate-200 pt-2">
                        {chunks.map((ch) => (
                          <div key={ch.id} className="rounded bg-white p-2 text-[11px] text-slate-700">
                            <p className="font-semibold text-slate-900">
                              {ch.section} {ch.clause_id ? `• ${ch.clause_id}` : ""} (Page {ch.page_number})
                            </p>
                            <p className="mt-0.5 line-clamp-2">{ch.content}</p>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="rounded-lg border border-slate-200 bg-white p-5">
            <h3 className="text-sm font-semibold text-slate-900">Test RAG Clause Retrieval</h3>
            <form onSubmit={handleSearch} className="mt-2 flex gap-2">
              <div className="relative flex-1">
                <Search className="absolute top-2.5 left-2.5 h-4 w-4 text-slate-400" />
                <input
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Query e.g. vertical clearance underpass or bridge chainage..."
                  className="w-full rounded-md border border-slate-300 py-1.5 pr-3 pl-8 text-xs"
                />
              </div>
              <button
                type="submit"
                className="rounded-md bg-[#0F2942] px-4 py-1.5 text-xs font-semibold text-white"
              >
                Search
              </button>
            </form>

            {searchResults.length > 0 && (
              <div className="mt-3 space-y-2">
                {searchResults.map((res, idx) => (
                  <div key={idx} className="rounded border border-emerald-200 bg-emerald-50/40 p-3 text-xs">
                    <div className="flex justify-between font-semibold text-slate-900">
                      <span>
                        {res.document_code} — {res.section} (p.{res.page_number})
                      </span>
                      <span className="font-mono text-emerald-800">Score: {res.score}</span>
                    </div>
                    <p className="mt-1 text-slate-700">{res.excerpt}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
