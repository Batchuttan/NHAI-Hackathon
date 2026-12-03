export type Severity = "CRITICAL" | "MAJOR" | "MINOR" | "ADVISORY";
export type FindingStatus = "New" | "Under Review" | "Accepted" | "Rejected" | "Resolved";

export const DOCUMENT_CATEGORIES = [
  "DPR Report",
  "Technical Schedule",
  "Drawing",
  "GAD",
  "BOQ",
  "Cost Estimate",
  "Survey Data",
  "Investigation Report",
  "Other",
] as const;

export const VALIDATION_MODULES = [
  "Technical Schedule Validation",
  "Cross-Document Consistency",
  "Completeness Check",
  "Quantity/BOQ Check",
  "Technical Parameter Validation",
  "Drawing/Report Consistency",
  "Cost Estimate Consistency",
] as const;

export interface ProjectCounts {
  total_documents: number;
  processed_documents: number;
  total_pages: number;
  total_findings: number;
  critical_findings: number;
  major_findings: number;
  minor_findings: number;
  advisory_findings: number;
  pending_review_findings: number;
}

export interface Project {
  id: string;
  name: string;
  highway_number: string;
  state: string;
  project_section: string;
  length_km: number | null;
  review_date: string | null;
  reviewer_team: string;
  description: string;
  status: string;
  is_synthetic_demo: boolean;
  created_at: string;
  updated_at: string;
  counts: ProjectCounts;
}

export interface DprDocument {
  id: string;
  project_id: string;
  filename: string;
  original_filename: string;
  file_ext: string;
  file_size_bytes: number;
  doc_type: string;
  auto_classified_type: string | null;
  classification_confidence: number;
  processing_status: string;
  processing_progress: number;
  processing_error: string | null;
  processing_time_ms: number | null;
  page_count: number;
  extracted_text_status: string;
  tables_detected: number;
  images_detected: number;
  ocr_pages_count: number;
  last_processed_at: string | null;
  metadata_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface DocumentTable {
  table_number: string;
  table_category?: string;
  confidence?: number;
  is_continuation?: boolean;
  continued_from?: string | null;
  rows: string[][];
}

export interface ProcessingJob {
  id: string;
  project_id: string;
  document_id: string | null;
  job_type: string;
  status: string;
  progress: number;
  current_stage: string;
  pages_processed: number;
  total_pages: number;
  duration_ms: number | null;
  celery_task_id: string | null;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

export interface ReferenceChunk {
  id: string;
  reference_document_id: string;
  section: string;
  clause_id: string | null;
  page_number: number;
  content: string;
}

export interface DocumentPage {
  id: string;
  document_id: string;
  page_number: number;
  section_title: string | null;
  text_content: string;
  extraction_method: string;
  ocr_confidence: number | null;
  tables_json: DocumentTable[];
  images_count: number;
}

export interface ExtractedEntity {
  id: string;
  project_id: string;
  document_id: string;
  page_number: number;
  section: string | null;
  table_ref: string | null;
  drawing_ref: string | null;
  entity_type: string;
  subject_key: string | null;
  attribute_name: string | null;
  raw_value: string;
  normalized_value: number | null;
  unit: string | null;
  snippet: string;
  confidence: number;
}

export interface Evidence {
  id: string;
  finding_id: string;
  document_id: string | null;
  document_name: string;
  role: string;
  chapter_section: string | null;
  page_number: number | null;
  table_number: string | null;
  drawing_reference: string | null;
  extracted_text: string;
  extracted_value: string;
  highlight_term: string | null;
  source_location: string;
}

export interface ReviewAction {
  id: string;
  finding_id: string;
  reviewer_name: string;
  action_type: string;
  previous_status: string;
  new_status: string;
  comment: string | null;
  created_at: string;
}

export interface Finding {
  id: string;
  finding_code: string;
  project_id: string;
  validation_run_id: string | null;
  rule_code: string | null;
  severity: Severity;
  category: string;
  title: string;
  description: string;
  source_document_id: string | null;
  source_document_name: string;
  source_page: number | null;
  source_value: string;
  related_document_id: string | null;
  related_document_name: string | null;
  related_page: number | null;
  related_value: string | null;
  difference_summary: string | null;
  why_inconsistent: string;
  applicable_requirement: string;
  reference_citation_json: Record<string, unknown> | null;
  suggested_action: string;
  ai_explanation: string | null;
  confidence: number;
  status: FindingStatus;
  ai_notice: string;
  created_at: string;
  updated_at: string;
  evidences: Evidence[];
  review_actions: ReviewAction[];
}

export interface ValidationCategoryBreakdown {
  module_name: string;
  status: string;
  total_checks: number;
  passed: number;
  warnings: number;
  failed: number;
  not_applicable: number;
}

export interface ValidationRun {
  id: string;
  project_id: string;
  module_name: string;
  status: string;
  total_checks: number;
  passed_checks: number;
  warning_checks: number;
  failed_checks: number;
  na_checks: number;
  duration_ms: number;
  category_breakdown: ValidationCategoryBreakdown[];
  created_at: string;
}

export interface ValidationRule {
  id: string;
  rule_code: string;
  category: string;
  name: string;
  description: string;
  default_severity: Severity;
  tolerance_value: number;
  tolerance_unit: string;
  reference_source: string | null;
  is_active: boolean;
}

export interface ReferenceDocument {
  id: string;
  title: string;
  issuing_organization: string;
  document_code: string;
  version_date: string;
  filename: string;
  page_count: number;
  is_authorized: boolean;
  chunks_count: number;
  created_at: string;
}

export interface DashboardAnalytics {
  total_projects: number;
  total_documents: number;
  documents_processed: number;
  documents_requiring_review: number;
  total_pages_processed: number;
  total_findings: number;
  critical_findings: number;
  major_findings: number;
  minor_findings: number;
  advisory_findings: number;
  findings_by_severity: { name: string; count: number }[];
  findings_by_category: { name: string; count: number }[];
  documents_status_chart: { name: string; count: number }[];
  validation_status_chart: { name: string; count: number }[];
  evaluation_metrics: {
    status: string;
    entity_precision?: number;
    entity_recall?: number;
    entity_f1?: number;
    finding_precision?: number;
    finding_recall?: number;
    finding_f1?: number;
    cross_doc_match_accuracy?: number;
    documents_processed: number;
    pages_processed: number;
    avg_processing_time_ms: number;
  };
}

export interface AuthUser {
  id: string;
  email: string;
  full_name: string;
  role: string;
  organization: string;
  authenticated?: boolean;
}

export interface ReportPayload {
  report_title: string;
  generated_at: string;
  report_status?: string;
  project: {
    id: string;
    name: string;
    highway_number: string;
    state: string;
    project_section: string;
    length_km: number | null;
    review_date: string;
    reviewer_team: string;
    is_synthetic_demo: boolean;
  };
  documents_reviewed: {
    filename: string;
    doc_type: string;
    page_count: number;
    tables_detected: number;
    images_detected: number;
    extracted_text_status?: string;
    status: string;
  }[];
  validation_summary: {
    total_checks: number;
    passed: number;
    warnings: number;
    failed: number;
    not_applicable: number;
    module: string;
  };
  findings_summary: {
    total: number;
    critical: number;
    major: number;
    minor: number;
    advisory: number;
    by_category: Record<string, number>;
  };
  detailed_findings: {
    finding_code: string;
    category: string;
    severity: Severity;
    title: string;
    description: string;
    source: string;
    comparison: string;
    difference: string;
    applicable_requirement: string;
    suggested_action: string;
    confidence: number;
    review_status: FindingStatus;
    ai_notice: string;
    reviewer_comments?: {
      reviewer: string;
      action: string;
      status: string;
      comment: string;
      timestamp: string;
    }[];
  }[];
  limitations: string[];
  evaluation_status: string;
  disclaimer: string;
}
