import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { ExternalLink, FileSearch } from "lucide-react";
import { api } from "@/services/api";
import { useAppContext } from "@/hooks/useProjectContext";
import { SeverityBadge } from "@/components/Badges";
import { EvidencePanel, ReferenceCitation } from "@/components/EvidencePanel";

export function EvidenceViewerPage() {
  const navigate = useNavigate();
  const { activeProjectId, activeProject } = useAppContext();
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const { data: findings = [], isLoading } = useQuery({
    queryKey: ["findings", activeProjectId],
    queryFn: () => (activeProjectId ? api.listFindings(activeProjectId) : Promise.resolve([])),
    enabled: Boolean(activeProjectId),
  });

  const activeFinding = findings.find((f) => f.id === selectedId) || findings[0] || null;

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Evidence Traceability Viewer</h1>
        <p className="text-sm text-slate-600">
          {activeProject
            ? `Audit page-level source snippets, table rows, and comparison values for ${activeProject.name}`
            : "Select a project to inspect evidence."}
        </p>
      </div>

      {isLoading ? (
        <div className="rounded-lg border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
          Loading evidence records...
        </div>
      ) : findings.length === 0 ? (
        <div className="rounded-lg border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-500">
          No findings available yet. Run validation in the Validation Center to generate traceable evidence.
        </div>
      ) : (
        <div className="grid gap-5 lg:grid-cols-[340px_1fr]">
          {/* Left selector list */}
          <div className="max-h-[680px] space-y-2 overflow-y-auto rounded-lg border border-slate-200 bg-white p-3">
            <h3 className="px-1 text-xs font-bold uppercase tracking-wider text-slate-500">
              Select Finding ({findings.length})
            </h3>
            {findings.map((f) => (
              <button
                key={f.id}
                onClick={() => setSelectedId(f.id)}
                className={`w-full rounded-md border p-3 text-left text-xs transition ${
                  activeFinding?.id === f.id
                    ? "border-[#0F2942] bg-blue-50/50"
                    : "border-slate-200 bg-white hover:bg-slate-50"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono font-bold text-[#0F2942]">{f.finding_code}</span>
                  <SeverityBadge severity={f.severity} />
                </div>
                <p className="mt-1.5 font-medium text-slate-900">{f.title}</p>
                <p className="mt-1 text-[11px] text-slate-500">
                  {f.evidences.length} evidence item(s)
                </p>
              </button>
            ))}
          </div>

          {/* Right detailed trace */}
          {activeFinding && (
            <div className="space-y-4">
              <div className="rounded-lg border border-slate-200 bg-white p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <FileSearch className="h-4 w-4 text-[#0F2942]" />
                    <span className="font-mono text-sm font-bold text-[#0F2942]">
                      {activeFinding.finding_code}
                    </span>
                    <span className="text-sm font-semibold text-slate-900">
                      {activeFinding.title}
                    </span>
                  </div>
                  <button
                    onClick={() => navigate(`/findings/${activeFinding.id}`)}
                    className="inline-flex items-center gap-1 rounded border border-slate-300 px-2.5 py-1 text-xs font-semibold text-[#0F2942] hover:bg-slate-50"
                  >
                    Open Review Panel <ExternalLink className="h-3 w-3" />
                  </button>
                </div>
                <p className="mt-2 text-xs text-slate-600">{activeFinding.description}</p>
              </div>

              <EvidencePanel evidences={activeFinding.evidences} />

              <ReferenceCitation
                applicableRequirement={activeFinding.applicable_requirement}
                citation={activeFinding.reference_citation_json}
              />
            </div>
          )}
        </div>
      )}
    </div>
  );
}
