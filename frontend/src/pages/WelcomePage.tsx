import { useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  ArrowRight,
  CheckCircle2,
  FileSearch,
  Layers,
  Shield,
  ShieldCheck,
} from "lucide-react";
import { api } from "@/services/api";
import { useAppContext } from "@/hooks/useProjectContext";

export function WelcomePage() {
  const navigate = useNavigate();
  const { setUser, setActiveProjectId, refreshAll, pushToast } = useAppContext();
  const [email, setEmail] = useState("reviewer@nhai-appraisal.demo");
  const [password, setPassword] = useState("NhaiDemo@2026");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleStartReview = async (withDemoSeed: boolean) => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.demoLogin();
      localStorage.setItem("dpr_token", res.access_token);
      setUser(res.user);

      if (withDemoSeed) {
        const existing = await api.listProjects();
        if (existing.length === 0) {
          const demo = await api.seedSyntheticDemo();
          setActiveProjectId(demo.id);
          pushToast({
            type: "info",
            title: "Synthetic Demo Project Ready",
            message: "Loaded clearly labeled synthetic DPR files and ran cross-document validation.",
          });
        }
      }
      refreshAll();
      navigate("/dashboard");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to initialize session");
    } finally {
      setLoading(false);
    }
  };

  const handleCredentialLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const res = await api.login(email, password);
      localStorage.setItem("dpr_token", res.access_token);
      setUser(res.user);
      refreshAll();
      navigate("/dashboard");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-100">
      <header className="border-b border-slate-200 bg-[#0F2942] px-6 py-4 text-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-md bg-amber-500 text-[#0F2942]">
              <Shield className="h-6 w-6" />
            </div>
            <div>
              <h1 className="text-lg font-bold tracking-tight">DPR Intelligence</h1>
              <p className="text-xs text-slate-300">
                AI-Assisted DPR Review &amp; Validation Platform for Highway Projects
              </p>
            </div>
          </div>
          <span className="rounded border border-white/20 bg-white/10 px-3 py-1 text-xs font-medium">
            NHAI Innovation Hackathon 8.0 PoC
          </span>
        </div>
      </header>

      <main className="mx-auto grid max-w-6xl gap-8 px-6 py-10 lg:grid-cols-[1.35fr_0.9fr] lg:items-start">
        <div className="space-y-6">
          <div className="rounded-lg border border-slate-200 bg-white p-6 shadow-xs">
            <p className="text-xs font-bold uppercase tracking-widest text-[#0F2942]">
              Evidence-Backed Highway Appraisal
            </p>
            <h2 className="mt-2 text-2xl font-bold text-slate-900">
              Automating Technical Schedule &amp; Cross-Document Checks for National Highway DPRs
            </h2>
            <p className="mt-3 text-sm leading-relaxed text-slate-600">
              Detailed Project Reports span thousands of pages across reports, technical schedules,
              BOQs, cost estimates, and General Arrangement Drawings (GADs). DPR Intelligence pairs
              deterministic cross-document comparison engines with grounded AI explanations to flag
              chainage, dimension, quantity, and completeness discrepancies with page-level evidence.
            </p>

            <div className="mt-6 flex flex-wrap gap-3">
              <button
                disabled={loading}
                onClick={() => handleStartReview(true)}
                className="inline-flex items-center gap-2 rounded-md bg-[#0F2942] px-5 py-2.5 text-sm font-semibold text-white hover:bg-[#193d60] disabled:opacity-60"
              >
                {loading ? "Preparing Workspace..." : "Start Review (Load Demo if Empty)"}
                <ArrowRight className="h-4 w-4" />
              </button>
              <button
                disabled={loading}
                onClick={() => handleStartReview(false)}
                className="inline-flex items-center gap-2 rounded-md border border-slate-300 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-60"
              >
                Open Empty Workspace
              </button>
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <div className="rounded-lg border border-slate-200 bg-white p-4">
              <Layers className="h-5 w-5 text-[#0F2942]" />
              <h3 className="mt-2 text-sm font-semibold text-slate-900">Structured Extraction</h3>
              <p className="mt-1 text-xs text-slate-600">
                Parses PDFs, DOCX, Excel BOQs, CSVs, and drawings into chainages, structure IDs, dimensions, and quantities.
              </p>
            </div>
            <div className="rounded-lg border border-slate-200 bg-white p-4">
              <ShieldCheck className="h-5 w-5 text-[#0F2942]" />
              <h3 className="mt-2 text-sm font-semibold text-slate-900">Deterministic Validation</h3>
              <p className="mt-1 text-xs text-slate-600">
                Cross-checks DPR reports against schedules, GADs, BOQs, and cost estimates without hallucinating standards.
              </p>
            </div>
            <div className="rounded-lg border border-slate-200 bg-white p-4">
              <FileSearch className="h-5 w-5 text-[#0F2942]" />
              <h3 className="mt-2 text-sm font-semibold text-slate-900">Explainable Evidence</h3>
              <p className="mt-1 text-xs text-slate-600">
                Every finding cites exact source documents, page numbers, table rows, and awaits expert sign-off.
              </p>
            </div>
          </div>

          <div className="flex items-start gap-2.5 rounded-lg border border-amber-200 bg-amber-50 p-4 text-xs text-amber-950">
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
            <div>
              <strong>Expert-Assistive Design:</strong> This platform assists NHAI Principal/Domain
              Experts and Appraisal Committees. All AI-generated observations are labeled{" "}
              <em>“AI-generated finding — requires expert review.”</em>
            </div>
          </div>
        </div>

        {/* Optional Reviewer JWT Login Card */}
        <div className="rounded-lg border border-slate-200 bg-white p-6 shadow-xs">
          <h3 className="text-base font-bold text-slate-900">Appraisal Officer Sign-In</h3>
          <p className="mt-1 text-xs text-slate-500">
            JWT authentication backed by FastAPI. Demo credentials are prefilled for evaluation.
          </p>

          {error && (
            <div className="mt-3 rounded border border-red-200 bg-red-50 p-2.5 text-xs text-red-700">
              {error}
            </div>
          )}

          <form onSubmit={handleCredentialLogin} className="mt-4 space-y-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700">Official Email</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-[#0F2942] focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700">Password</label>
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-[#0F2942] focus:outline-none"
              />
            </div>
            <button
              type="submit"
              disabled={loading}
              className="w-full rounded-md bg-slate-800 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-900 disabled:opacity-60"
            >
              Sign In with JWT
            </button>
          </form>

          <div className="mt-5 border-t border-slate-100 pt-4 text-xs text-slate-500">
            <p className="font-semibold text-slate-700">Demo Workflow (2–3 min):</p>
            <ol className="mt-1.5 list-decimal space-y-1 pl-4">
              <li>Click <strong>Start Review</strong> to open the dashboard</li>
              <li>Inspect uploaded DPR, Schedule, GAD &amp; BOQ files</li>
              <li>Run Validation Center checks</li>
              <li>Trace discrepancy evidence across documents &amp; export report</li>
            </ol>
          </div>
        </div>
      </main>
    </div>
  );
}
