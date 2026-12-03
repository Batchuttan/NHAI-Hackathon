import type {
  AuthUser,
  DashboardAnalytics,
  DocumentPage,
  DprDocument,
  ExtractedEntity,
  Finding,
  ProcessingJob,
  Project,
  ReferenceChunk,
  ReferenceDocument,
  ReportPayload,
  ValidationRule,
  ValidationRun,
} from "@/types";

const BASE_URL = (import.meta.env.VITE_API_BASE_URL || "") + "/api";

function getAuthHeaders(): Record<string, string> {
  const token = localStorage.getItem("dpr_token");
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function request<T>(path: string, init: RequestInit = {}, timeoutMs = 45000): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  const headers: Record<string, string> = {
    ...getAuthHeaders(),
    ...(init.headers as Record<string, string> | undefined),
  };
  if (!(init.body instanceof FormData) && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }

  let resp: Response;
  try {
    resp = await fetch(`${BASE_URL}${path}`, {
      ...init,
      headers,
      signal: controller.signal,
    });
  } catch (err) {
    clearTimeout(timer);
    if (err instanceof DOMException && err.name === "AbortError") {
      throw new Error("Network timeout — the server took too long to respond. Please retry.");
    }
    throw new Error("Backend API unavailable — please ensure the FastAPI service is running.");
  } finally {
    clearTimeout(timer);
  }

  if (resp.status === 401) {
    localStorage.removeItem("dpr_token");
    if (window.location.pathname !== "/") {
      window.location.href = "/";
    }
    throw new Error("Session expired or unauthorized. Please sign in again.");
  }

  if (!resp.ok) {
    let detail = `Request failed (${resp.status})`;
    try {
      const errJson = await resp.json();
      detail = errJson.detail || detail;
    } catch {
      // ignore non-JSON body
    }
    throw new Error(detail);
  }
  if (resp.status === 204) {
    return undefined as T;
  }
  return resp.json() as Promise<T>;
}

async function fetchAuthenticatedBlob(path: string): Promise<Blob> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 60000);
  try {
    const resp = await fetch(`${BASE_URL}${path}`, {
      headers: getAuthHeaders(),
      signal: controller.signal,
    });
    if (resp.status === 401) {
      localStorage.removeItem("dpr_token");
      window.location.href = "/";
      throw new Error("Session expired. Please sign in again.");
    }
    if (!resp.ok) {
      let msg = `Download failed (${resp.status})`;
      try {
        const j = await resp.json();
        msg = j.detail || msg;
      } catch {
        // ignore
      }
      throw new Error(msg);
    }
    return await resp.blob();
  } finally {
    clearTimeout(timer);
  }
}

export const api = {
  // Health & Auth
  health: () =>
    request<{
      status: string;
      database_connected: boolean;
      ocr_available: boolean;
      ocr_detail?: { available: boolean; executable: string | null; reason: string };
      llm_provider: string;
      async_mode: string;
    }>("/health"),
  demoLogin: () => request<{ access_token: string; user: AuthUser }>("/auth/demo-login", { method: "POST" }),
  login: (email: string, password: string) =>
    request<{ access_token: string; user: AuthUser }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  logout: () => request<{ status: string }>("/auth/logout", { method: "POST" }),
  me: () => request<AuthUser>("/auth/me"),

  // Projects
  listProjects: () => request<Project[]>("/projects"),
  getProject: (id: string) => request<Project>(`/projects/${id}`),
  createProject: (payload: {
    name: string;
    highway_number: string;
    state: string;
    project_section: string;
    length_km?: number | null;
    reviewer_team?: string;
    description?: string;
  }) => request<Project>("/projects", { method: "POST", body: JSON.stringify(payload) }),
  deleteProject: (id: string) => request<void>(`/projects/${id}`, { method: "DELETE" }),
  seedSyntheticDemo: () => request<Project>("/projects/demo/seed", { method: "POST" }, 90000),

  // Documents & Upload Progress
  listDocuments: (projectId: string) => request<DprDocument[]>(`/projects/${projectId}/documents`),
  uploadDocumentsWithProgress: (
    projectId: string,
    files: File[],
    docType = "Auto",
    onProgress?: (pct: number) => void,
    autoValidate = false
  ): Promise<DprDocument[]> =>
    new Promise((resolve, reject) => {
      const fd = new FormData();
      files.forEach((f) => fd.append("files", f));
      fd.append("doc_type", docType);
      fd.append("process_immediately", "true");
      fd.append("sync_mode", "false");
      fd.append("auto_validate", autoValidate ? "true" : "false");

      const xhr = new XMLHttpRequest();
      xhr.open("POST", `${BASE_URL}/projects/${projectId}/documents`);
      const token = localStorage.getItem("dpr_token");
      if (token) xhr.setRequestHeader("Authorization", `Bearer ${token}`);
      xhr.timeout = 120000;

      xhr.upload.onprogress = (evt) => {
        if (evt.lengthComputable && onProgress) {
          onProgress(Math.round((evt.loaded / evt.total) * 100));
        }
      };
      xhr.onload = () => {
        if (xhr.status >= 200 && xhr.status < 300) {
          resolve(JSON.parse(xhr.responseText) as DprDocument[]);
        } else {
          let detail = `Upload failed (${xhr.status})`;
          try {
            detail = JSON.parse(xhr.responseText).detail || detail;
          } catch {
            // ignore
          }
          reject(new Error(detail));
        }
      };
      xhr.onerror = () => reject(new Error("Network error while uploading documents."));
      xhr.ontimeout = () => reject(new Error("Upload timed out."));
      xhr.send(fd);
    }),
  classifyDocument: (docId: string, docType: string) =>
    request<DprDocument>(`/documents/${docId}/classify`, {
      method: "PATCH",
      body: JSON.stringify({ doc_type: docType }),
    }),
  reprocessDocument: (docId: string) =>
    request<{ id: string; processing_status: string }>(`/documents/${docId}/process?sync=true`, { method: "POST" }, 90000),
  getDocumentPages: (docId: string) => request<DocumentPage[]>(`/documents/${docId}/pages`),
  getDocumentEntities: (docId: string) => request<ExtractedEntity[]>(`/documents/${docId}/entities`),
  fetchDocumentBlobUrl: async (docId: string): Promise<string> => {
    const blob = await fetchAuthenticatedBlob(`/documents/${docId}/file`);
    return URL.createObjectURL(blob);
  },
  deleteDocument: (docId: string) => request<void>(`/documents/${docId}`, { method: "DELETE" }),

  // Processing Jobs
  listProjectJobs: (projectId: string) => request<ProcessingJob[]>(`/projects/${projectId}/jobs`),
  retryJob: (jobId: string) => request<ProcessingJob>(`/jobs/${jobId}/retry`, { method: "POST" }, 90000),
  cancelJob: (jobId: string) => request<ProcessingJob>(`/jobs/${jobId}/cancel`, { method: "POST" }),

  // Validation
  runValidation: (projectId: string, moduleName = "Full Validation") =>
    request<ValidationRun>(
      `/projects/${projectId}/validate`,
      { method: "POST", body: JSON.stringify({ module_name: moduleName }) },
      90000
    ),
  listValidations: (projectId: string) => request<ValidationRun[]>(`/projects/${projectId}/validations`),
  listRules: () => request<ValidationRule[]>("/validation-rules"),
  updateRule: (ruleCode: string, payload: { tolerance_value?: number; default_severity?: string; is_active?: boolean }) =>
    request<ValidationRule>(`/validation-rules/${ruleCode}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  // Findings & Review
  listFindings: (
    projectId: string,
    params?: {
      severity?: string;
      category?: string;
      status?: string;
      document_name?: string;
      min_confidence?: number;
      date_from?: string;
      date_to?: string;
      search?: string;
    }
  ) => {
    const sp = new URLSearchParams();
    if (params?.severity) sp.set("severity", params.severity);
    if (params?.category) sp.set("category", params.category);
    if (params?.status) sp.set("status", params.status);
    if (params?.document_name) sp.set("document_name", params.document_name);
    if (params?.min_confidence !== undefined) sp.set("min_confidence", String(params.min_confidence));
    if (params?.date_from) sp.set("date_from", params.date_from);
    if (params?.date_to) sp.set("date_to", params.date_to);
    if (params?.search) sp.set("search", params.search);
    const qs = sp.toString();
    return request<Finding[]>(`/projects/${projectId}/findings${qs ? `?${qs}` : ""}`);
  },
  getFinding: (findingId: string) => request<Finding>(`/findings/${findingId}`),
  reviewFinding: (
    findingId: string,
    payload: { action_type: "mark_reviewed" | "accept" | "reject" | "resolve" | "comment"; reviewer_name: string; comment?: string }
  ) =>
    request<Finding>(`/findings/${findingId}/review`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // Dashboard & Reports
  getAnalytics: (projectId?: string) =>
    request<DashboardAnalytics>(`/dashboard/analytics${projectId ? `?project_id=${projectId}` : ""}`),
  getReportJson: (projectId: string) => request<ReportPayload>(`/projects/${projectId}/report?format=json`),
  downloadReport: async (projectId: string, format: "pdf" | "csv" | "json") => {
    const blob = await fetchAuthenticatedBlob(`/projects/${projectId}/report?format=${format}`);
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `nhai_dpr_report_${projectId.slice(0, 8)}.${format}`;
    a.click();
    URL.revokeObjectURL(url);
  },

  // Reference Library
  listReferences: () => request<ReferenceDocument[]>("/references"),
  listReferenceChunks: (refId: string) => request<ReferenceChunk[]>(`/references/${refId}/chunks`),
  uploadReference: (
    file: File,
    meta: { title: string; issuing_organization: string; document_code: string; version_date: string; is_authorized?: boolean }
  ) => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("title", meta.title);
    fd.append("issuing_organization", meta.issuing_organization);
    fd.append("document_code", meta.document_code);
    fd.append("version_date", meta.version_date);
    fd.append("is_authorized", meta.is_authorized === false ? "false" : "true");
    return request<ReferenceDocument>("/references", { method: "POST", body: fd });
  },
  updateReference: (refId: string, meta: { is_authorized?: boolean; version_date?: string; title?: string }) => {
    const fd = new FormData();
    if (meta.is_authorized !== undefined) fd.append("is_authorized", meta.is_authorized ? "true" : "false");
    if (meta.version_date !== undefined) fd.append("version_date", meta.version_date);
    if (meta.title !== undefined) fd.append("title", meta.title);
    return request<ReferenceDocument>(`/references/${refId}`, { method: "PUT", body: fd });
  },
  deleteReference: (refId: string) => request<void>(`/references/${refId}`, { method: "DELETE" }),
  searchReferences: (q: string) =>
    request<
      {
        reference_title: string;
        document_code: string;
        issuing_organization: string;
        section: string;
        clause_id?: string;
        page_number: number;
        excerpt: string;
        score: number;
      }[]
    >(`/references/search?q=${encodeURIComponent(q)}`),
};
