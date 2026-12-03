import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/services/api";
import type { AuthUser, Project } from "@/types";

export interface ToastItem {
  id: string;
  type: "success" | "error" | "info";
  title: string;
  message?: string;
}

interface AppContextValue {
  activeProjectId: string | null;
  setActiveProjectId: (id: string | null) => void;
  activeProject: Project | null;
  projects: Project[];
  projectsLoading: boolean;
  user: AuthUser | null;
  setUser: (u: AuthUser | null) => void;
  globalSearch: string;
  setGlobalSearch: (s: string) => void;
  toasts: ToastItem[];
  pushToast: (toast: Omit<ToastItem, "id">) => void;
  dismissToast: (id: string) => void;
  refreshAll: () => void;
}

const AppContext = createContext<AppContextValue | undefined>(undefined);

export function AppProvider({ children }: { children: React.ReactNode }) {
  const queryClient = useQueryClient();
  const [activeProjectId, setActiveProjectIdState] = useState<string | null>(() =>
    localStorage.getItem("dpr_active_project_id")
  );
  const [user, setUser] = useState<AuthUser | null>(null);
  const [globalSearch, setGlobalSearch] = useState("");
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const hasToken = Boolean(localStorage.getItem("dpr_token")) || Boolean(user);

  const { data: projects = [], isLoading: projectsLoading } = useQuery({
    queryKey: ["projects"],
    queryFn: api.listProjects,
    enabled: hasToken,
  });

  useEffect(() => {
    if (localStorage.getItem("dpr_token")) {
      api.me().then(setUser).catch(() => { });
    }
  }, []);

  useEffect(() => {
    if (projects.length > 0 && (!activeProjectId || !projects.some((p) => p.id === activeProjectId))) {
      setActiveProjectIdState(projects[0].id);
      localStorage.setItem("dpr_active_project_id", projects[0].id);
    }
  }, [projects, activeProjectId]);

  const setActiveProjectId = useCallback((id: string | null) => {
    setActiveProjectIdState(id);
    if (id) {
      localStorage.setItem("dpr_active_project_id", id);
    } else {
      localStorage.removeItem("dpr_active_project_id");
    }
  }, []);

  const pushToast = useCallback((toast: Omit<ToastItem, "id">) => {
    const id = Math.random().toString(36).slice(2, 9);
    setToasts((prev) => [...prev, { ...toast, id }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4500);
  }, []);

  const dismissToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const refreshAll = useCallback(() => {
    queryClient.invalidateQueries();
  }, [queryClient]);

  const activeProject = projects.find((p) => p.id === activeProjectId) || null;

  return (
    <AppContext.Provider
      value={{
        activeProjectId,
        setActiveProjectId,
        activeProject,
        projects,
        projectsLoading,
        user,
        setUser,
        globalSearch,
        setGlobalSearch,
        toasts,
        pushToast,
        dismissToast,
        refreshAll,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useAppContext(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useAppContext must be used inside AppProvider");
  return ctx;
}
