import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, Cpu, Database, Lock, RefreshCw, Server, XCircle } from "lucide-react";
import { api } from "@/services/api";
import { useAppContext } from "@/hooks/useProjectContext";

export function SettingsPage() {
  const { user } = useAppContext();
  const { data: health, isLoading, error, refetch } = useQuery({
    queryKey: ["health"],
    queryFn: api.health,
  });

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold text-slate-900">System Diagnostics &amp; Governance Settings</h1>
          <p className="text-sm text-slate-600">
            Runtime status, AI safety guardrails, and storage configuration (API keys are never exposed to the client).
          </p>
        </div>
        <button
          onClick={() => refetch()}
          className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
        >
          <RefreshCw className="h-3.5 w-3.5" /> Refresh Diagnostics
        </button>
      </div>

      {isLoading ? (
        <div className="rounded-lg border border-slate-200 bg-white p-6 text-sm text-slate-500">
          Checking backend health...
        </div>
      ) : error ? (
        <div className="flex items-center justify-between rounded-lg border border-red-200 bg-red-50 p-5 text-sm text-red-800">
          <div className="flex items-center gap-2">
            <XCircle className="h-4 w-4 text-red-600" />
            <span>{error instanceof Error ? error.message : "Backend health check failed."}</span>
          </div>
          <button onClick={() => refetch()} className="rounded border border-red-300 bg-white px-3 py-1 text-xs font-semibold">
            Retry
          </button>
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          <div className="rounded-lg border border-slate-200 bg-white p-5">
            <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
              <Server className="h-4 w-4 text-[#0F2942]" /> Backend Services
            </h3>
            <dl className="mt-3 space-y-2 text-xs">
              <div className="flex justify-between border-b border-slate-100 pb-2">
                <dt className="text-slate-500">API Status</dt>
                <dd className="inline-flex items-center gap-1 font-semibold text-emerald-700">
                  <CheckCircle2 className="h-3.5 w-3.5" /> {health?.status}
                </dd>
              </div>
              <div className="flex justify-between border-b border-slate-100 pb-2">
                <dt className="flex items-center gap-1 text-slate-500">
                  <Database className="h-3.5 w-3.5" /> Database Connection
                </dt>
                <dd className="font-mono font-semibold">
                  {health?.database_connected ? "Connected" : "Disconnected"}
                </dd>
              </div>
              <div className="flex justify-between border-b border-slate-100 pb-2">
                <dt className="text-slate-500">Worker Architecture</dt>
                <dd className="font-mono">{health?.async_mode}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-slate-500">OCR Engine (Tesseract)</dt>
                <dd className="text-right font-mono">
                  {health?.ocr_available
                    ? `Available (${health?.ocr_detail?.executable || "PATH"})`
                    : health?.ocr_detail?.reason || "Unavailable"}
                </dd>
              </div>
            </dl>
          </div>

          <div className="rounded-lg border border-slate-200 bg-white p-5">
            <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
              <Cpu className="h-4 w-4 text-[#0F2942]" /> Reviewer &amp; AI Guardrails
            </h3>
            <dl className="mt-3 space-y-2 text-xs">
              <div className="flex justify-between border-b border-slate-100 pb-2">
                <dt className="text-slate-500">Authenticated Reviewer</dt>
                <dd className="font-semibold text-slate-900">{user?.full_name || "NHAI Reviewer"}</dd>
              </div>
              <div className="flex justify-between border-b border-slate-100 pb-2">
                <dt className="text-slate-500">LLM Explanation Provider</dt>
                <dd className="font-mono uppercase">{health?.llm_provider || "none (deterministic)"}</dd>
              </div>
              <div className="flex justify-between border-b border-slate-100 pb-2">
                <dt className="flex items-center gap-1 text-slate-500">
                  <Lock className="h-3.5 w-3.5" /> Secret Key Handling
                </dt>
                <dd className="font-semibold text-emerald-700">Server-side .env only</dd>
              </div>
              <div className="pt-1 text-slate-600">
                <ul className="list-disc space-y-1 pl-4">
                  <li>Zero hallucinated IRC / MoRTH / NHAI circular numbers</li>
                  <li>Mandatory source document &amp; page evidence per finding</li>
                  <li>All findings explicitly marked for NHAI expert review</li>
                </ul>
              </div>
            </dl>
          </div>
        </div>
      )}
    </div>
  );
}
