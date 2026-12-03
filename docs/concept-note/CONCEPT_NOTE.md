# Concept Note: DPR Intelligence

## 1. Title
**DPR Intelligence: AI-Assisted Detailed Project Report (DPR) Review & Validation Platform for National Highway Projects**

## 2. Problem Statement
*NHAI Innovation Hackathon 8.0:* "To identify innovative, AI-enabled solutions for automating checks involved in the review and validation of Detailed Project Reports (DPRs) for National Highway projects."

## 3. Existing Challenge
National Highway DPRs typically comprise thousands of pages spanning executive reports, alignment chapters, technical schedules, General Arrangement Drawings (GADs), Bills of Quantities (BOQs), cost estimates, traffic/topographic surveys, and geotechnical investigation reports. Current appraisal relies heavily on manual cross-reading across voluminous PDFs, spreadsheets, and drawings. Manual checks are time-intensive and prone to overlooking cross-document discrepancies such as mismatched bridge chainages, conflicting span/deck dimensions between reports and GADs, unaligned BOQ vs. cost-estimate quantities, or missing schedule fields.

## 4. Proposed Solution
**DPR Intelligence** is an evidence-first, human-in-the-loop engineering review platform. Rather than offering an unconstrained PDF chatbot, it combines deterministic document parsing, structured entity extraction, rule-based cross-document consistency checking, and grounded Retrieval-Augmented Generation (RAG) over authorized technical references to surface explainable, page-referenced review observations for NHAI appraisal officers.

## 5. Objectives
- Automate multi-format DPR ingestion and document classification.
- Extract structured highway engineering entities (chainages, structure IDs, dimensions, BOQ items, costs, design parameters) with page/table/drawing provenance.
- Deterministically cross-check consistency across DPR reports, technical schedules, GADs/drawings, BOQs, and cost estimates.
- Ground technical standard checks strictly in uploaded authorized reference documents without hallucinating IRC/MoRTH clauses.
- Support expert human-in-the-loop review, audit trails, and exportable NHAI appraisal reports.

## 6. System Workflow
Upload DPR Package → Automatic Document Classification → Multi-Format Parsing & OCR Fallback → Structured Entity Extraction → Cross-Document Comparison & Rule Engine → Grounded RAG & AI Explanation → Severity Classification → Human Expert Review Dashboard → Export PDF/CSV/JSON Report.

## 7. Technical Architecture
- **Presentation Tier**: React + TypeScript enterprise dashboard with Document Workspace, Validation Center, Findings Table, Evidence Traceability Viewer, and Report Preview.
- **API & Orchestration Tier**: FastAPI REST service with Pydantic validation, JWT authentication, and background task execution (Celery/Redis-ready).
- **Document Intelligence & Validation Engines**: Modular Python services (`document_service`, `extraction_service`, `consistency_engine`, `quantity_engine`, `completeness_engine`, `technical_validation_engine`, `evidence_service`, `ai_service`).
- **Persistence Tier**: SQLAlchemy ORM supporting SQLite (local MVP) and PostgreSQL (production deployment), plus segregated file storage.

## 8. AI / ML Methodology
AI is applied selectively where it adds genuine value while deterministic algorithms enforce numerical and structural correctness:
- **Deterministic Core**: Regex/table parsers normalize chainages (`Km 45+200` → `45200 m`), lengths (`mm`/`cm`/`m`/`km` → `m`), and BOQ units (`cum`/`m³` → `m3`) for exact mathematical comparison.
- **Grounded RAG**: TF-IDF/cosine similarity retrieves clauses strictly from uploaded authorized reference documents.
- **Optional LLM Reasoning**: When configured via server-side environment variables, LLMs summarize discrepancies strictly from extracted evidence and retrieved reference chunks; when unconfigured, a deterministic grounded synthesizer produces the explanation.

## 9. Document Intelligence Approach
- **PDFs**: PyMuPDF extracts native text and image counts per page; `pdfplumber` extracts structured tables with row/column indexing; Tesseract OCR acts as an optional fallback for scanned pages.
- **Spreadsheets & Word**: `openpyxl` extracts BOQ and Cost Estimate workbooks sheet-by-sheet; `python-docx` extracts narrative sections and embedded Word tables.
- **Drawings/Images**: Extracts embedded metadata and optional OCR text (explicitly tagged as experimental where scanned).

## 10. Validation Methodology
Validation is organized into seven explicit modules: Technical Schedule Validation, Cross-Document Consistency, Completeness Check, Quantity/BOQ Check, Technical Parameter Validation, Drawing/Report Consistency, and Cost Estimate Consistency. Every check logs passed, warning, failed, and N/A counts.

## 11. Cross-Document Consistency Methodology
Entities are grouped by normalized `(entity_type, subject_key, attribute_name)` across all processed documents in a project. Configurable tolerances (e.g., `10 m` for cross-document chainage, `0.1 m` for structural dimensions, `1%` for BOQ quantities) prevent false positives from rounding while flagging material mismatches.

## 12. Explainability
Every finding explicitly answers: **WHAT** was detected, **WHERE** (document, page, section, table/drawing), **VALUE** extracted, **COMPARISON** value, **WHY** it is inconsistent, **REFERENCE** basis, **ACTION** recommended, **CONFIDENCE**, and **REVIEW STATUS**.

## 13. Human-in-the-Loop Workflow
Every automated finding displays `"AI-generated finding — requires expert review."` NHAI Domain Reviewers can mark findings as *Under Review*, *Accepted*, *Rejected*, or *Resolved* with timestamped remarks, creating a complete appraisal audit trail.

## 14. Expected Benefits
- Reduces manual cross-checking effort across multi-thousand-page DPR packages.
- Improves early detection of chainage, structural dimension, and BOQ discrepancies before bidding/award.
- Enhances transparency and auditability of DPR appraisal observations.

## 15. Scalability
The stateless FastAPI backend, PostgreSQL-compatible SQLAlchemy schema, Redis/Celery worker pattern, and modular RAG index allow scaling from a single-node local PoC to multi-worker cloud/on-premise NHAI deployments.

## 16. Feasibility
Built entirely with mature, open-source Python and TypeScript libraries, runnable both natively (`uvicorn` + `vite`) and via `docker compose`, requiring zero external paid API keys for core validation.

## 17. Limitations
- Scanned legacy drawings without embedded vector text depend on OCR accuracy.
- Standards verification is bounded by the authorized reference documents indexed into the Reference Library.
- Precision/recall benchmarking requires an annotated ground-truth DPR evaluation dataset.

## 18. Future Development
- Distributed Celery + Redis worker queues and pgvector semantic search.
- Direct CAD/DXF geometry extraction for plan & profile drawings.
- Ground-truth annotation workflow for continuous accuracy benchmarking.

## 19. Technology Stack
React, TypeScript, Vite, Tailwind CSS, Recharts, TanStack Query, FastAPI, Python, SQLAlchemy, Alembic, PyMuPDF, pdfplumber, python-docx, openpyxl, ReportLab, PostgreSQL, Redis, Docker.
