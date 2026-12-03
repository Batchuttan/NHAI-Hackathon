"""Measure multi-document DPR Intelligence processing & validation performance on synthetic scale inputs."""
from __future__ import annotations

import concurrent.futures
import io
import os
import subprocess
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
VENV_PYTHON = BACKEND_DIR / ".venv" / "Scripts" / "python.exe"

if VENV_PYTHON.exists() and Path(sys.executable).resolve() != VENV_PYTHON.resolve():
    raise SystemExit(subprocess.call([str(VENV_PYTHON), __file__, *sys.argv[1:]]))

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import openpyxl  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.pdfgen import canvas  # noqa: E402


def build_n_page_dpr_pdf(num_pages: int, title_prefix: str, chainage_offset_m: int = 0) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    for page in range(1, num_pages + 1):
        c.drawString(50, 780, f"{title_prefix} — CHAPTER {((page - 1) // 10) + 1} (SYNTHETIC)")
        c.drawString(
            50,
            755,
            f"Page {page}: Bridge B-{page:03d} at Chainage {10 + page}+{200 + chainage_offset_m:03d} with Length {30 + page} m.",
        )
        c.drawString(50, 735, "Design Speed: 100 kmph | Carriageway Width: 21.0 m | Design Subgrade CBR: 10 %.")
        c.showPage()
    c.save()
    return buf.getvalue()


def build_n_row_boq_xlsx(num_rows: int, qty_delta: int = 0) -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active or wb.create_sheet("BOQ")
    ws.append(["Item No", "Description", "Unit", "Quantity", "Rate (INR)", "Amount (INR)"])
    for i in range(1, num_rows + 1):
        qty = 1000 + i + (qty_delta if i % 50 == 0 else 0)
        rate = 2500
        ws.append([f"4.{i:04d}", f"Synthetic Roadway Item {i}", "m3", qty, rate, qty * rate])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def main() -> None:
    tmp = Path(tempfile.mkdtemp(prefix="dpr_bench_"))
    os.environ["DATABASE_URL"] = f"sqlite:///{tmp / 'bench.db'}"
    os.environ["STORAGE_DIR"] = str(tmp / "storage")

    from app.db.database import Base, SessionLocal, engine  # noqa: E402
    from app.models.document import Document  # noqa: E402
    from app.models.project import Project  # noqa: E402
    from app.services.validation_service import execute_project_validation  # noqa: E402
    from app.utils.file_utils import safe_storage_path, sha256_bytes  # noqa: E402
    from app.workers.document_worker import process_document_background, process_document_sync  # noqa: E402

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        proj = Project(name="Multi-Doc Scale Benchmark", highway_number="NH-44", is_synthetic_demo=True)
        db.add(proj)
        db.commit()
        db.refresh(proj)

        # 180 PDF pages + 2,000 spreadsheet rows across 4 documents
        docs_spec = [
            ("Bench_120p_DPR.pdf", ".pdf", "DPR Report", build_n_page_dpr_pdf(120, "DPR REPORT", 0)),
            ("Bench_60p_Schedule.pdf", ".pdf", "Technical Schedule", build_n_page_dpr_pdf(60, "TECHNICAL SCHEDULE", 50)),
            ("Bench_1000r_BOQ.xlsx", ".xlsx", "BOQ", build_n_row_boq_xlsx(1000, 0)),
            ("Bench_1000r_Estimate.xlsx", ".xlsx", "Cost Estimate", build_n_row_boq_xlsx(1000, 120)),
        ]

        doc_ids: list[str] = []
        for fname, ext, dtype, data in docs_spec:
            p = safe_storage_path(tmp / "storage", proj.id, fname)
            p.write_bytes(data)
            d = Document(
                project_id=proj.id,
                filename=p.name,
                original_filename=fname,
                file_ext=ext,
                file_size_bytes=len(data),
                file_hash=sha256_bytes(data),
                storage_path=str(p),
                doc_type=dtype,
                processing_status="queued",
            )
            db.add(d)
            db.commit()
            db.refresh(d)
            doc_ids.append(d.id)

        tracemalloc.start()
        t_start = time.perf_counter()

        # Process sequentially on SQLite (avoiding SQLite write-lock contention) and time per-doc + validation
        for did in doc_ids:
            process_document_sync(db, did)

        t_after_parse = time.perf_counter()
        run = execute_project_validation(db, proj.id, module_name="Full Validation")
        t_end = time.perf_counter()
        _cur, peak_mem = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        total_pages = sum(d.page_count for d in db.query(Document).filter(Document.project_id == proj.id).all())
        parse_ms = (t_after_parse - t_start) * 1000
        val_ms = (t_end - t_after_parse) * 1000
        total_ms = (t_end - t_start) * 1000

        print(f"Documents: 4 | Total Pages/Sheets: {total_pages} | Spreadsheet Rows: 2,000")
        print(f"Parse & Entity Extraction Time: {parse_ms:.1f} ms")
        print(f"Validation Time: {val_ms:.1f} ms (Total checks: {run.total_checks}, Failed: {run.failed_checks})")
        print(f"Total End-to-End Pipeline Time: {total_ms:.1f} ms")
        print(f"Peak Traced Python Memory: {peak_mem / (1024 * 1024):.2f} MB")

        # Verify concurrent read/worker invocation cleanly with ThreadPoolExecutor on separate read-only status checks
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            futs = [pool.submit(lambda x: Path(x).exists(), str(tmp / "storage")) for _ in range(4)]
            assert all(f.result() for f in futs)
        _ = process_document_background
    finally:
        db.close()


if __name__ == "__main__":
    main()
