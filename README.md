# DPR Intelligence

**AI-Assisted Detailed Project Report (DPR) Review & Validation Platform for National Highway Projects**

Built for the **NHAI Innovation Hackathon 8.0** problem statement:
> *"To identify innovative, AI-enabled solutions for automating checks involved in the review and validation of Detailed Project Reports (DPRs) for National Highway projects."*

---

## Problem

National Highway DPR submissions span thousands of pages across DPR narrative volumes, technical schedules, General Arrangement Drawings (GADs), alignment drawings, Bills of Quantities (BOQs), cost estimates, survey reports, and geotechnical investigations. Today, reviewing these submissions for cross-document consistency, schedule accuracy, dimensional integrity, and completeness is largely manual—creating review bottlenecks and increasing the risk of missed chainage, quantity, or structural discrepancies prior to appraisal.

## Solution

**DPR Intelligence** is a working full-stack engineering document-intelligence prototype designed to assist—not replace—NHAI Principal/Domain Experts and Appraisal Committees. Instead of a generic "upload PDF and ask a chatbot" wrapper, the platform executes a deterministic + grounded-AI validation pipeline:

1. **Ingest & Classify** multi-format DPR packages (`PDF`, `DOCX`, `XLSX/XLS`, `CSV`, `PNG/JPG`, `TXT`).
2. **Parse & Extract** page text, structured tables, OCR fallback (when Tesseract is available), and engineering entities (chainages, structure IDs, dimensions, BOQ quantities, costs, drawing references, technical parameters).
3. **Cross-Document Comparison & Validation** using deterministic rule engines across DPR reports, technical schedules, GADs/drawings, BOQs, and cost estimates.
4. **Grounded RAG & Explainability** linking discrepancies to exact source documents, page numbers, table rows, and authorized reference documents (only when uploaded—never fabricating IRC/MoRTH clauses).
5. **Human-in-the-Loop Appraisal** allowing NHAI reviewers to accept, reject, resolve, annotate, and export audit-ready PDF/CSV/JSON review reports.

## Key Features

- **Automated Multi-Format Parsing**: PyMuPDF + `pdfplumber` (PDF text & multi-page tables), `python-docx` (Word), `openpyxl` (`.xlsx` with merged-cell forward-fill), `xlrd` (legacy `.xls`), CSV, and optional Tesseract OCR with orientation preprocessing for scanned drawings/images.
- **Structured Engineering Entity Extraction**: Normalizes chainages (`45+200` → `45200 m`), structure IDs (`B-12`, `MNB-04`, `ROB-02`, `VUP-01`), dimensions (`m`, `mm`, `km`), quantities (`m3`, `sqm`, `MT`), costs (`INR`), and design parameters (`kmph`, `%`, `mm`).
- **7 Validation Modules**:
  1. Technical Schedule Validation
  2. Cross-Document Consistency
  3. Completeness Check
  4. Quantity/BOQ Check
  5. Technical Parameter Validation
  6. Drawing/Report Consistency
  7. Cost Estimate Consistency
- **Strict Explainability & Evidence Tracing**: Every finding answers **WHAT, WHERE, VALUE, EXPECTED/COMPARISON, WHY, REFERENCE, ACTION, CONFIDENCE, and REVIEW STATUS**.
- **Anti-Hallucination Guardrails**: Every AI observation carries `"AI-generated finding — requires expert review."` and returns `"Reference requirement unavailable — expert verification required."` unless verified against an uploaded authorized reference document.
- **Audit-Ready Reporting**: Export `NHAI DPR REVIEW REPORT` in **PDF**, **CSV**, or **JSON**.

## Architecture

```
User Browser (React + TypeScript + Vite + Tailwind + Recharts)
        │  REST / JSON / Multipart Upload
        ▼
FastAPI Backend (/api/*)
  ├── Auth & JWT (PyJWT + PBKDF2)
  ├── Document Worker (BackgroundTasks / Celery+Redis ready)
  │     ├── Document Parser (PyMuPDF, pdfplumber, python-docx, openpyxl, OCR)
  │     └── Entity Extractor (Chainages, Structures, Dimensions, BOQ, Costs)
  ├── Validation Orchestrator
  │     ├── Consistency Engine (Chainage, Dimension, Cross-Presence)
  │     ├── Quantity & Cost Engine (BOQ vs Estimate)
  │     ├── Completeness Engine (Missing docs & schedule fields)
  │     ├── Technical Parameter Engine
  │     └── Grounded RAG Reference Library (TF-IDF over authorized uploads)
  └── Report Generator (ReportLab PDF, CSV, JSON)
        │
        ▼
SQLAlchemy ORM (SQLite local dev / PostgreSQL production) + Local File Storage
```

See [docs/architecture/ARCHITECTURE.md](docs/architecture/ARCHITECTURE.md) for detailed Mermaid diagrams.

## Technology Stack

- **Frontend**: React 18, TypeScript (strict), Vite, Tailwind CSS, Lucide React, Recharts, React Router, TanStack Query, React Hook Form.
- **Backend**: Python 3.13, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, PyMuPDF, pdfplumber, python-docx, openpyxl, ReportLab, PyJWT, pytest.
- **Database / Async**: SQLite (local MVP) / PostgreSQL 16 + Redis 7 (Docker / production).

## Project Structure

```
nhai-dpr-intelligence/
├── frontend/                  # React + TypeScript enterprise dashboard
├── backend/
│   ├── app/
│   │   ├── api/routes/        # FastAPI REST endpoints
│   │   ├── models/            # SQLAlchemy ORM models
│   │   ├── schemas/           # Pydantic request/response schemas
│   │   ├── services/          # Parsing, extraction, RAG, AI, report, demo services
│   │   ├── engines/           # Deterministic validation & comparison engines
│   │   ├── workers/           # Async document processing worker
│   │   ├── db/                # Database engine & session management
│   │   └── utils/             # Security, file sanitization, logging
│   ├── alembic/               # Database migration configuration
│   ├── tests/                 # Pytest API & pipeline integration tests
│   ├── requirements.txt
│   └── Dockerfile
├── docs/
│   ├── concept-note/          # Official hackathon Concept Note
│   ├── architecture/          # System & data-flow architecture diagrams
│   ├── technical-documentation/
│   └── sample-outputs/        # Sample JSON report output (synthetic demo)
├── scripts/                   # Standalone synthetic DPR generator
├── data/                      # Local sample data instructions (gitignored files)
├── docker-compose.yml
├── .env.example
└── README.md
```

## Installation

### Prerequisites
- Python 3.11+ (tested on Python 3.13.4)
- Node.js 20+ & npm
- Optional: Tesseract OCR (for scanned image/PDF OCR) and Docker Desktop

### Backend Setup
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux/macOS:
# source .venv/bin/activate
pip install -r requirements.txt
```

### Frontend Setup
```bash
cd frontend
npm install
```

## Environment Variables

Copy `.env.example` to `.env` in the repository root (or `backend/.env`):
- `SECRET_KEY`: JWT signing secret
- `DATABASE_URL`: Defaults to `sqlite:///./dpr_intelligence.db` (set PostgreSQL URL for production)
- `STORAGE_DIR`: Local upload directory outside executable paths (`./storage`)
- `MAX_UPLOAD_SIZE_MB`: Upload size cap (default `50`)
- `LLM_PROVIDER`: `none` (default deterministic grounded mode), `openai`, or `gemini`
- `OPENAI_API_KEY` / `GEMINI_API_KEY`: Optional server-side keys (never exposed to frontend)

## Running Locally

Start the FastAPI backend:
```bash
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

In a second terminal, start the React frontend:
```bash
cd frontend
npm run dev
```

Open `http://localhost:5173` in your browser. OpenAPI/Swagger docs are available at `http://localhost:8000/docs`.

## Running with Docker

```bash
docker compose up --build
```
- Frontend: `http://localhost:5173`
- Backend API & Swagger: `http://localhost:8000/docs`
- PostgreSQL: `localhost:5432`, Redis: `localhost:6379`

## Using Sample Data

- **Official NHAI Sample Data**: Authorized hackathon participants can place downloaded NHAI sample files in `data/nhai_sample/` (gitignored) and upload them via **New DPR Review**. Official NHAI files are **not** bundled in this repository.
- **Synthetic Demo Data**: Click **"Start Review (Load Demo if Empty)"** on the Welcome screen or **"Load Synthetic Demo Project"** on the Dashboard. This generates 5 clearly watermarked `SYNTHETIC DEMO DATA` documents (DPR Report, Technical Schedule, GAD Drawing PDF, BOQ Excel, Cost Estimate Excel) and runs the full pipeline. You can also generate the files locally with:
  ```bash
  backend\.venv\Scripts\python.exe scripts\generate_synthetic_dpr.py
  ```

## Running Validation

1. Select or create a project in **Projects**.
2. Upload DPR PDFs/Word/Excel/Drawings in **New DPR Review**.
3. Wait for document parsing & entity extraction to reach `completed` (auto-polled).
4. Open **Validation Center** and click **Run Full Validation** (or run any of the 7 individual modules).
5. Inspect findings in **Findings**, trace snippets in **Evidence Viewer**, record expert sign-off, and export reports in **Reports**.

## API Documentation

Interactive OpenAPI documentation is served at `/docs` and `/redoc`. Key endpoints:
- `GET /api/health` — system, DB, OCR, and worker diagnostics
- `POST /api/auth/demo-login`, `POST /api/auth/login`, `GET /api/auth/me`
- `POST /api/projects`, `GET /api/projects`, `POST /api/projects/demo/seed`
- `POST /api/projects/{id}/documents`, `GET /api/projects/{id}/documents`
- `POST /api/documents/{id}/process`, `GET /api/documents/{id}/status`
- `POST /api/projects/{id}/validate`, `GET /api/projects/{id}/validations`
- `GET /api/projects/{id}/findings`, `GET /api/findings/{id}`, `POST /api/findings/{id}/review`
- `GET /api/projects/{id}/report?format=json|csv|pdf`
- `POST /api/references`, `GET /api/references`, `GET /api/references/search`

## Example Findings

From the synthetic demo dataset (explicitly synthetic):
- **F-001 [MAJOR] Chainage mismatch**: Structure `B-12` listed at `45+200` in `Synthetic_DPR_Report.pdf` (p.1) vs `45+350` in `Synthetic_Technical_Schedule.pdf` (p.1) — delta `150.0 m`.
- **F-002 [MAJOR] Drawing/report inconsistency**: Structure `B-12` bridge length `120 m` in DPR Report vs `125 m` in `Synthetic_GAD_Bridge_B12.pdf` — delta `5.00 m`.
- **F-003 [MAJOR] Quantity mismatch**: BOQ Item `4.02` (`1250 m3`) vs Cost Estimate (`1350 m3`) — delta `100.00 m3 (7.4%)`.
- **F-004 [MAJOR] Missing information / Structure inconsistency**: `ROB-02` length marked `-` in Technical Schedule; `S-21` present in Technical Schedule but absent from DPR Report.

## Evaluation Methodology

The platform tracks operational metrics (documents processed, pages processed, average processing latency). Precision, recall, and F1 against ground-truth review annotations are reported only when an annotated evaluation dataset is configured; otherwise the UI explicitly displays `"Evaluation dataset not yet configured."`

## Limitations

- Complex multi-column CAD drawings without embedded vector text rely on OCR (Tesseract), which is optional and labeled experimental when used.
- **Limitations**: See [docs/limitations/LIMITATIONS.md](docs/limitations/LIMITATIONS.md)
- **Test & Benchmark Report**: See [docs/testing/TEST_REPORT.md](docs/testing/TEST_REPORT.md)

## Future Scope

- Celery + Redis distributed worker pool for 1,000+ page multi-volume DPR ingestion
- Vector database (pgvector / Qdrant) for semantic cross-volume retrieval
- CAD/DXF parser & multimodal vision-language drawing dimension verification
- Ground-truth annotation harness for precision/recall benchmarking

## Security

- Strict file extension allowlist, size limit enforcement, filename sanitization, and path-traversal protection
- Uploads stored outside executable code paths
- JWT authentication and PBKDF2-HMAC password hashing
- Secrets and LLM API keys kept exclusively in server-side `.env`

## Hackathon Submission Notes

- All synthetic demo outputs are clearly labeled as synthetic and never presented as official NHAI data.
- Repository stays well under the 25 MB submission limit by excluding `node_modules`, `.venv`, databases, and copyrighted/sample PDFs via `.gitignore`.
