# Known Limitations — DPR Intelligence

1. **OCR Engine Dependencies**:
   - Scanned PDFs and raster images (`.png`, `.jpg`, `.jpeg`) use **Tesseract OCR** when installed (`tesseract` on `PATH` or `TESSERACT_CMD` in `.env`), and automatically fall back to **RapidOCR ONNX** (`rapidocr-onnxruntime`) when Tesseract is absent.
   - If neither engine is installed, image-only pages are explicitly flagged `ocr_unavailable` and excluded from false "passed" validations.

2. **Engineering Drawing / CAD Interpretation**:
   - Native `.dwg` / `.dxf` CAD geometry is **not** parsed. Vector drawing PDFs extract selectable text/tables cleanly, while rasterized/scanned drawings rely on OCR and are tagged `Experimental — Requires Manual Engineering Verification`.

3. **Unsupported / Blocked File Types**:
   - Password-protected/encrypted PDFs and Office workbooks, executable binaries, `.dwg`, `.dxf`, and `.zip` archives are rejected at upload via magic-byte and container validation.

4. **Technical Standards & Reference Coverage**:
   - Validation never invents IRC, MoRTH, or NHAI circular clauses. Standards verification covers configured consistency rules and uploaded authorized reference documents in the Reference Library (`"Reference requirement unavailable — expert verification required."` otherwise).

5. **RAG Retrieval Architecture**:
   - Local retrieval uses deterministic smooth TF-IDF cosine similarity over authorized reference chunks. Dense vector search (`pgvector` / Qdrant) for large multi-thousand-page reference corpora remains future scope.

6. **Ground-Truth Evaluation Dataset**:
   - The `/api/projects/{id}/evaluate` endpoint computes exact Precision, Recall, F1, and cross-document match rate whenever a labelled ground-truth dataset is supplied; otherwise, the platform reports `"Evaluation dataset not yet configured."` rather than fabricating metrics.

7. **Scalability & Multi-Thousand-Page DPRs**:
   - Multi-document performance was measured up to `182` pages and `2,000` spreadsheet rows (`15.6 s`, `56.24 MB` peak traced Python memory). Multi-thousand-page production workloads require PostgreSQL + Redis + Celery worker scaling (`docker-compose.yml`).
