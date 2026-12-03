import { useState } from "react";
import { ArrowUpDown, ChevronRight, ExternalLink } from "lucide-react";
import type { Finding } from "@/types";
import { ConfidenceBadge, SeverityBadge, StatusBadge } from "@/components/Badges";

export function FindingCard({
  finding,
  onSelect,
}: {
  finding: Finding;
  onSelect: (f: Finding) => void;
}) {
  return (
    <div
      onClick={() => onSelect(finding)}
      className="cursor-pointer rounded-lg border border-slate-200 bg-white p-4 transition hover:border-[#0F2942]/40 hover:shadow-sm"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="font-mono text-xs font-bold text-[#0F2942]">{finding.finding_code}</span>
          <SeverityBadge severity={finding.severity} />
          <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700">
            {finding.category}
          </span>
        </div>
        <div className="flex items-center gap-2">
          <ConfidenceBadge confidence={finding.confidence} />
          <StatusBadge status={finding.status} />
        </div>
      </div>

      <h4 className="mt-2 text-sm font-semibold text-slate-900">{finding.title}</h4>
      <p className="mt-1 line-clamp-2 text-xs text-slate-600">{finding.description}</p>

      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-2 text-xs text-slate-500">
        <span>
          {finding.source_document_name} (p.{finding.source_page || "—"})
          {finding.related_document_name ? ` vs ${finding.related_document_name} (p.${finding.related_page || "—"})` : ""}
        </span>
        <span className="inline-flex items-center gap-1 font-medium text-[#0F2942]">
          Inspect Evidence <ChevronRight className="h-3.5 w-3.5" />
        </span>
      </div>
    </div>
  );
}

export function FindingTable({
  findings,
  onSelect,
}: {
  findings: Finding[];
  onSelect: (finding: Finding) => void;
}) {
  const [sortField, setSortField] = useState<"finding_code" | "severity" | "confidence">("finding_code");
  const [sortAsc, setSortAsc] = useState(true);
  const [page, setPage] = useState(1);
  const pageSize = 10;

  const sevOrder: Record<string, number> = { CRITICAL: 0, MAJOR: 1, MINOR: 2, ADVISORY: 3 };

  const sorted = [...findings].sort((a, b) => {
    let cmp = 0;
    if (sortField === "finding_code") cmp = a.finding_code.localeCompare(b.finding_code);
    else if (sortField === "severity") cmp = (sevOrder[a.severity] ?? 9) - (sevOrder[b.severity] ?? 9);
    else cmp = a.confidence - b.confidence;
    return sortAsc ? cmp : -cmp;
  });

  const totalPages = Math.max(1, Math.ceil(sorted.length / pageSize));
  const safePage = Math.min(page, totalPages);
  const paged = sorted.slice((safePage - 1) * pageSize, safePage * pageSize);

  const toggleSort = (field: "finding_code" | "severity" | "confidence") => {
    if (sortField === field) setSortAsc(!sortAsc);
    else {
      setSortField(field);
      setSortAsc(true);
    }
  };

  if (findings.length === 0) {
    return (
      <div className="rounded-lg border border-dashed border-slate-300 bg-white p-10 text-center">
        <p className="text-sm font-medium text-slate-700">No findings match the current filters.</p>
        <p className="mt-1 text-xs text-slate-500">
          Run validation or adjust severity/category filters to view observations.
        </p>
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-lg border border-slate-200 bg-white shadow-xs">
      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
          <thead className="bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-slate-600">
            <tr>
              <th className="cursor-pointer px-3 py-3" onClick={() => toggleSort("finding_code")}>
                <span className="inline-flex items-center gap-1">ID <ArrowUpDown className="h-3 w-3" /></span>
              </th>
              <th className="cursor-pointer px-3 py-3" onClick={() => toggleSort("severity")}>
                <span className="inline-flex items-center gap-1">Severity <ArrowUpDown className="h-3 w-3" /></span>
              </th>
              <th className="px-3 py-3">Category</th>
              <th className="px-3 py-3">Observation Summary</th>
              <th className="px-3 py-3">Source Document</th>
              <th className="px-3 py-3">Related Document</th>
              <th className="cursor-pointer px-3 py-3" onClick={() => toggleSort("confidence")}>
                <span className="inline-flex items-center gap-1">Confidence <ArrowUpDown className="h-3 w-3" /></span>
              </th>
              <th className="px-3 py-3">Review Status</th>
              <th className="px-3 py-3 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 bg-white">
            {paged.map((f) => (
              <tr
                key={f.id}
                onClick={() => onSelect(f)}
                className="cursor-pointer transition hover:bg-slate-50"
              >
                <td className="whitespace-nowrap px-3 py-3 font-mono font-bold text-[#0F2942]">
                  {f.finding_code}
                </td>
                <td className="whitespace-nowrap px-3 py-3">
                  <SeverityBadge severity={f.severity} />
                </td>
                <td className="whitespace-nowrap px-3 py-3 font-medium text-slate-700">{f.category}</td>
                <td className="max-w-xs px-3 py-3 text-slate-800">
                  <p className="line-clamp-2 font-medium">{f.title}</p>
                  <p className="mt-0.5 text-[10px] text-amber-700">{f.ai_notice}</p>
                </td>
                <td className="px-3 py-3 text-slate-700">
                  <p className="font-medium">{f.source_document_name}</p>
                  <p className="font-mono text-[11px] text-slate-500">
                    p.{f.source_page || "—"} • {f.source_value || "—"}
                  </p>
                </td>
                <td className="px-3 py-3 text-slate-700">
                  {f.related_document_name ? (
                    <>
                      <p className="font-medium">{f.related_document_name}</p>
                      <p className="font-mono text-[11px] text-slate-500">
                        p.{f.related_page || "—"} • {f.related_value || "—"}
                      </p>
                    </>
                  ) : (
                    <span className="text-slate-400">{f.related_value || "—"}</span>
                  )}
                </td>
                <td className="whitespace-nowrap px-3 py-3">
                  <ConfidenceBadge confidence={f.confidence} />
                </td>
                <td className="whitespace-nowrap px-3 py-3">
                  <StatusBadge status={f.status} />
                </td>
                <td className="whitespace-nowrap px-3 py-3 text-right">
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      onSelect(f);
                    }}
                    className="inline-flex items-center gap-1 rounded border border-slate-200 px-2 py-1 text-xs font-medium text-[#0F2942] hover:bg-slate-100"
                  >
                    Open <ExternalLink className="h-3 w-3" />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {totalPages > 1 && (
        <div className="flex items-center justify-between border-t border-slate-200 bg-slate-50 px-4 py-2.5 text-xs text-slate-600">
          <span>
            Showing {(safePage - 1) * pageSize + 1}–{Math.min(safePage * pageSize, sorted.length)} of {sorted.length}
          </span>
          <div className="flex items-center gap-2">
            <button
              disabled={safePage <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              className="rounded border border-slate-300 bg-white px-2.5 py-1 disabled:opacity-40"
            >
              Prev
            </button>
            <span className="font-mono">
              {safePage} / {totalPages}
            </span>
            <button
              disabled={safePage >= totalPages}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              className="rounded border border-slate-300 bg-white px-2.5 py-1 disabled:opacity-40"
            >
              Next
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
