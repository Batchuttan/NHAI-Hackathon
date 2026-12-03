import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { AlertTriangle, CheckCircle2, History, Play, ShieldCheck, XCircle } from "lucide-react";
import { api } from "@/services/api";
import { useAppContext } from "@/hooks/useProjectContext";
import { VALIDATION_MODULES } from "@/types";
import { formatDateTime } from "@/lib/utils";
import { ValidationSummary } from "@/components/SummaryWidgets";

export function ValidationCenterPage() {
  const navigate = useNavigate();
  const { activeProjectId, activeProject, pushToast, refreshAll } = useAppContext();
  const [runningModule, setRunningModule] = useState<string | null>(null);

  const { data: runs = [] } = useQuery({
    queryKey: ["validations", activeProjectId],
    queryFn: () => (activeProjectId ? api.listValidations(activeProjectId) : Promise.resolve([])),
    enabled: Boolean(activeProjectId),
  });

  const { data: rules = [] } = useQuery({
    queryKey: ["validation-rules"],
    queryFn: api.listRules,
  });

  const validateMutation = useMutation({
    mutationFn: (moduleName: string) => {
      if (!activeProjectId) throw new Error("Select an active project first");
      setRunningModule(moduleName);
      return api.runValidation(activeProjectId, moduleName);
    },
    onSuccess: (run) => {
      setRunningModule(null);
      refreshAll();
      pushToast({
        type: "success",
        title: `${run.module_name} Completed`,
        message: `${run.total_checks} checks run: ${run.passed_checks} passed, ${run.warning_checks} warnings, ${run.failed_checks} failed.`,
      });
    },
    onError: (err: Error) => {
      setRunningModule(null);
      pushToast({ type: "error", title: "Validation Failed", message: err.message });
    },
  });

  const updateRuleMutation = useMutation({
    mutationFn: ({ ruleCode, tolerance }: { ruleCode: string; tolerance: number }) =>
      api.updateRule(ruleCode, { tolerance_value: tolerance }),
    onSuccess: (r) => {
      refreshAll();
      pushToast({
        type: "success",
        title: "Rule Updated",
        message: `${r.rule_code} tolerance set to ${r.tolerance_value} ${r.tolerance_unit}.`,
      });
    },
    onError: (err: Error) => pushToast({ type: "error", title: "Rule Update Failed", message: err.message }),
  });

  const toggleRuleMutation = useMutation({
    mutationFn: ({ ruleCode, isActive }: { ruleCode: string; isActive: boolean }) =>
      api.updateRule(ruleCode, { is_active: isActive }),
    onSuccess: () => refreshAll(),
  });

  const latestRun = runs[0] || null;
  const breakdownMap = new Map((latestRun?.category_breakdown || []).map((b) => [b.module_name, b]));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Validation Center</h1>
          <p className="text-sm text-slate-600">
            {activeProject
              ? `Deterministic technical schedule, cross-document, BOQ, and completeness engine for ${activeProject.name}`
              : "Select a project to execute validation checks."}
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            disabled={!activeProjectId || validateMutation.isPending}
            onClick={() => validateMutation.mutate("Full Validation")}
            className="inline-flex items-center gap-2 rounded-md bg-[#0F2942] px-4 py-2 text-sm font-semibold text-white hover:bg-[#193d60] disabled:opacity-50"
          >
            <Play className="h-4 w-4" />
            {runningModule === "Full Validation" ? "Running Full Validation..." : "Run Full Validation"}
          </button>
          <button
            onClick={() => navigate("/findings")}
            className="rounded-md border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
          >
            View Findings
          </button>
        </div>
      </div>

      {validateMutation.isPending && (
        <div className="rounded-lg border border-blue-200 bg-blue-50 p-3 text-xs font-medium text-blue-900">
          Executing deterministic checks and grounded RAG lookup for <strong>{runningModule}</strong>...
        </div>
      )}

      <ValidationSummary run={latestRun} />

      {/* 7 Core Validation Modules */}
      <div className="grid gap-4 md:grid-cols-2">
        {VALIDATION_MODULES.map((mod) => {
          const stats = breakdownMap.get(mod);
          const isRunning = runningModule === mod;
          return (
            <div
              key={mod}
              className="flex flex-col justify-between rounded-lg border border-slate-200 bg-white p-4 shadow-xs"
            >
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <ShieldCheck className="h-4 w-4 text-[#0F2942]" />
                    <h3 className="text-sm font-semibold text-slate-900">{mod}</h3>
                  </div>
                  <span
                    className={`rounded px-2 py-0.5 text-[11px] font-semibold uppercase ${
                      !stats
                        ? "bg-slate-100 text-slate-600"
                        : stats.failed > 0
                          ? "bg-red-50 text-red-700"
                          : stats.warnings > 0
                            ? "bg-amber-50 text-amber-700"
                            : stats.status === "not_applicable"
                              ? "bg-slate-100 text-slate-600"
                              : "bg-emerald-50 text-emerald-700"
                    }`}
                  >
                    {stats ? stats.status.replace("_", " ") : "Pending"}
                  </span>
                </div>

                <div className="mt-3 grid grid-cols-5 gap-2 rounded bg-slate-50 p-2.5 text-center text-xs">
                  <div>
                    <p className="font-mono font-bold text-slate-900">{stats?.total_checks ?? 0}</p>
                    <p className="text-[10px] text-slate-500">Checks</p>
                  </div>
                  <div>
                    <p className="flex items-center justify-center gap-0.5 font-mono font-bold text-emerald-700">
                      <CheckCircle2 className="h-3 w-3" /> {stats?.passed ?? 0}
                    </p>
                    <p className="text-[10px] text-slate-500">Passed</p>
                  </div>
                  <div>
                    <p className="flex items-center justify-center gap-0.5 font-mono font-bold text-amber-700">
                      <AlertTriangle className="h-3 w-3" /> {stats?.warnings ?? 0}
                    </p>
                    <p className="text-[10px] text-slate-500">Warn</p>
                  </div>
                  <div>
                    <p className="flex items-center justify-center gap-0.5 font-mono font-bold text-red-700">
                      <XCircle className="h-3 w-3" /> {stats?.failed ?? 0}
                    </p>
                    <p className="text-[10px] text-slate-500">Failed</p>
                  </div>
                  <div>
                    <p className="font-mono font-bold text-slate-500">{stats?.not_applicable ?? 0}</p>
                    <p className="text-[10px] text-slate-500">N/A</p>
                  </div>
                </div>
              </div>

              <div className="mt-3 flex justify-end">
                <button
                  disabled={!activeProjectId || validateMutation.isPending}
                  onClick={() => validateMutation.mutate(mod)}
                  className="inline-flex items-center gap-1.5 rounded border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                >
                  <Play className="h-3 w-3" /> {isRunning ? "Running..." : "Run Module"}
                </button>
              </div>
            </div>
          );
        })}
      </div>

      {/* Validation Run History */}
      {runs.length > 0 && (
        <div className="rounded-lg border border-slate-200 bg-white p-5">
          <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
            <History className="h-4 w-4 text-[#0F2942]" /> Validation Run History ({runs.length})
          </h3>
          <div className="mt-3 overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50 text-left font-semibold text-slate-600">
                <tr>
                  <th className="px-3 py-2">Module</th>
                  <th className="px-3 py-2">Checks</th>
                  <th className="px-3 py-2">Passed</th>
                  <th className="px-3 py-2">Warnings</th>
                  <th className="px-3 py-2">Failed</th>
                  <th className="px-3 py-2">Duration</th>
                  <th className="px-3 py-2">Timestamp</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {runs.slice(0, 10).map((r) => (
                  <tr key={r.id}>
                    <td className="px-3 py-2 font-medium text-slate-900">{r.module_name}</td>
                    <td className="px-3 py-2 font-mono">{r.total_checks}</td>
                    <td className="px-3 py-2 font-mono text-emerald-700">{r.passed_checks}</td>
                    <td className="px-3 py-2 font-mono text-amber-700">{r.warning_checks}</td>
                    <td className="px-3 py-2 font-mono text-red-700">{r.failed_checks}</td>
                    <td className="px-3 py-2 font-mono">{r.duration_ms} ms</td>
                    <td className="px-3 py-2 font-mono text-slate-500">{formatDateTime(r.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Configurable Validation Rules Table */}
      <div className="rounded-lg border border-slate-200 bg-white p-5">
        <h3 className="text-sm font-semibold text-slate-900">
          Configurable Rule Registry ({rules.length})
        </h3>
        <p className="mt-0.5 text-xs text-slate-500">
          Adjust numerical comparison tolerances or toggle active rules; rerun validation to apply.
        </p>
        <div className="mt-3 overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-xs">
            <thead className="bg-slate-50 text-left font-semibold text-slate-600">
              <tr>
                <th className="px-3 py-2">Active</th>
                <th className="px-3 py-2">Rule Code</th>
                <th className="px-3 py-2">Module</th>
                <th className="px-3 py-2">Rule Name</th>
                <th className="px-3 py-2">Tolerance</th>
                <th className="px-3 py-2">Severity</th>
                <th className="px-3 py-2">Reference Basis</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {rules.map((r) => (
                <tr key={r.id}>
                  <td className="px-3 py-2">
                    <input
                      type="checkbox"
                      checked={r.is_active}
                      onChange={(e) => toggleRuleMutation.mutate({ ruleCode: r.rule_code, isActive: e.target.checked })}
                    />
                  </td>
                  <td className="px-3 py-2 font-mono font-bold text-[#0F2942]">{r.rule_code}</td>
                  <td className="px-3 py-2 text-slate-700">{r.category}</td>
                  <td className="px-3 py-2 font-medium text-slate-900">{r.name}</td>
                  <td className="px-3 py-2 font-mono">
                    <input
                      type="number"
                      step="0.1"
                      defaultValue={r.tolerance_value}
                      onBlur={(e) => {
                        const val = Number(e.target.value);
                        if (!Number.isNaN(val) && val !== r.tolerance_value) {
                          updateRuleMutation.mutate({ ruleCode: r.rule_code, tolerance: val });
                        }
                      }}
                      className="w-16 rounded border border-slate-300 px-1.5 py-0.5 text-xs"
                    />{" "}
                    {r.tolerance_unit}
                  </td>
                  <td className="px-3 py-2 font-semibold">{r.default_severity}</td>
                  <td className="px-3 py-2 text-slate-600">{r.reference_source}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
