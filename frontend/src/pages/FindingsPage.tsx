import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { Filter, LayoutGrid, Search, Table as TableIcon } from "lucide-react";
import { api } from "@/services/api";
import { useAppContext } from "@/hooks/useProjectContext";
import { FindingCard, FindingTable } from "@/components/FindingComponents";

export function FindingsPage() {
  const navigate = useNavigate();
  const { activeProjectId, activeProject, globalSearch } = useAppContext();

  const [severity, setSeverity] = useState("");
  const [category, setCategory] = useState("");
  const [status, setStatus] = useState("");
  const [documentName, setDocumentName] = useState("");
  const [minConfidence, setMinConfidence] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [search, setSearch] = useState(globalSearch);
  const [viewMode, setViewMode] = useState<"table" | "cards">("table");

  useEffect(() => {
    setSearch(globalSearch);
  }, [globalSearch]);

  const { data: findings = [], isLoading } = useQuery({
    queryKey: ["findings", activeProjectId, severity, category, status, documentName, minConfidence, dateFrom, dateTo, search],
    queryFn: () =>
      activeProjectId
        ? api.listFindings(activeProjectId, {
            severity: severity || undefined,
            category: category || undefined,
            status: status || undefined,
            document_name: documentName || undefined,
            min_confidence: minConfidence ? Number(minConfidence) : undefined,
            date_from: dateFrom || undefined,
            date_to: dateTo || undefined,
            search: search || undefined,
          })
        : Promise.resolve([]),
    enabled: Boolean(activeProjectId),
  });

  const { data: docs = [] } = useQuery({
    queryKey: ["documents", activeProjectId],
    queryFn: () => (activeProjectId ? api.listDocuments(activeProjectId) : Promise.resolve([])),
    enabled: Boolean(activeProjectId),
  });

  const categories = Array.from(new Set(findings.map((f) => f.category)));

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Findings &amp; Review Observations</h1>
          <p className="text-sm text-slate-600">
            {activeProject
              ? `Evidence-backed discrepancies for ${activeProject.name} — AI-generated findings require expert review`
              : "Select a project to inspect findings."}
          </p>
        </div>

        <div className="flex items-center gap-1 rounded-md border border-slate-300 bg-white p-1">
          <button
            onClick={() => setViewMode("table")}
            className={`inline-flex items-center gap-1 rounded px-2.5 py-1 text-xs font-medium ${
              viewMode === "table" ? "bg-[#0F2942] text-white" : "text-slate-600"
            }`}
          >
            <TableIcon className="h-3.5 w-3.5" /> Table
          </button>
          <button
            onClick={() => setViewMode("cards")}
            className={`inline-flex items-center gap-1 rounded px-2.5 py-1 text-xs font-medium ${
              viewMode === "cards" ? "bg-[#0F2942] text-white" : "text-slate-600"
            }`}
          >
            <LayoutGrid className="h-3.5 w-3.5" /> Cards
          </button>
        </div>
      </div>

      {/* Filters Toolbar */}
      <div className="grid gap-3 rounded-lg border border-slate-200 bg-white p-4 sm:grid-cols-2 lg:grid-cols-6">
        <div className="relative lg:col-span-2">
          <Search className="absolute top-2.5 left-2.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search ID, title, chainage, value..."
            className="w-full rounded-md border border-slate-300 py-1.5 pr-3 pl-8 text-xs focus:border-[#0F2942] focus:outline-none"
          />
        </div>

        <select
          value={severity}
          onChange={(e) => setSeverity(e.target.value)}
          className="rounded-md border border-slate-300 px-2.5 py-1.5 text-xs"
        >
          <option value="">All Severities</option>
          <option value="CRITICAL">CRITICAL</option>
          <option value="MAJOR">MAJOR</option>
          <option value="MINOR">MINOR</option>
          <option value="ADVISORY">ADVISORY</option>
        </select>

        <select
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          className="rounded-md border border-slate-300 px-2.5 py-1.5 text-xs"
        >
          <option value="">All Categories</option>
          {categories.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>

        <select
          value={status}
          onChange={(e) => setStatus(e.target.value)}
          className="rounded-md border border-slate-300 px-2.5 py-1.5 text-xs"
        >
          <option value="">All Statuses</option>
          <option value="New">New</option>
          <option value="Under Review">Under Review</option>
          <option value="Accepted">Accepted</option>
          <option value="Rejected">Rejected</option>
          <option value="Resolved">Resolved</option>
        </select>

        <div className="flex items-center gap-2">
          <select
            value={documentName}
            onChange={(e) => setDocumentName(e.target.value)}
            className="w-full rounded-md border border-slate-300 px-2 py-1.5 text-xs"
          >
            <option value="">All Documents</option>
            {docs.map((d) => (
              <option key={d.id} value={d.original_filename}>
                {d.original_filename}
              </option>
            ))}
          </select>
          <select
            value={minConfidence}
            onChange={(e) => setMinConfidence(e.target.value)}
            title="Minimum confidence"
            className="rounded-md border border-slate-300 px-2 py-1.5 text-xs"
          >
            <option value="">Conf: Any</option>
            <option value="0.9">90%+</option>
            <option value="0.8">80%+</option>
          </select>
        </div>

        <div className="flex items-center gap-2 lg:col-span-2">
          <input
            type="date"
            value={dateFrom}
            onChange={(e) => setDateFrom(e.target.value)}
            title="From date"
            className="w-full rounded-md border border-slate-300 px-2 py-1.5 text-xs"
          />
          <span className="text-xs text-slate-400">to</span>
          <input
            type="date"
            value={dateTo}
            onChange={(e) => setDateTo(e.target.value)}
            title="To date"
            className="w-full rounded-md border border-slate-300 px-2 py-1.5 text-xs"
          />
        </div>
      </div>

      <div className="flex items-center justify-between text-xs text-slate-500">
        <span className="inline-flex items-center gap-1.5">
          <Filter className="h-3.5 w-3.5" /> Showing <strong>{findings.length}</strong> findings
        </span>
        {(severity || category || status || documentName || minConfidence || dateFrom || dateTo || search) && (
          <button
            onClick={() => {
              setSeverity("");
              setCategory("");
              setStatus("");
              setDocumentName("");
              setMinConfidence("");
              setDateFrom("");
              setDateTo("");
              setSearch("");
            }}
            className="font-semibold text-[#0F2942] hover:underline"
          >
            Reset Filters
          </button>
        )}
      </div>

      {isLoading ? (
        <div className="rounded-lg border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
          Loading findings...
        </div>
      ) : viewMode === "table" ? (
        <FindingTable findings={findings} onSelect={(f) => navigate(`/findings/${f.id}`)} />
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {findings.map((f) => (
            <FindingCard key={f.id} finding={f} onSelect={(item) => navigate(`/findings/${item.id}`)} />
          ))}
        </div>
      )}
    </div>
  );
}
