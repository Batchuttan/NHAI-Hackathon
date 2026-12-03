import type { Evidence } from "@/types";
import { BookOpen, FileText, MapPin, Table2 } from "lucide-react";

function HighlightText({ text, term }: { text: string; term?: string | null }) {
  if (!term || term.length < 2) return <>{text}</>;
  const escaped = term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const parts = text.split(new RegExp(`(${escaped})`, "gi"));
  return (
    <>
      {parts.map((part, i) =>
        part.toLowerCase() === term.toLowerCase() ? (
          <mark key={i} className="rounded bg-amber-200 px-1 py-0.5 font-semibold text-slate-900">
            {part}
          </mark>
        ) : (
          <span key={i}>{part}</span>
        )
      )}
    </>
  );
}

export function EvidencePanel({ evidences }: { evidences: Evidence[] }) {
  if (!evidences || evidences.length === 0) {
    return (
      <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50 p-4 text-sm text-slate-500">
        No supporting evidence snippets linked yet.
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {evidences.map((ev) => {
        const roleLabel =
          ev.role === "primary"
            ? "Source A (Primary)"
            : ev.role === "comparison"
              ? "Source B (Comparison)"
              : "Authorized Reference";
        const roleStyle =
          ev.role === "primary"
            ? "border-l-blue-600"
            : ev.role === "comparison"
              ? "border-l-amber-600"
              : "border-l-emerald-600";

        return (
          <div
            key={ev.id}
            className={`rounded-lg border border-slate-200 border-l-4 ${roleStyle} bg-white p-4 shadow-xs`}
          >
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2">
              <div className="flex items-center gap-2">
                <FileText className="h-4 w-4 text-slate-600" />
                <span className="text-xs font-bold uppercase tracking-wide text-slate-500">
                  {roleLabel}
                </span>
                <span className="text-sm font-semibold text-slate-900">{ev.document_name}</span>
              </div>
              <div className="flex flex-wrap items-center gap-2 text-xs text-slate-600">
                {ev.page_number && (
                  <span className="inline-flex items-center gap-1 rounded bg-slate-100 px-2 py-0.5 font-mono">
                    <MapPin className="h-3 w-3" /> Page {ev.page_number}
                  </span>
                )}
                {ev.table_number && (
                  <span className="inline-flex items-center gap-1 rounded bg-slate-100 px-2 py-0.5 font-mono">
                    <Table2 className="h-3 w-3" /> {ev.table_number}
                  </span>
                )}
                {ev.drawing_reference && (
                  <span className="inline-flex items-center gap-1 rounded bg-slate-100 px-2 py-0.5 font-mono">
                    Drg: {ev.drawing_reference}
                  </span>
                )}
              </div>
            </div>

            <div className="mt-2.5 grid gap-2 sm:grid-cols-[1fr_auto] sm:items-start">
              <pre className="whitespace-pre-wrap rounded bg-slate-50 p-3 font-mono text-xs leading-relaxed text-slate-800">
                <HighlightText text={ev.extracted_text} term={ev.highlight_term} />
              </pre>
              {ev.extracted_value && (
                <div className="rounded border border-slate-200 bg-slate-50 px-3 py-2 text-right">
                  <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                    Extracted Value
                  </p>
                  <p className="mt-0.5 font-mono text-sm font-bold text-slate-900">
                    {ev.extracted_value}
                  </p>
                </div>
              )}
            </div>

            <p className="mt-2 text-xs text-slate-500">
              <span className="font-medium text-slate-700">Trace Location:</span> {ev.source_location}
              {ev.chapter_section ? ` • Section: ${ev.chapter_section}` : ""}
            </p>
          </div>
        );
      })}
    </div>
  );
}

export function ReferenceCitation({
  applicableRequirement,
  citation,
}: {
  applicableRequirement: string;
  citation?: Record<string, unknown> | null;
}) {
  const isAvailable = Boolean(citation && citation.document_code);

  return (
    <div
      className={`rounded-lg border p-4 ${
        isAvailable ? "border-emerald-200 bg-emerald-50/50" : "border-amber-200 bg-amber-50/50"
      }`}
    >
      <div className="flex items-center gap-2">
        <BookOpen className={`h-4 w-4 ${isAvailable ? "text-emerald-700" : "text-amber-700"}`} />
        <h4 className="text-xs font-bold uppercase tracking-wider text-slate-800">
          Applicable Reference Requirement
        </h4>
      </div>
      <p className="mt-1.5 text-sm text-slate-800">{applicableRequirement}</p>
      {isAvailable && citation && (
        <div className="mt-2 flex flex-wrap gap-3 text-xs text-slate-600">
          <span>Code: <strong className="font-mono">{String(citation.document_code)}</strong></span>
          <span>Org: <strong>{String(citation.issuing_organization || "")}</strong></span>
          <span>Page: <strong className="font-mono">{String(citation.page_number || "")}</strong></span>
        </div>
      )}
    </div>
  );
}
