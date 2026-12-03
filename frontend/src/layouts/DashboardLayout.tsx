import { useState } from "react";
import { Navigate, NavLink, Outlet, useNavigate } from "react-router-dom";
import { api } from "@/services/api";
import {
  AlertTriangle,
  Bell,
  BookMarked,
  CheckSquare,
  FileCheck2,
  FileSearch,
  FileSpreadsheet,
  FolderKanban,
  LayoutDashboard,
  LogOut,
  Menu,
  Search,
  Settings,
  Shield,
  UploadCloud,
  X,
} from "lucide-react";
import { useAppContext } from "@/hooks/useProjectContext";
import { ToastContainer } from "@/components/Feedback";

const NAV_ITEMS = [
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { to: "/projects", label: "Projects", icon: FolderKanban },
  { to: "/upload", label: "New DPR Review", icon: UploadCloud },
  { to: "/documents", label: "Documents", icon: FileSpreadsheet },
  { to: "/validation", label: "Validation Center", icon: CheckSquare },
  { to: "/findings", label: "Findings", icon: AlertTriangle },
  { to: "/evidence", label: "Evidence Viewer", icon: FileSearch },
  { to: "/reports", label: "Reports", icon: FileCheck2 },
  { to: "/references", label: "Reference Library", icon: BookMarked },
  { to: "/settings", label: "Settings", icon: Settings },
];

export function DashboardLayout() {
  const {
    projects,
    activeProjectId,
    setActiveProjectId,
    activeProject,
    user,
    setUser,
    globalSearch,
    setGlobalSearch,
  } = useAppContext();
  const [mobileOpen, setMobileOpen] = useState(false);
  const navigate = useNavigate();

  if (!localStorage.getItem("dpr_token")) {
    return <Navigate to="/" replace />;
  }

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    navigate("/findings");
  };

  const pendingAlerts = activeProject?.counts.pending_review_findings || 0;

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900">
      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-64 flex-col bg-[#0F2942] text-slate-100 transition-transform lg:static lg:translate-x-0 ${mobileOpen ? "translate-x-0" : "-translate-x-full"
          }`}
      >
        <div className="flex h-16 items-center justify-between border-b border-white/10 px-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-md bg-amber-500 text-[#0F2942]">
              <Shield className="h-5 w-5" />
            </div>
            <div>
              <p className="text-sm font-bold tracking-tight text-white">DPR Intelligence</p>
              <p className="text-[10px] uppercase tracking-wider text-slate-300">NHAI Appraisal Suite</p>
            </div>
          </div>
          <button
            className="text-slate-300 lg:hidden"
            onClick={() => setMobileOpen(false)}
            aria-label="Close sidebar"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={() => setMobileOpen(false)}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition ${isActive
                    ? "bg-white/15 text-white shadow-xs"
                    : "text-slate-300 hover:bg-white/10 hover:text-white"
                  }`
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="border-t border-white/10 p-3 text-[11px] text-slate-300">
          <p className="font-semibold text-amber-300">Human-in-the-Loop Governance</p>
          <p className="mt-0.5 leading-relaxed opacity-90">
            Assists NHAI Domain Experts &amp; Appraisal Committees. AI findings require expert review.
          </p>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Navigation Bar */}
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-4 border-b border-slate-200 bg-white px-4 lg:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="rounded-md border border-slate-200 p-1.5 text-slate-700 lg:hidden"
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </button>

            <div className="flex items-center gap-2">
              <span className="hidden text-xs font-semibold uppercase tracking-wider text-slate-500 sm:inline">
                Active Project:
              </span>
              <select
                value={activeProjectId || ""}
                onChange={(e) => setActiveProjectId(e.target.value || null)}
                className="max-w-[260px] rounded-md border border-slate-300 bg-slate-50 px-2.5 py-1.5 text-sm font-medium text-slate-900 focus:border-[#0F2942] focus:outline-none"
              >
                {projects.length === 0 ? (
                  <option value="">No projects yet</option>
                ) : (
                  projects.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name} ({p.highway_number})
                    </option>
                  ))
                )}
              </select>
              {activeProject?.is_synthetic_demo && (
                <span className="hidden rounded bg-amber-100 px-2 py-0.5 text-[10px] font-bold uppercase text-amber-800 md:inline">
                  Synthetic Demo
                </span>
              )}
            </div>
          </div>

          <div className="flex items-center gap-3">
            <form onSubmit={handleSearchSubmit} className="relative hidden md:block">
              <Search className="absolute top-2.5 left-2.5 h-4 w-4 text-slate-400" />
              <input
                type="text"
                value={globalSearch}
                onChange={(e) => setGlobalSearch(e.target.value)}
                placeholder="Search findings, IDs, chainages..."
                className="w-60 rounded-md border border-slate-300 bg-slate-50 py-1.5 pr-3 pl-8 text-sm focus:border-[#0F2942] focus:bg-white focus:outline-none"
              />
            </form>

            <button
              onClick={() => navigate("/findings")}
              title="Pending expert review findings"
              className="relative rounded-md border border-slate-200 p-2 text-slate-600 hover:bg-slate-50"
            >
              <Bell className="h-4 w-4" />
              {pendingAlerts > 0 && (
                <span className="absolute -top-1.5 -right-1.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-red-600 px-1 text-[10px] font-bold text-white">
                  {pendingAlerts}
                </span>
              )}
            </button>

            <div className="flex items-center gap-2 border-l border-slate-200 pl-3">
              <div className="hidden text-right sm:block">
                <p className="text-xs font-semibold text-slate-800">
                  {user?.full_name || "NHAI Reviewer"}
                </p>
                <p className="text-[11px] text-slate-500">
                  {user?.organization || "Appraisal Division"}
                </p>
              </div>
              <button
                onClick={async () => {
                  try {
                    await api.logout();
                  } catch {
                    // ignore
                  }
                  localStorage.removeItem("dpr_token");
                  setUser(null);
                  navigate("/");
                }}
                title="Sign Out"
                className="rounded-md border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-100"
              >
                <LogOut className="h-4 w-4" />
              </button>
            </div>
          </div>
        </header>

        {/* Page Body */}
        <main className="flex-1 p-4 lg:p-6">
          <Outlet />
        </main>

        {/* Footer Governance Notice */}
        <footer className="border-t border-slate-200 bg-white px-6 py-2.5 text-center text-xs text-slate-500">
          DPR Intelligence • AI-Assisted DPR Review &amp; Validation Platform •{" "}
          <span className="font-medium text-slate-700">
            AI-generated findings assist NHAI Principal/Domain Experts and do not constitute final engineering approval.
          </span>
        </footer>
      </div>

      <ToastContainer />
    </div>
  );
}
