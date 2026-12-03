import { useState } from "react";
import { useForm } from "react-hook-form";
import { useMutation } from "@tanstack/react-query";
import { FolderPlus, Sparkles, Trash2 } from "lucide-react";
import { api } from "@/services/api";
import { useAppContext } from "@/hooks/useProjectContext";
import { ProjectCard } from "@/components/SummaryWidgets";
import { ConfirmDialog } from "@/components/Feedback";

interface ProjectFormValues {
  name: string;
  highway_number: string;
  state: string;
  project_section: string;
  length_km: string;
  reviewer_team: string;
  description: string;
}

export function ProjectsPage() {
  const { projects, activeProjectId, setActiveProjectId, refreshAll, pushToast } = useAppContext();
  const [deleteTarget, setDeleteTarget] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<ProjectFormValues>({
    defaultValues: {
      highway_number: "NH-44",
      reviewer_team: "NHAI Technical Appraisal Team",
    },
  });

  const createMutation = useMutation({
    mutationFn: (vals: ProjectFormValues) =>
      api.createProject({
        name: vals.name,
        highway_number: vals.highway_number,
        state: vals.state,
        project_section: vals.project_section,
        length_km: vals.length_km ? Number(vals.length_km) : null,
        reviewer_team: vals.reviewer_team,
        description: vals.description,
      }),
    onSuccess: (proj) => {
      setActiveProjectId(proj.id);
      reset();
      refreshAll();
      pushToast({ type: "success", title: "Project Created", message: proj.name });
    },
    onError: (err: Error) => {
      pushToast({ type: "error", title: "Error", message: err.message });
    },
  });

  const seedMutation = useMutation({
    mutationFn: api.seedSyntheticDemo,
    onSuccess: (proj) => {
      setActiveProjectId(proj.id);
      refreshAll();
      pushToast({
        type: "success",
        title: "Synthetic Demo Project Created",
        message: "Sample synthetic DPR files uploaded, parsed, and validated.",
      });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: api.deleteProject,
    onSuccess: () => {
      setDeleteTarget(null);
      refreshAll();
      pushToast({ type: "info", title: "Project Deleted" });
    },
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Highway DPR Projects</h1>
          <p className="text-sm text-slate-600">
            Create NHAI appraisal workspaces or select an active project for review.
          </p>
        </div>
        <button
          onClick={() => seedMutation.mutate()}
          disabled={seedMutation.isPending}
          className="inline-flex items-center gap-1.5 rounded-md border border-amber-300 bg-amber-50 px-3.5 py-2 text-xs font-semibold text-amber-900 hover:bg-amber-100 disabled:opacity-50"
        >
          <Sparkles className="h-4 w-4" />
          {seedMutation.isPending ? "Generating Synthetic Demo..." : "Seed Synthetic Demo Project"}
        </button>
      </div>

      <div className="grid gap-6 lg:grid-cols-[1fr_1.4fr]">
        {/* Create Form */}
        <div className="rounded-lg border border-slate-200 bg-white p-5">
          <div className="flex items-center gap-2 border-b border-slate-100 pb-3">
            <FolderPlus className="h-4 w-4 text-[#0F2942]" />
            <h2 className="text-sm font-semibold text-slate-900">Create New DPR Project</h2>
          </div>

          <form
            onSubmit={handleSubmit((vals) => createMutation.mutate(vals))}
            className="mt-4 space-y-3 text-sm"
          >
            <div>
              <label className="block text-xs font-semibold text-slate-700">Project Name *</label>
              <input
                {...register("name", { required: "Project name is required" })}
                placeholder="e.g., NH-48 Six-Laning Corridor DPR Review"
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm focus:border-[#0F2942] focus:outline-none"
              />
              {errors.name && <p className="mt-0.5 text-xs text-red-600">{errors.name.message}</p>}
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700">Highway Number</label>
                <input
                  {...register("highway_number")}
                  className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm focus:border-[#0F2942] focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700">Length (km)</label>
                <input
                  type="number"
                  step="0.1"
                  {...register("length_km")}
                  placeholder="42.5"
                  className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm focus:border-[#0F2942] focus:outline-none"
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700">State</label>
                <input
                  {...register("state")}
                  placeholder="Maharashtra"
                  className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm focus:border-[#0F2942] focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700">Section / Chainage</label>
                <input
                  {...register("project_section")}
                  placeholder="Km 12+000 to Km 54+500"
                  className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm focus:border-[#0F2942] focus:outline-none"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700">Reviewer / Appraisal Team</label>
              <input
                {...register("reviewer_team")}
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm focus:border-[#0F2942] focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700">Notes</label>
              <textarea
                rows={2}
                {...register("description")}
                placeholder="Scope, package details, or submission notes..."
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm focus:border-[#0F2942] focus:outline-none"
              />
            </div>

            <button
              type="submit"
              disabled={createMutation.isPending}
              className="w-full rounded-md bg-[#0F2942] px-4 py-2 text-sm font-semibold text-white hover:bg-[#193d60] disabled:opacity-50"
            >
              {createMutation.isPending ? "Creating..." : "Create Project"}
            </button>
          </form>
        </div>

        {/* Project List */}
        <div className="space-y-3">
          {projects.length === 0 ? (
            <div className="rounded-lg border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-500">
              No projects found. Create a project or seed the Synthetic Demo Project.
            </div>
          ) : (
            projects.map((p) => (
              <div key={p.id} className="relative">
                <ProjectCard
                  project={p}
                  isActive={p.id === activeProjectId}
                  onSelect={() => setActiveProjectId(p.id)}
                />
                <button
                  onClick={() => setDeleteTarget(p.id)}
                  title="Delete project"
                  className="absolute top-3 right-3 rounded p-1 text-slate-400 hover:bg-red-50 hover:text-red-600"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            ))
          )}
        </div>
      </div>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete DPR Project?"
        description="This will permanently delete the project, uploaded documents, extracted entities, and findings."
        confirmLabel="Delete Project"
        danger
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => deleteTarget && deleteMutation.mutate(deleteTarget)}
      />
    </div>
  );
}
