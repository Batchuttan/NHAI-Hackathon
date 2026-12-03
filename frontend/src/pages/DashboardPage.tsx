import { useQuery, useMutation } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import {
  AlertOctagon,
  AlertTriangle,
  CheckCircle2,
  FileCheck,
  Files,
  FolderKanban,
  Info,
  Play,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "@/services/api";
import { useAppContext } from "@/hooks/useProjectContext";
import { ChartCard, StatCard } from "@/components/StatCard";
import { ProjectCard } from "@/components/SummaryWidgets";

const SEVERITY_COLORS: Record<string, string> = {
  CRITICAL: "#DC2626",
  MAJOR: "#D97706",
  MINOR: "#0284C7",
  ADVISORY: "#64748B",
};

const VALIDATION_COLORS = ["#059669", "#D97706", "#DC2626"];

export function DashboardPage() {
  const navigate = useNavigate();
  const {
    activeProjectId,
    setActiveProjectId,
    activeProject,
    projects,
    pushToast,
    refreshAll,
  } = useAppContext();

  const { data: analytics, isLoading } = useQuery({
    queryKey: ["analytics", activeProjectId],
    queryFn: () => api.getAnalytics(activeProjectId || undefined),
  });

  const seedMutation = useMutation({
    mutationFn: api.seedSyntheticDemo,
    onSuccess: (proj) => {
      setActiveProjectId(proj.id);
      refreshAll();
      pushToast({
        type: "success",
        title: "Synthetic Demo Loaded",
        message: "Created 5 synthetic DPR documents and generated cross-document findings.",
      });
    },
    onError: (err: Error) => {
      pushToast({ type: "error", title: "Demo Seed Failed", message: err.message });
    },
  });

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Appraisal Overview Dashboard</h1>
          <p className="text-sm text-slate-600">
            {activeProject
              ? `Viewing metrics for ${activeProject.name} (${activeProject.highway_number})`
              : "Platform-wide DPR review & validation summary"}
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            onClick={() => seedMutation.mutate()}
            disabled={seedMutation.isPending}
            className="inline-flex items-center gap-1.5 rounded-md border border-amber-300 bg-amber-50 px-3.5 py-2 text-xs font-semibold text-amber-900 hover:bg-amber-100 disabled:opacity-50"
          >
            <Sparkles className="h-4 w-4" />
            {seedMutation.isPending ? "Generating Synthetic Demo..." : "Load Synthetic Demo Project"}
          </button>
          <button
            onClick={() => navigate("/upload")}
            className="inline-flex items-center gap-1.5 rounded-md bg-[#0F2942] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#193d60]"
          >
            <Play className="h-3.5 w-3.5" /> New DPR Review
          </button>
        </div>
      </div>

      {/* Top KPI Grid */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Total Projects"
          value={analytics?.total_projects ?? projects.length}
          subtext="Active NHAI review workspaces"
          icon={<FolderKanban className="h-5 w-5" />}
        />
        <StatCard
          label="Documents Processed"
          value={`${analytics?.documents_processed ?? 0} / ${analytics?.total_documents ?? 0}`}
          subtext={`${analytics?.total_pages_processed ?? 0} pages parsed & indexed`}
          icon={<Files className="h-5 w-5" />}
          tone="success"
        />
        <StatCard
          label="Documents Requiring Review"
          value={analytics?.documents_requiring_review ?? 0}
          subtext="With flagged discrepancies or pending"
          icon={<FileCheck className="h-5 w-5" />}
          tone="minor"
        />
        <StatCard
          label="Total Findings"
          value={analytics?.total_findings ?? 0}
          subtext="AI-generated — requires expert review"
          icon={<AlertTriangle className="h-5 w-5" />}
          tone="major"
        />
      </div>

      {/* Severity KPI Row */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Critical Findings"
          value={analytics?.critical_findings ?? 0}
          subtext="Safety / approval impact"
          icon={<AlertOctagon className="h-5 w-5 text-red-600" />}
          tone="critical"
        />
        <StatCard
          label="Major Findings"
          value={analytics?.major_findings ?? 0}
          subtext="Technical inconsistency"
          icon={<ShieldAlert className="h-5 w-5 text-amber-600" />}
          tone="major"
        />
        <StatCard
          label="Minor Findings"
          value={analytics?.minor_findings ?? 0}
          subtext="Limited discrepancy"
          icon={<AlertTriangle className="h-5 w-5 text-sky-600" />}
          tone="minor"
        />
        <StatCard
          label="Advisory Findings"
          value={analytics?.advisory_findings ?? 0}
          subtext="Submission improvement note"
          icon={<Info className="h-5 w-5 text-slate-600" />}
        />
      </div>

      {/* Charts Grid */}
      {isLoading ? (
        <div className="rounded-lg border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
          Loading validation analytics...
        </div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-2">
          <ChartCard
            title="Findings by Severity"
            subtitle="System-assigned severity subject to NHAI expert review"
          >
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={analytics?.findings_by_severity || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Bar dataKey="count" radius={[4, 4, 0, 0]}>
                    {(analytics?.findings_by_severity || []).map((entry) => (
                      <Cell key={entry.name} fill={SEVERITY_COLORS[entry.name] || "#0F2942"} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </ChartCard>

          <ChartCard
            title="Findings by Category"
            subtitle="Cross-document, schedule, BOQ, and completeness breakdown"
          >
            <div className="h-64">
              {(analytics?.findings_by_category?.length || 0) === 0 ? (
                <div className="flex h-full items-center justify-center text-xs text-slate-400">
                  Run validation on a project to populate category distribution.
                </div>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={analytics?.findings_by_category || []}
                    layout="vertical"
                    margin={{ left: 25 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11 }} />
                    <YAxis dataKey="name" type="category" width={145} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#0F2942" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </div>
          </ChartCard>

          <ChartCard
            title="Documents Processed Status"
            subtitle="Ingestion, parsing, OCR, and entity extraction pipeline"
          >
            <div className="h-60">
              {(analytics?.documents_status_chart?.length || 0) === 0 ? (
                <div className="flex h-full items-center justify-center text-xs text-slate-400">
                  No documents uploaded yet.
                </div>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={analytics?.documents_status_chart || []}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#0284C7" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </div>
          </ChartCard>

          <ChartCard
            title="Validation Check Outcomes"
            subtitle="Deterministic rule checks executed across uploaded documents"
          >
            <div className="h-60">
              {(analytics?.validation_status_chart || []).every((d) => d.count === 0) ? (
                <div className="flex h-full items-center justify-center text-xs text-slate-400">
                  No validation runs executed yet.
                </div>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={analytics?.validation_status_chart || []}
                      dataKey="count"
                      nameKey="name"
                      cx="50%"
                      cy="50%"
                      outerRadius={80}
                      label
                    >
                      {(analytics?.validation_status_chart || []).map((_, idx) => (
                        <Cell key={idx} fill={VALIDATION_COLORS[idx % VALIDATION_COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              )}
            </div>
          </ChartCard>
        </div>
      )}

      {/* Recent Projects & Evaluation Status */}
      <div className="grid gap-6 lg:grid-cols-[2fr_1fr]">
        <div className="rounded-lg border border-slate-200 bg-white p-5">
          <div className="mb-4 flex items-center justify-between">
            <h3 className="text-sm font-semibold text-slate-900">Recent DPR Review Projects</h3>
            <button
              onClick={() => navigate("/projects")}
              className="text-xs font-semibold text-[#0F2942] hover:underline"
            >
              Manage All Projects
            </button>
          </div>
          {projects.length === 0 ? (
            <div className="rounded border border-dashed border-slate-300 p-6 text-center text-xs text-slate-500">
              No projects created yet. Load the Synthetic Demo Project or create a new NHAI project.
            </div>
          ) : (
            <div className="grid gap-3 sm:grid-cols-2">
              {projects.slice(0, 4).map((p) => (
                <ProjectCard
                  key={p.id}
                  project={p}
                  isActive={p.id === activeProjectId}
                  onSelect={() => setActiveProjectId(p.id)}
                />
              ))}
            </div>
          )}
        </div>

        <div className="rounded-lg border border-slate-200 bg-white p-5">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 text-[#0F2942]" />
            <h3 className="text-sm font-semibold text-slate-900">Performance &amp; Benchmark</h3>
          </div>
          <div className="mt-3 space-y-2.5 text-xs">
            <div className="flex justify-between border-b border-slate-100 pb-2">
              <span className="text-slate-500">Benchmark Precision / Recall</span>
              <span className="font-medium text-amber-800">
                {typeof analytics?.evaluation_metrics.finding_precision === "number"
                  ? `${Math.round(analytics.evaluation_metrics.finding_precision * 100)}% P / ${Math.round((analytics.evaluation_metrics.finding_recall ?? 0) * 100)}% R (F1 ${Math.round((analytics.evaluation_metrics.finding_f1 ?? 0) * 100)}%)`
                  : analytics?.evaluation_metrics.status || "Evaluation dataset not yet configured."}
              </span>
            </div>
            {typeof analytics?.evaluation_metrics.entity_recall === "number" && (
              <div className="flex justify-between border-b border-slate-100 pb-2">
                <span className="text-slate-500">Entity Recall / Cross-Doc Match</span>
                <span className="font-mono font-semibold text-emerald-700">
                  {Math.round(analytics.evaluation_metrics.entity_recall * 100)}% / {Math.round((analytics.evaluation_metrics.cross_doc_match_accuracy ?? 0) * 100)}%
                </span>
              </div>
            )}
            <div className="flex justify-between border-b border-slate-100 pb-2">
              <span className="text-slate-500">Documents Processed</span>
              <span className="font-mono font-semibold">
                {analytics?.evaluation_metrics.documents_processed ?? 0}
              </span>
            </div>
            <div className="flex justify-between border-b border-slate-100 pb-2">
              <span className="text-slate-500">Pages Processed</span>
              <span className="font-mono font-semibold">
                {analytics?.evaluation_metrics.pages_processed ?? 0}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Avg. Document Processing</span>
              <span className="font-mono font-semibold">
                {analytics?.evaluation_metrics.avg_processing_time_ms ?? 0} ms
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
