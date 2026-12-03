import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/services/api";
import type { DprDocument, Finding } from "@/types";
import { AlertTriangle, Eye, FileText, Layers, Search, Table2 } from "lucide-react";
import { SeverityBadge } from "@/components/Badges";

export function DocumentViewer({
  document,
  projectFindings,
  initialPage,
  onSelectFinding,
}: {
  document: DprDocument;
  projectFindings: Finding[];
  initialPage?: number;
  onSelectFinding: (f: Finding) => void;
}) {
  const { data: pages = [], isLoading: pagesLoading } = useQuery({
    queryKey: ["doc-pages", document.id],
    queryFn: () => api.getDocumentPages(document.id),
  });

  const { data: entities = [] } = useQuery({
    queryKey: ["doc-entities", document.id],
    queryFn: () => api.getDocumentEntities(document.id),
  });

  const [activePageNum, setActivePageNum] = useState<number>(initialPage || 1);
  const [searchText, setSearchText] = useState("");
  const [centerTab, setCenterTab] = useState<"extracted" | "preview">("extracted");
  const [blobUrl, setBlobUrl] = useState<string | null>(null);
  const [previewError, setPreviewError] = useState<string | null>(null);

  useEffect(() => {
    setActivePageNum(initialPage || 1);
    setBlobUrl(null);
    setPreviewError(null);
  }, [document.id, initialPage]);

  useEffect(() => {
    let active = true;
    let createdUrl: string | null = null;
    if (centerTab === "preview" && [".pdf", ".png", ".jpg", ".jpeg"].includes(document.file_ext.toLowerCase())) {
      api
        .fetchDocumentBlobUrl(document.id)
        .then((url) => {
          createdUrl = url;
          if (active) setBlobUrl(url);
        })
        .catch((err) => {
          if (active) setPreviewError(err instanceof Error ? err.message : "Preview unavailable");
        });
    }
    return () => {
      active = false;
      if (createdUrl) URL.revokeObjectURL(createdUrl);
    };
  }, [centerTab, document.id, document.file_ext]);

  const currentPage = pages.find((p) => p.page_number === activePageNum) || pages[0];
  const pageEntities = entities.filter((e) => e.page_number === (currentPage?.page_number || 1));
  const relatedFindings = projectFindings.filter(
    (f) =>
      f.source_document_id === document.id ||
      f.related_document_id === document.id ||
      f.source_document_name === document.original_filename
  );

  const matchingPages = searchText.trim()
    ? pages.filter((p) => p.text_content.toLowerCase().includes(searchText.trim().toLowerCase()))
    : [];

  const allTables = pages.flatMap((p) =>
    p.tables_json.map((t) => ({ pageNumber: p.page_number, tableNumber: t.table_number }))
  );

  const docWarnings = Array.isArray(document.metadata_json?.warnings)
    ? (document.metadata_json.warnings as string[])
    : [];

  return (
    <div className="space-y-3">
      {(document.extracted_text_status === "ocr_unavailable" ||
        document.extracted_text_status === "partial" ||
        docWarnings.length > 0) && (
          <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-950">
            <strong>OCR / Extraction Notice:</strong>{" "}
            {docWarnings.join(" ") ||
              "Some image-only/scanned pages could not be OCR-processed because Tesseract OCR is unavailable."}
          </div>
        )}

      <div className="grid gap-4 lg:grid-cols-[240px_1fr_320px]">
        {/* LEFT: Page & Table Navigation */}
        <div className="space-y-3 rounded-lg border border-slate-200 bg-white p-3">
          <div>
            <h4 className="mb-2 flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-600">
              <Layers className="h-3.5 w-3.5" /> Pages ({pages.length})
            </h4>
            {pagesLoading ? (
              <p className="text-xs text-slate-500">Loading pages...</p>
            ) : pages.length === 0 ? (
              <p className="text-xs text-slate-500">No extracted pages yet.</p>
            ) : (
              <div className="max-h-[360px] space-y-1 overflow-y-auto pr-1">
                {pages.map((p) => (
                  <button
                    key={p.id}
                    onClick={() => setActivePageNum(p.page_number)}
                    className={`w-full rounded px-2.5 py-2 text-left text-xs transition ${currentPage?.page_number === p.page_number
                        ? "bg-[#0F2942] font-semibold text-white"
                        : "bg-slate-50 text-slate-700 hover:bg-slate-100"
                      }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-mono">Page {p.page_number}</span>
                      <span className="text-[10px] opacity-80">{p.extraction_method}</span>
                    </div>
                    {p.section_title && (
                      <p className="mt-0.5 truncate text-[10px] opacity-80">{p.section_title}</p>
                    )}
                  </button>
                ))}
              </div>
            )}
          </div>

          {allTables.length > 0 && (
            <div className="border-t border-slate-100 pt-3">
              <h4 className="mb-1.5 flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-600">
                <Table2 className="h-3.5 w-3.5" /> Tables ({allTables.length})
              </h4>
              <div className="max-h-[160px] space-y-1 overflow-y-auto pr-1">
                {allTables.map((t, i) => (
                  <button
                    key={i}
                    onClick={() => {
                      setCenterTab("extracted");
                      setActivePageNum(t.pageNumber);
                    }}
                    className="w-full rounded bg-slate-50 px-2 py-1 text-left text-[11px] text-slate-700 hover:bg-slate-100"
                  >
                    {t.tableNumber} <span className="font-mono text-slate-400">(p.{t.pageNumber})</span>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* CENTER: Preview / Extracted Content & Search */}
        <div className="rounded-lg border border-slate-200 bg-white p-4">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-3">
            <div>
              <div className="flex items-center gap-2">
                <FileText className="h-4 w-4 text-[#0F2942]" />
                <h3 className="text-sm font-semibold text-slate-900">{document.original_filename}</h3>
              </div>
              <p className="mt-0.5 text-xs text-slate-500">
                Type: <strong>{document.doc_type}</strong> • Page {currentPage?.page_number || 1} of{" "}
                {document.page_count} • Method: {currentPage?.extraction_method || "native"}
                {currentPage?.ocr_confidence ? ` (OCR conf: ${Math.round(currentPage.ocr_confidence * 100)}%)` : ""}
              </p>
            </div>

            <div className="flex items-center gap-2">
              <div className="flex rounded border border-slate-300 bg-slate-50 p-0.5 text-xs">
                <button
                  onClick={() => setCenterTab("extracted")}
                  className={`rounded px-2.5 py-1 font-medium ${centerTab === "extracted" ? "bg-[#0F2942] text-white" : "text-slate-600"
                    }`}
                >
                  Extracted Text &amp; Tables
                </button>
                {[".pdf", ".png", ".jpg", ".jpeg"].includes(document.file_ext.toLowerCase()) && (
                  <button
                    onClick={() => setCenterTab("preview")}
                    className={`inline-flex items-center gap-1 rounded px-2.5 py-1 font-medium ${centerTab === "preview" ? "bg-[#0F2942] text-white" : "text-slate-600"
                      }`}
                  >
                    <Eye className="h-3 w-3" /> File Preview
                  </button>
                )}
              </div>
            </div>
          </div>

          {centerTab === "preview" ? (
            <div className="mt-4">
              {previewError ? (
                <div className="rounded border border-red-200 bg-red-50 p-4 text-xs text-red-700">
                  {previewError}
                </div>
              ) : !blobUrl ? (
                <div className="p-8 text-center text-xs text-slate-500">Loading document preview...</div>
              ) : document.file_ext.toLowerCase() === ".pdf" ? (
                <iframe
                  title={document.original_filename}
                  src={`${blobUrl}#page=${currentPage?.page_number || 1}`}
                  className="h-[520px] w-full rounded border border-slate-200"
                />
              ) : (
                <img
                  src={blobUrl}
                  alt={document.original_filename}
                  className="max-h-[520px] w-auto rounded border border-slate-200 object-contain"
                />
              )}
            </div>
          ) : (
            <div className="mt-3 space-y-4">
              {/* Search within extracted text */}
              <div className="flex flex-wrap items-center gap-2">
                <div className="relative flex-1">
                  <Search className="absolute top-2 left-2.5 h-3.5 w-3.5 text-slate-400" />
                  <input
                    value={searchText}
                    onChange={(e) => setSearchText(e.target.value)}
                    placeholder="Search within extracted text across pages..."
                    className="w-full rounded border border-slate-300 py-1 pr-3 pl-8 text-xs focus:border-[#0F2942] focus:outline-none"
                  />
                </div>
                {matchingPages.length > 0 && (
                  <div className="flex flex-wrap gap-1 text-[11px]">
                    <span className="text-slate-500">Matches:</span>
                    {matchingPages.slice(0, 6).map((mp) => (
                      <button
                        key={mp.id}
                        onClick={() => setActivePageNum(mp.page_number)}
                        className="rounded bg-amber-100 px-1.5 py-0.5 font-mono font-semibold text-amber-900"
                      >
                        p.{mp.page_number}
                      </button>
                    ))}
                  </div>
                )}
              </div>

              {currentPage ? (
                <>
                  <div>
                    <h5 className="mb-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
                      Extracted Page Text
                    </h5>
                    <pre className="max-h-[300px] overflow-y-auto whitespace-pre-wrap rounded-md border border-slate-200 bg-slate-50 p-3 font-mono text-xs leading-relaxed text-slate-800">
                      {currentPage.text_content || "No text content extracted on this page."}
                    </pre>
                  </div>

                  {currentPage.tables_json && currentPage.tables_json.length > 0 && (
                    <div>
                      <h5 className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
                        <Table2 className="h-3.5 w-3.5" /> Detected Tables ({currentPage.tables_json.length})
                      </h5>
                      <div className="space-y-3">
                        {currentPage.tables_json.map((tbl, idx) => (
                          <div key={idx} className="overflow-x-auto rounded border border-slate-200">
                            <div className="flex items-center justify-between bg-slate-100 px-3 py-1.5 text-xs font-semibold text-slate-700">
                              <span>
                                {tbl.table_number}
                                {tbl.table_category ? ` (${tbl.table_category})` : ""}
                                {tbl.is_continuation ? ` • Cont. from ${tbl.continued_from}` : ""}
                              </span>
                              {typeof tbl.confidence === "number" && (
                                <span className="font-mono text-[11px] text-slate-500">
                                  Conf: {Math.round(tbl.confidence * 100)}%
                                </span>
                              )}
                            </div>
                            <table className="min-w-full divide-y divide-slate-200 text-xs">
                              <tbody className="divide-y divide-slate-100">
                                {tbl.rows.slice(0, 25).map((row, rIdx) => (
                                  <tr key={rIdx} className={rIdx === 0 ? "bg-slate-50 font-semibold" : ""}>
                                    {row.map((cell, cIdx) => (
                                      <td key={cIdx} className="px-2.5 py-1.5 text-slate-800">
                                        {cell}
                                      </td>
                                    ))}
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </>
              ) : (
                <p className="mt-6 text-sm text-slate-500">Select a page to inspect extracted content.</p>
              )}
            </div>
          )}
        </div>

        {/* RIGHT: Extracted Entities & Linked Findings */}
        <div className="space-y-4">
          <div className="rounded-lg border border-slate-200 bg-white p-3.5">
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-600">
              Extracted Entities (Page {currentPage?.page_number || 1})
            </h4>
            {pageEntities.length === 0 ? (
              <p className="mt-2 text-xs text-slate-500">No structured entities detected on this page.</p>
            ) : (
              <div className="mt-2 max-h-[250px] space-y-2 overflow-y-auto pr-1">
                {pageEntities.map((ent) => (
                  <div key={ent.id} className="rounded border border-slate-100 bg-slate-50 p-2 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <span className="rounded bg-slate-200 px-1.5 py-0.5 font-mono text-[10px] font-semibold uppercase text-slate-700">
                        {ent.entity_type}
                      </span>
                      <span className="font-mono font-bold text-slate-900">{ent.raw_value}</span>
                    </div>
                    {ent.subject_key && (
                      <p className="mt-1 text-[11px] text-slate-600">
                        Subject: <strong>{ent.subject_key}</strong>
                        {ent.attribute_name ? ` (${ent.attribute_name})` : ""}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="rounded-lg border border-slate-200 bg-white p-3.5">
            <h4 className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-600">
              <AlertTriangle className="h-3.5 w-3.5 text-amber-600" /> Document Findings ({relatedFindings.length})
            </h4>
            {relatedFindings.length === 0 ? (
              <p className="mt-2 text-xs text-slate-500">No findings flagged for this document.</p>
            ) : (
              <div className="mt-2 max-h-[250px] space-y-2 overflow-y-auto pr-1">
                {relatedFindings.map((f) => (
                  <button
                    key={f.id}
                    onClick={() => onSelectFinding(f)}
                    className="w-full rounded border border-slate-200 bg-white p-2 text-left text-xs hover:border-[#0F2942]"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono font-bold text-[#0F2942]">{f.finding_code}</span>
                      <SeverityBadge severity={f.severity} />
                    </div>
                    <p className="mt-1 font-medium text-slate-800">{f.title}</p>
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
