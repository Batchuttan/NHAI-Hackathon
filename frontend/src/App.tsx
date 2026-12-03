import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AppProvider } from "@/hooks/useProjectContext";
import { DashboardLayout } from "@/layouts/DashboardLayout";
import { WelcomePage } from "@/pages/WelcomePage";
import { DashboardPage } from "@/pages/DashboardPage";
import { ProjectsPage } from "@/pages/ProjectsPage";
import { NewReviewUploadPage } from "@/pages/NewReviewUploadPage";
import { DocumentsWorkspacePage } from "@/pages/DocumentsWorkspacePage";
import { ValidationCenterPage } from "@/pages/ValidationCenterPage";
import { FindingsPage } from "@/pages/FindingsPage";
import { FindingDetailPage } from "@/pages/FindingDetailPage";
import { EvidenceViewerPage } from "@/pages/EvidenceViewerPage";
import { ReportsPage } from "@/pages/ReportsPage";
import { ReferenceLibraryPage } from "@/pages/ReferenceLibraryPage";
import { SettingsPage } from "@/pages/SettingsPage";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 10_000,
      retry: 1,
    },
  },
});

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AppProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/" element={<WelcomePage />} />
            <Route element={<DashboardLayout />}>
              <Route path="/dashboard" element={<DashboardPage />} />
              <Route path="/projects" element={<ProjectsPage />} />
              <Route path="/upload" element={<NewReviewUploadPage />} />
              <Route path="/documents" element={<DocumentsWorkspacePage />} />
              <Route path="/validation" element={<ValidationCenterPage />} />
              <Route path="/findings" element={<FindingsPage />} />
              <Route path="/findings/:findingId" element={<FindingDetailPage />} />
              <Route path="/evidence" element={<EvidenceViewerPage />} />
              <Route path="/reports" element={<ReportsPage />} />
              <Route path="/references" element={<ReferenceLibraryPage />} />
              <Route path="/settings" element={<SettingsPage />} />
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </AppProvider>
    </QueryClientProvider>
  );
}

export default App;
