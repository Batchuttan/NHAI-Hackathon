# Technical Documentation — DPR Intelligence

## 1. Component Descriptions
- **Frontend (`frontend/src/`)**: Single-page React 18 + TypeScript application organized into `layouts/`, `pages/`, `components/`, `hooks/`, `services/`, and `types/`. Uses TanStack Query for caching/polling and Recharts for appraisal analytics.
- **API Gateway (`backend/app/api/routes/`)**: FastAPI routers exposing REST endpoints under `/api` with OpenAPI schema generation at `/docs`.
- **Document Processing (`services/document_service.py`, `services/ocr_service.py`, `workers/document_worker.py`)**: Extracts native PDF text via PyMuPDF, tables via `pdfplumber`, Word tables/paragraphs via `python-docx`, Excel sheets via `openpyxl`, and optional OCR via `pytesseract`.
- **Entity Extraction (`services/extraction_service.py`)**: Extracts and normalizes chainages, structure IDs, dimensional attributes (`length`, `width`, `clearance`), quantities, costs, drawing references, and technical parameters, preserving `page_number`, `section`, `table_ref`, `drawing_ref`, and `snippet`.
- **Validation & Comparison Engines (`backend/app/engines/`)**:
  - `rules_engine.py`: Default rule registry and deterministic severity classification thresholds.
  - `consistency_engine.py`: Cross-document and intra-document chainage, dimension, and structure-presence verification.
  - `quantity_engine.py`: Unit-normalized BOQ vs. Cost Estimate quantity and amount reconciliation.
  - `completeness_engine.py`: Submission category coverage and missing schedule field detection.
  - `technical_validation_engine.py`: Cross-volume geometric and pavement design parameter consistency.
- **Evidence & RAG Layer (`services/evidence_service.py`, `services/ai_service.py`)**: Indexes authorized reference documents into chunks and retrieves matching sections/clauses via smooth TF-IDF cosine similarity. Never invents IRC/MoRTH/NHAI references.
- **Report Engine (`services/report_service.py`)**: Compiles structured JSON, CSV, and ReportLab-generated PDF appraisal reports.

## 2. Database Schema
Managed via SQLAlchemy ORM (`backend/app/models/`) and Alembic (`backend/alembic/`):
- `users`: Reviewer accounts and PBKDF2-HMAC password hashes.
- `projects`: Highway number, state, section, length, reviewer team, and `is_synthetic_demo` flag.
- `documents` & `document_pages`: File metadata, classification, processing status/progress, per-page text, OCR confidence, and extracted tables JSON.
- `extracted_entities`: Indexed by `(project_id, entity_type, subject_key)` and `page_number`.
- `validation_rules` & `validation_runs`: Configurable tolerances and per-module run summaries.
- `findings` & `evidences`: Indexed by `(project_id, severity, status)`, linked to primary, comparison, and reference evidence snippets.
- `review_actions` & `reports`: Expert audit trail and saved report snapshots.

## 3. Severity Classification Rules
- **CRITICAL**: Chainage discrepancy ≥ 500 m; vertical clearance mismatch ≥ 0.3 m; quantity variance ≥ 20%; inconsistent design speed or vertical clearance across volumes.
- **MAJOR**: Chainage discrepancy 25–500 m; dimension discrepancy ≥ 2.0 m; quantity variance 3–20%; structure missing between DPR and Schedule; missing essential length/clearance fields.
- **MINOR**: Chainage discrepancy 10–25 m; small dimension/quantity variations above tolerance; missing secondary document categories.
- **ADVISORY**: Submission completeness observations (e.g., optional estimate document not yet uploaded).

## 4. Security Controls
- Allowlisted file extensions (`.pdf`, `.docx`, `.xlsx`, `.xls`, `.csv`, `.png`, `.jpg`, `.jpeg`, `.txt`).
- Upload size limit (`MAX_UPLOAD_SIZE_MB`, default 50 MB) and empty-file rejection.
- Filename sanitization and canonical path-traversal checks in `utils/file_utils.py`.
- Segregated upload storage outside Python executable directories.
- JWT token authentication (`PyJWT`) and environment-isolated secrets (`.env`).

## 5. Performance & Evaluation Methodology
- Processing latency (`processing_time_ms`), document counts, and page counts are measured directly per run.
- Ground-truth precision/recall metrics are intentionally not fabricated; when no labeled evaluation dataset is configured, the system reports `"Evaluation dataset not yet configured."`
