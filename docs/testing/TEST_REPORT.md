# Test & Verification Report — DPR Intelligence

**Verification Date:** 2026-12-03  
**Environment:** Windows 11, Python 3.13.4, Node.js v24.21.0, Redis 8.10.3 (`127.0.0.1:6379`), Celery 5.7.0, RapidOCR ONNX (`rapidocr-onnxruntime 1.2.3`), SQLite local DB  

---

## 1. Automated Backend Integration & Accuracy Tests (`pytest -v`)

Executed via `backend\.venv\Scripts\python.exe -m pytest -v`: **9 passed**.

| Test Name | Expected Result | Actual Result | Status |
|---|---|---|---|
| `test_health_and_auth_enforcement` | `/api/health` healthy; protected routes reject missing/invalid/revoked JWT (`401`); cross-user project access rejected (`403`) | All assertions passed; logout revokes token via `revoked_tokens` | **PASS** |
| `test_synthetic_demo_end_to_end_pipeline` | Synthetic demo parses 5 files, runs 7 validation engines, updates rule tolerance (`PATCH`), preserves audit trail, exports JSON/CSV/PDF with reviewer comments | 5/5 docs processed, 10 findings generated with evidence & AI notice, PDF/CSV/JSON exported | **PASS** |
| `test_multiformat_xls_docx_xlsx_csv_and_upload_security` | Rejects `.exe`, spoofed `.pdf` magic bytes, empty files, duplicate SHA-256 (`409`); parses `.xls` (`xlrd`), `.xlsx` merged cells, `.docx`, `.csv`, `.pdf`; serves authenticated file preview | All security rejections (`400`/`409`) and multi-format extractions passed; BOQ `4.02` mismatch (`1250` vs `1350`) detected | **PASS** |
| `test_image_and_mocked_ocr_pipeline` | Simulated `ocr_unavailable` records honest status; mocked OCR extracts drawing text & entities | Both assertions passed | **PASS** |
| `test_reference_library_authorization_and_rag` | Duplicate reference SHA-256 rejected (`409`); authorized references match TF-IDF search; unauthorized references filtered out | All assertions passed | **PASS** |
| `test_real_nonmocked_scanned_pdf_and_drawing_ocr` | Real non-mocked OCR extracts text from 2-page scanned/image-only PDF (low-res page 1 + 90°-rotated page 2) | Extracted `GAD-BR-77`, `B-77`, `77+200`, `88 m` and rotated page `MNB-12`, `81+500`, `22 m` (`ocr_pages_count=2`) | **PASS** |
| `test_expired_jwt_and_cross_user_file_isolation` | Expired JWT returns `401`; User B receives `403` on User A's project, `/documents/{id}/file`, findings, and PDF report | All `401` and `403` assertions passed | **PASS** |
| `test_matching_documents_and_unit_conversion_zero_false_positives` | Clean matching DPR/Schedule/GAD/BOQ/Estimate with `120 m` vs `120000 mm` and `9 m` chainage delta (`<= 10 m` tolerance) yields `0` findings | `failed_checks == 0`, `len(findings) == 0` | **PASS** |
| `test_cost_estimate_no_duplicate_grand_total_and_evaluation_workflow` | Itemized cost variance suppresses redundant Grand Total finding; authorized reference links clause; ground-truth evaluation computes Precision/Recall/F1 | `grand_total_findings == 0`, `NHAI-REF-2026` cited, `entity_recall=1.0`, `finding_recall=1.0`, `cross_doc_match_accuracy=1.0` | **PASS** |

---

## 2. Live Runtime Verifications (Redis, Celery, OCR, & Proxy E2E)

| Verification | Execution Details | Observed Result | Status |
|---|---|---|---|
| **Live Celery + Redis Document & Validation Tasks** | Started `redis-server.exe` v8.10.3 on `127.0.0.1:6379` + Celery 5.7.0 worker (`--pool=solo`) + FastAPI `uvicorn` with `REDIS_URL=redis://127.0.0.1:6379/0`; uploaded 2 PDFs (`sync_mode=false`), ran validation (`async_mode=true`), and retried job via `/api/jobs/{id}/retry?sync=false` | `async_mode=celery_redis`; Celery received & completed `dpr.process_document` (`100%`), `dpr.run_validation` (`Completed Full Validation (12 checks)`), and retry task (`f074380f...`) | **PASS** |
| **Live Real OCR on Scanned/Rotated PDF & PNG** | Uploaded 2-page image-only PDF (800×260 low-res page 1, 90°-rotated page 2) + PNG drawing through Celery + Redis | Page 1 `method=ocr conf=0.879` (`GAD-BR-55`, `55+100`, `95 m`); Page 2 rotated `method=ocr conf=0.898` (`MNB-09`, `62+400`, `30 m`) | **PASS** |
| **Frontend Static & Bundle Checks** | `cd frontend && npm run lint && npm run build` | `tsc --noEmit` 0 errors; Vite built `dist/` in `5.97s` | **PASS** |
| **Python Static Type Analysis** | `npx --yes pyright` | `0 errors, 0 warnings, 0 informations` | **PASS** |
| **Live Authenticated Proxy E2E** | Verified via Vite proxy (`http://127.0.0.1:5173`) against FastAPI (`127.0.0.1:8000`) | Unauth `401`, `/api/health` `200`, `/docs` `200`, synthetic demo seed, validation, accept finding, PDF (`9,026 B`) & CSV export | **PASS** |

---

## 3. Multi-Document Scale Benchmark (`scripts/benchmark_pipeline.py`)

Measured across 4 synthetic files (`120`-page DPR PDF + `60`-page Schedule PDF + `1,000`-row BOQ XLSX + `1,000`-row Estimate XLSX = `182` pages/sheets, `2,000` spreadsheet rows):
- **Parse & Entity Extraction Time:** `12,753.5 ms`
- **Full Validation Time (`3,372` checks, `100` failed):** `2,872.7 ms`
- **Total End-to-End Pipeline Time:** `15,626.1 ms`
- **Peak Traced Python Memory (`tracemalloc`):** `56.24 MB`

---

## 4. Blocked by Environment (Not Executed on This Host)

| Item | Reason Blocked | Status |
|---|---|---|
| **Docker Compose Runtime (`postgres`, `redis`, `backend`, `frontend`, `worker`)** | Docker is not installed and WSL 2 / Virtual Machine Platform is unavailable on host (`HCS_E_HYPERV_NOT_INSTALLED`) | **BLOCKED BY ENVIRONMENT** |
| **Native Tesseract Binary Installer (`UB-Mannheim.TesseractOCR`)** | Installer requires Windows UAC administrator elevation (`ApplicationFailedException: The request is not supported` in non-elevated shell); real OCR was verified using `rapidocr-onnxruntime` ONNX instead | **BLOCKED BY ENVIRONMENT** |
| **Headless Chrome UI Click-Through** | Chrome remote debugging port (`DevToolsActivePort`) not enabled on host; frontend verified via `tsc`, `vite build`, and live Vite HTTP proxy E2E | **NOT TESTED (UI)** |
