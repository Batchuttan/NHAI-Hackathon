import io
import os
import tempfile
from pathlib import Path
from unittest.mock import patch

import openpyxl
import pytest
import xlwt
from docx import Document as DocxDoc
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

_tmp_dir = tempfile.mkdtemp(prefix="dpr_test_suite_")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_tmp_dir) / 'test.db'}"
os.environ["STORAGE_DIR"] = str(Path(_tmp_dir) / "storage")

from app.db.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def auth_headers(client: TestClient):
    res = client.post("/api/auth/demo-login")
    assert res.status_code == 200
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _make_pdf_bytes(text_lines: list[str]) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = 780
    for ln in text_lines:
        c.drawString(50, y, ln)
        y -= 18
    c.showPage()
    c.save()
    return buf.getvalue()


def _make_docx_bytes() -> bytes:
    doc = DocxDoc()
    doc.add_heading("Investigation Report (Geotechnical)", level=1)
    doc.add_paragraph("Project Highway: NH-44 | Design Subgrade CBR: 8 % | SBC: 220 kPa.")
    tbl = doc.add_table(rows=2, cols=3)
    tbl.rows[0].cells[0].text = "Structure ID"
    tbl.rows[0].cells[1].text = "Chainage"
    tbl.rows[0].cells[2].text = "Length"
    tbl.rows[1].cells[0].text = "B-12"
    tbl.rows[1].cells[1].text = "45+200"
    tbl.rows[1].cells[2].text = "120 m"
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _make_xls_bytes() -> bytes:
    wb = xlwt.Workbook()
    ws = wb.add_sheet("BOQ_Legacy_XLS")
    headers = ["Item No", "Description", "Unit", "Quantity", "Rate (INR)", "Amount (INR)"]
    for idx, h in enumerate(headers):
        ws.write(0, idx, h)
    row = ["4.02", "RCC M35 Superstructure Concrete", "m3", 1250, 8200, 10250000]
    for idx, val in enumerate(row):
        ws.write(1, idx, val)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _make_xlsx_bytes() -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "Estimate_Merged"
    ws.append(["Item No", "Description", "Unit", "Quantity", "Rate (INR)", "Total Amount (INR)"])
    ws.append(["4.02", "RCC M35 Superstructure Concrete", "m3", 1350, 8200, 11070000])
    ws.merge_cells("A3:B3")
    ws["A3"] = "Grand Total"
    ws["F3"] = 11070000
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _make_png_bytes() -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (400, 200), color=(240, 244, 248))
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_health_and_auth_enforcement(client: TestClient):
    h = client.get("/api/health")
    assert h.status_code == 200
    assert h.json()["database_connected"] is True

    # Protected routes reject unauthenticated requests
    assert client.get("/api/projects").status_code == 401
    assert client.get("/api/projects", headers={"Authorization": "Bearer invalid.jwt"}).status_code == 401

    # Register user, verify login, verify logout revokes token, and cross-user isolation (403)
    reg = client.post(
        "/api/auth/register",
        json={"email": "other@nhai.test", "full_name": "Other Reviewer", "password": "Password123!"},
    )
    assert reg.status_code == 201
    other_tok = reg.json()["access_token"]
    other_hdr = {"Authorization": f"Bearer {other_tok}"}

    p = client.post("/api/projects", json={"name": "Private Project", "highway_number": "NH-9"}, headers=other_hdr).json()
    demo_tok = client.post("/api/auth/demo-login").json()["access_token"]
    demo_hdr = {"Authorization": f"Bearer {demo_tok}"}
    assert client.get(f"/api/projects/{p['id']}", headers=demo_hdr).status_code == 403

    # Logout revokes token
    assert client.post("/api/auth/logout", headers=other_hdr).status_code == 200
    assert client.get("/api/auth/me", headers=other_hdr).status_code == 401


def test_synthetic_demo_end_to_end_pipeline(client: TestClient, auth_headers: dict):
    res = client.post("/api/projects/demo/seed", headers=auth_headers)
    assert res.status_code == 201
    proj = res.json()
    pid = proj["id"]
    assert proj["is_synthetic_demo"] is True
    assert proj["counts"]["total_documents"] == 5
    assert proj["counts"]["processed_documents"] == 5

    findings = client.get(f"/api/projects/{pid}/findings", headers=auth_headers).json()
    categories = {f["category"] for f in findings}
    assert "Chainage mismatch" in categories
    assert "Quantity mismatch" in categories
    assert "Cost/BOQ inconsistency" in categories
    assert "Technical parameter issue" in categories
    assert "Missing information" in categories
    assert any("Drawing" in c or "Dimension" in c for c in categories)

    for f in findings:
        assert f["ai_notice"] == "AI-generated finding — requires expert review."
        assert len(f["evidences"]) >= 1
        assert f["applicable_requirement"] == "Reference requirement unavailable — expert verification required."

    # Configurable validation rule update & rerun
    upd = client.patch(
        "/api/validation-rules/RULE-SCH-001",
        json={"tolerance_value": 15.0},
        headers=auth_headers,
    )
    assert upd.status_code == 200
    assert upd.json()["tolerance_value"] == 15.0

    # Review workflow & audit trail
    fid = findings[0]["id"]
    r1 = client.post(
        f"/api/findings/{fid}/review",
        json={"action_type": "mark_reviewed", "reviewer_name": "Officer A", "comment": "Checking alignment."},
        headers=auth_headers,
    )
    assert r1.status_code == 200 and r1.json()["status"] == "Under Review"
    r2 = client.post(
        f"/api/findings/{fid}/review",
        json={"action_type": "accept", "reviewer_name": "Principal Expert B", "comment": "Verified mismatch."},
        headers=auth_headers,
    )
    assert r2.status_code == 200 and r2.json()["status"] == "Accepted"
    assert len(r2.json()["review_actions"]) == 2

    # Reports JSON / CSV / PDF include reviewer comments
    rep_json = client.get(f"/api/projects/{pid}/report?format=json", headers=auth_headers).json()
    assert rep_json["report_title"] == "NHAI DPR REVIEW REPORT"
    assert len(rep_json["detailed_findings"][0]["reviewer_comments"]) == 2

    rep_csv = client.get(f"/api/projects/{pid}/report?format=csv", headers=auth_headers)
    assert rep_csv.status_code == 200 and "Reviewer Comments" in rep_csv.text

    rep_pdf = client.get(f"/api/projects/{pid}/report?format=pdf", headers=auth_headers)
    assert rep_pdf.status_code == 200 and rep_pdf.content.startswith(b"%PDF")


def test_multiformat_xls_docx_xlsx_csv_and_upload_security(client: TestClient, auth_headers: dict):
    p = client.post("/api/projects", json={"name": "MultiFormat Security Test", "highway_number": "NH-27"}, headers=auth_headers).json()
    pid = p["id"]

    # Reject disallowed extension, spoofed PDF magic bytes, empty file, and corrupted xlsx
    assert client.post(
        f"/api/projects/{pid}/documents",
        files=[("files", ("bad.exe", b"MZ...", "application/octet-stream"))],
        headers=auth_headers,
    ).status_code == 400

    assert client.post(
        f"/api/projects/{pid}/documents",
        files=[("files", ("spoofed.pdf", b"NOT_A_PDF_HEADER", "application/pdf"))],
        headers=auth_headers,
    ).status_code == 400

    assert client.post(
        f"/api/projects/{pid}/documents",
        files=[("files", ("empty.txt", b"", "text/plain"))],
        headers=auth_headers,
    ).status_code == 400

    # Upload real .xls (xlwt -> xlrd), .xlsx (openpyxl), .docx, .csv, and .pdf
    xls_bytes = _make_xls_bytes()
    up_xls = client.post(
        f"/api/projects/{pid}/documents",
        files=[("files", ("BOQ_Legacy.xls", xls_bytes, "application/vnd.ms-excel"))],
        data={"doc_type": "BOQ", "process_immediately": "true", "sync_mode": "true"},
        headers=auth_headers,
    )
    assert up_xls.status_code == 201
    assert up_xls.json()[0]["processing_status"] == "completed"
    assert up_xls.json()[0]["tables_detected"] == 1

    # Duplicate SHA-256 upload rejected with 409 Conflict
    dup = client.post(
        f"/api/projects/{pid}/documents",
        files=[("files", ("BOQ_Duplicate.xls", xls_bytes, "application/vnd.ms-excel"))],
        headers=auth_headers,
    )
    assert dup.status_code == 409

    # Upload .xlsx, .docx, .csv, .pdf
    up_others = client.post(
        f"/api/projects/{pid}/documents",
        files=[
            ("files", ("Cost_Estimate.xlsx", _make_xlsx_bytes(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")),
            ("files", ("Geo_Investigation.docx", _make_docx_bytes(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")),
            ("files", ("Survey.csv", b"Structure ID,Chainage,Length\nB-12,45+200,120 m\n", "text/csv")),
            ("files", ("DPR_Report.pdf", _make_pdf_bytes(["NH-27 Detailed Project Report", "Bridge B-12 at Chainage 45+200 Length 120 m CBR: 10 %"]), "application/pdf")),
        ],
        data={"doc_type": "Auto", "process_immediately": "true", "sync_mode": "true"},
        headers=auth_headers,
    )
    assert up_others.status_code == 201
    assert all(d["processing_status"] == "completed" for d in up_others.json())

    # Validate across XLS BOQ vs XLSX Estimate & DOCX Investigation vs PDF DPR
    val = client.post(f"/api/projects/{pid}/validate", json={"module_name": "Full Validation"}, headers=auth_headers)
    assert val.status_code == 200
    findings = client.get(f"/api/projects/{pid}/findings", headers=auth_headers).json()
    titles = " | ".join(f["title"] for f in findings)
    assert "4.02" in titles  # XLS BOQ 1250 vs XLSX Estimate 1350!

    # Jobs & file preview endpoint
    jobs = client.get(f"/api/projects/{pid}/jobs", headers=auth_headers).json()
    assert len(jobs) >= 5
    doc_id = up_xls.json()[0]["id"]
    preview = client.get(f"/api/documents/{doc_id}/file", headers=auth_headers)
    assert preview.status_code == 200


def test_image_and_mocked_ocr_pipeline(client: TestClient, auth_headers: dict):
    p = client.post("/api/projects", json={"name": "OCR Pipeline Test", "highway_number": "NH-8"}, headers=auth_headers).json()
    pid = p["id"]
    png_bytes = _make_png_bytes()

    # Simulate all OCR engines absent: graceful ocr_unavailable status
    with patch("app.services.document_service.is_ocr_available", return_value=False), patch(
        "app.services.ocr_service.get_ocr_status",
        return_value={"available": False, "engine": None, "executable": None, "reason": "simulated disabled"},
    ):
        up1 = client.post(
            f"/api/projects/{pid}/documents",
            files=[("files", ("GAD_Scan_NoOCR.png", png_bytes, "image/png"))],
            data={"doc_type": "GAD", "process_immediately": "true", "sync_mode": "true"},
            headers=auth_headers,
        )
    assert up1.status_code == 201
    doc1 = up1.json()[0]
    assert doc1["processing_status"] == "completed"
    assert doc1["extracted_text_status"] == "ocr_unavailable"

    # With mocked OCR returning drawing text: verifies OCR extraction & experimental tagging
    with patch("app.services.document_service.is_ocr_available", return_value=True), patch(
        "app.services.document_service.ocr_image_bytes",
        return_value=("Drawing No: GAD-BR-12 Rev A Bridge B-12 Chainage 45+200 Bridge Length 125 m", 0.89, "ocr"),
    ):
        png2 = _make_png_bytes() + b"\x00"  # distinct hash
        up2 = client.post(
            f"/api/projects/{pid}/documents",
            files=[("files", ("GAD_Scan_WithOCR.png", png2, "image/png"))],
            data={"doc_type": "GAD", "process_immediately": "true", "sync_mode": "true"},
            headers=auth_headers,
        )
        assert up2.status_code == 201
        doc2 = up2.json()[0]
        assert doc2["ocr_pages_count"] == 1
        assert doc2["extracted_text_status"] == "completed"
        ents = client.get(f"/api/documents/{doc2['id']}/entities", headers=auth_headers).json()
        assert any(e["entity_type"] == "dimension" and e["raw_value"] == "125 m" for e in ents)


def test_reference_library_authorization_and_rag(client: TestClient, auth_headers: dict):
    ref_content = (
        b"Section 2.4 Vertical Clearance\n"
        b"Clause 2.4.1: Minimum vertical clearance for Vehicular Underpass (VUP) shall be 5.5 m.\n"
        b"Clause 3.1.2: Bridge chainage and overall length must match across GAD and Schedule-B.\n"
    )
    up = client.post(
        "/api/references",
        files=[("file", ("Sample_Design_Ref.txt", ref_content, "text/plain"))],
        data={
            "title": "Sample Authorized Engineering Reference",
            "issuing_organization": "Sample Standards Body",
            "document_code": "REF-DEMO-01",
            "version_date": "2025",
            "is_authorized": "true",
        },
        headers=auth_headers,
    )
    assert up.status_code == 201
    ref_id = up.json()["id"]

    # Duplicate reference SHA-256 rejected
    dup = client.post(
        "/api/references",
        files=[("file", ("Dup_Ref.txt", ref_content, "text/plain"))],
        data={"title": "Dup", "document_code": "REF-DUP"},
        headers=auth_headers,
    )
    assert dup.status_code == 409

    # Search works when authorized
    assert len(client.get("/api/references/search?q=chainage+bridge+schedule", headers=auth_headers).json()) >= 1

    # Unauthorized references are filtered out
    client.put(f"/api/references/{ref_id}", data={"is_authorized": "false"}, headers=auth_headers)
    assert len(client.get("/api/references/search?q=chainage+bridge+schedule", headers=auth_headers).json()) == 0


def test_real_nonmocked_scanned_pdf_and_drawing_ocr(client: TestClient, auth_headers: dict):
    """Verify actual non-mocked OCR extraction on a scanned/rotated PDF and PNG drawing image."""
    def render_img(lines: list[str], rotate_deg: int = 0) -> bytes:
        im = Image.new("RGB", (820, 260), (255, 255, 255))
        drw = ImageDraw.Draw(im)
        try:
            fnt = ImageFont.truetype("arial.ttf", 26)
        except Exception:
            fnt = ImageFont.load_default()
        y = 30
        for ln in lines:
            drw.text((25, y), ln, fill=(10, 10, 10), font=fnt)
            y += 48
        if rotate_deg:
            im = im.rotate(rotate_deg, expand=True)
        b = io.BytesIO()
        im.save(b, format="PNG")
        return b.getvalue()

    img1 = render_img(["GAD-BR-77", "Bridge B-77 Chainage 77+200", "Bridge Length: 88 m"])
    img2 = render_img(["Structure MNB-12 Chainage 81+500", "Total Length: 22 m"], rotate_deg=90)
    pdf_buf = io.BytesIO()
    c = canvas.Canvas(pdf_buf, pagesize=A4)
    c.drawImage(ImageReader(io.BytesIO(img1)), 40, 500, width=500, height=160)
    c.showPage()
    c.drawImage(ImageReader(io.BytesIO(img2)), 150, 200, width=200, height=500)
    c.showPage()
    c.save()

    p = client.post("/api/projects", json={"name": "Real OCR Test", "highway_number": "NH-77"}, headers=auth_headers).json()
    pid = p["id"]

    up = client.post(
        f"/api/projects/{pid}/documents",
        files=[("files", ("Scanned_GAD_Real.pdf", pdf_buf.getvalue(), "application/pdf"))],
        data={"doc_type": "GAD", "sync_mode": "true"},
        headers=auth_headers,
    )
    assert up.status_code == 201
    doc = up.json()[0]
    assert doc["ocr_pages_count"] == 2
    assert doc["extracted_text_status"] == "completed"
    ents = client.get(f"/api/documents/{doc['id']}/entities", headers=auth_headers).json()
    assert any(e["entity_type"] == "chainage" and "77+200" in e["raw_value"] for e in ents)
    assert any(e["entity_type"] == "dimension" and "88" in e["raw_value"] for e in ents)
