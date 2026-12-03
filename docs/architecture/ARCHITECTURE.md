# Architecture — DPR Intelligence

## High-Level System Architecture

```mermaid
flowchart LR
    U["NHAI Appraisal Officer"] --> FE["React + TypeScript Dashboard (Vite / Tailwind / Recharts)"]
    FE -->|REST API + JWT Bearer| API["FastAPI Backend (/api/*)"]
    API --> AUTH["JWT Auth, Token Revocation, Rate Limiter & File Signature Guard"]
    API --> QUEUE{"REDIS_URL Configured?"}
    QUEUE -->|Yes| CELERY["Celery Worker + Redis Broker"]
    QUEUE -->|No| BG["FastAPI BackgroundTasks Fallback"]
    API --> VAL["7-Module Validation Orchestrator"]
    API --> REP["Report Engine (ReportLab PDF / CSV / JSON)"]

    CELERY --> PARSE["Parsers: PyMuPDF, pdfplumber, python-docx, openpyxl, xlrd, OCR"]
    BG --> PARSE
    PARSE --> EXT["Structured Entity Extractor"]
    EXT --> DB[(SQLAlchemy DB: SQLite / PostgreSQL)]

    VAL --> ENG["Engines: Consistency, Quantity/BOQ, Completeness, Technical Params"]
    VAL --> RAG["Authorized Reference Library (TF-IDF Chunk Retrieval)"]
    VAL --> AI["Grounded Explanation Layer (Deterministic / Optional LLM)"]
    ENG --> DB
    RAG --> DB
```

## Validation & Evidence Traceability Data Flow

```mermaid
flowchart TD
    D1["DPR Report (PDF/DOCX)"] --> P["Page, Table & OCR Parser"]
    D2["Technical Schedule (PDF/XLSX/XLS)"] --> P
    D3["GAD / Drawings (PDF/PNG/JPG)"] --> P
    D4["BOQ & Cost Estimate (XLSX/XLS/CSV)"] --> P

    P --> E["ExtractedEntity Store (subject_key, normalized_value, page, table_ref)"]
    E --> C1["Chainage, Dimension, Span & Drawing Consistency Engine"]
    E --> C2["BOQ vs Cost Quantity, Rate & Total Engine"]
    E --> C3["Completeness & Missing Field Engine"]
    E --> C4["Technical Parameter Engine"]

    C1 --> F["Finding + Configurable Severity Rules (CRITICAL/MAJOR/MINOR/ADVISORY)"]
    C2 --> F
    C3 --> F
    C4 --> F

    REF["Uploaded Authorized Reference Docs"] --> RAG["Grounded Citation Retrieval"]
    RAG --> F
    F --> EV["Evidence Records (Source A + Source B Snippets + Page Numbers)"]
    EV --> HITL["Expert Review Dashboard (Accept / Reject / Resolve / Audit Trail)"]
    HITL --> OUT["NHAI DPR Review Report (PDF / CSV / JSON)"]
```
