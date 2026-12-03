import io
import os
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
import openpyxl
import pytest
from fastapi.testclient import TestClient
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

_tmp_dir = tempfile.mkdtemp(prefix="dpr_val_test_")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_tmp_dir) / 'val_test.db'}"
os.environ["STORAGE_DIR"] = str(Path(_tmp_dir) / "storage")

from app.config import get_settings  # noqa: E402
from app.db.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def auth_hdr(client: TestClient):
    tok = client.post("/api/auth/demo-login").json()["access_token"]
    return {"Authorization": f"Bearer {tok}"}


def _pdf_from_lines(lines: list[str]) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = 780
    for ln in lines:
        c.drawString(45, y, ln)
        y -= 18
    c.showPage()
    c.save()
    return buf.getvalue()


def _xlsx_from_rows(title: str, rows: list[list[object]]) -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = title
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_expired_jwt_and_cross_user_file_isolation(client: TestClient):
    settings = get_settings()
    expired_payload = {
        "sub": "nonexistent-user",
        "jti": "expired-jti",
        "iat": datetime.now(timezone.utc) - timedelta(hours=5),
        "exp": datetime.now(timezone.utc) - timedelta(hours=1),
    }
    expired_tok = jwt.encode(expired_payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    assert client.get("/api/projects", headers={"Authorization": f"Bearer {expired_tok}"}).status_code == 401

    # User A creates project & uploads document
    u1_tok = client.post(
        "/api/auth/register",
        json={"email": "usera@nhai.test", "full_name": "User A", "password": "Password123!"},
    ).json()["access_token"]
    h1 = {"Authorization": f"Bearer {u1_tok}"}
    proj_a = client.post("/api/projects", json={"name": "User A Project", "highway_number": "NH-1"}, headers=h1).json()
    up_a = client.post(
        f"/api/projects/{proj_a['id']}/documents",
        files=[("files", ("NoteA.txt", b"Bridge B-01 at Chainage 10+000 length 30 m.", "text/plain"))],
        data={"doc_type": "DPR Report", "sync_mode": "true"},
        headers=h1,
    ).json()
    doc_a_id = up_a[0]["id"]

    # User B cannot access User A's project, document preview, findings, or report
    u2_tok = client.post(
        "/api/auth/register",
        json={"email": "userb@nhai.test", "full_name": "User B", "password": "Password123!"},
    ).json()["access_token"]
    h2 = {"Authorization": f"Bearer {u2_tok}"}
    assert client.get(f"/api/projects/{proj_a['id']}/documents", headers=h2).status_code == 403
    assert client.get(f"/api/documents/{doc_a_id}/file", headers=h2).status_code == 403
    assert client.get(f"/api/projects/{proj_a['id']}/findings", headers=h2).status_code == 403
    assert client.get(f"/api/projects/{proj_a['id']}/report?format=pdf", headers=h2).status_code == 403


def test_matching_documents_and_unit_conversion_zero_false_positives(client: TestClient, auth_hdr: dict):
    """Verify unit normalization (120 m == 120000 mm, 9 m <= 10 m tolerance) produces zero false failures."""
    proj = client.post("/api/projects", json={"name": "Clean Matching DPR", "highway_number": "NH-50"}, headers=auth_hdr).json()
    pid = proj["id"]

    dpr = _pdf_from_lines([
        "NH-50 DETAILED PROJECT REPORT",
        "Design Speed: 100 kmph | Carriageway Width: 21.0 m | Design Subgrade CBR: 10 %.",
        "Bridge B-10 at Chainage 20+000 with Bridge Length 120 m and Width 12.5 m (Drawing Ref: GAD-BR-10 Rev A).",
    ])
    sched = _pdf_from_lines([
        "TECHNICAL SCHEDULE-B",
        "Design Speed: 100 kmph | Carriageway Width: 21.0 m | Design Subgrade CBR: 10 %.",
        "Bridge B-10 at Chainage 20+009 with Bridge Length 120000 mm and Width 12.5 m (Drawing Ref: GAD-BR-10 Rev A).",
    ])
    boq = _xlsx_from_rows("BOQ", [
        ["Item No", "Description", "Unit", "Quantity", "Rate (INR)", "Amount (INR)"],
        ["4.01", "M35 Concrete", "cum", 500, 8000, 4000000],
        ["Grand Total", "", "", "", "", 4000000],
    ])
    est = _xlsx_from_rows("Estimate", [
        ["Item No", "Description", "Unit", "Quantity", "Rate (INR)", "Total Amount (INR)"],
        ["4.01", "M35 Concrete", "m3", 500, 8000, 4000000],
        ["Grand Total", "", "", "", "", 4000000],
    ])

    client.post(
        f"/api/projects/{pid}/documents",
        files=[
            ("files", ("DPR_Clean.pdf", dpr, "application/pdf")),
            ("files", ("Schedule_Clean.pdf", sched, "application/pdf")),
            ("files", ("BOQ_Clean.xlsx", boq, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")),
            ("files", ("Estimate_Clean.xlsx", est, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")),
        ],
        data={"doc_type": "Auto", "sync_mode": "true"},
        headers=auth_hdr,
    )
    # Also upload GAD pdf matching B-10
    gad = _pdf_from_lines(["GENERAL ARRANGEMENT DRAWING GAD-BR-10 Rev A", "Bridge B-10 Chainage 20+000 Length 120 m"])
    client.post(
        f"/api/projects/{pid}/documents",
        files=[("files", ("GAD_BR_10.pdf", gad, "application/pdf"))],
        data={"doc_type": "GAD", "sync_mode": "true"},
        headers=auth_hdr,
    )

    val = client.post(f"/api/projects/{pid}/validate", json={"module_name": "Full Validation"}, headers=auth_hdr).json()
    assert val["failed_checks"] == 0
    findings = client.get(f"/api/projects/{pid}/findings", headers=auth_hdr).json()
    assert len(findings) == 0


def test_cost_estimate_no_duplicate_grand_total_and_evaluation_workflow(client: TestClient, auth_hdr: dict):
    """
    Verify:
      1. Item-level mismatch + matching Grand Total delta does NOT create redundant Grand Total finding.
      2. Authorized reference rule links clause/version/page.
      3. Ground-truth evaluation endpoint computes real Precision, Recall, and F1.
    """
    # Index an authorized reference
    ref_txt = b"Section 4.2 Bridge Consistency\nClause 4.2.1: Bridge length and chainage in GAD must match DPR and Technical Schedule.\n"
    client.post(
        "/api/references",
        files=[("file", ("Auth_Spec_v2026.txt", ref_txt, "text/plain"))],
        data={
            "title": "NHAI Appraisal Reference Manual",
            "issuing_organization": "NHAI Technical Wing",
            "document_code": "NHAI-REF-2026",
            "version_date": "2026-01",
            "is_authorized": "true",
        },
        headers=auth_hdr,
    )

    proj = client.post("/api/projects", json={"name": "Evaluation & Cost Dedup Test", "highway_number": "NH-65"}, headers=auth_hdr).json()
    pid = proj["id"]

    dpr = _pdf_from_lines([
        "NH-65 DPR REPORT",
        "Design Speed: 100 kmph | Carriageway Width: 21.0 m | Design Subgrade CBR: 10 %.",
        "Bridge B-20 at Chainage 30+000 with Bridge Length 80 m (Drawing Ref: GAD-BR-20 Rev A).",
    ])
    gad = _pdf_from_lines([
        "GENERAL ARRANGEMENT DRAWING GAD-BR-20 Rev B",
        "Bridge B-20 at Chainage 30+200 with Bridge Length 85 m Span 4 x 21.25 m.",
    ])
    boq = _xlsx_from_rows("BOQ", [
        ["Item No", "Description", "Unit", "Quantity", "Rate (INR)", "Amount (INR)"],
        ["4.05", "Pier Concrete", "m3", 1000, 5000, 5000000],
        ["Grand Total", "", "", "", "", 5000000],
    ])
    est = _xlsx_from_rows("Cost_Estimate", [
        ["Item No", "Description", "Unit", "Quantity", "Rate (INR)", "Total Amount (INR)"],
        ["4.05", "Pier Concrete", "m3", 1200, 5000, 6000000],
        ["Grand Total", "", "", "", "", 6000000],
    ])

    client.post(
        f"/api/projects/{pid}/documents",
        files=[
            ("files", ("DPR.pdf", dpr, "application/pdf")),
            ("files", ("GAD.pdf", gad, "application/pdf")),
            ("files", ("BOQ.xlsx", boq, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")),
            ("files", ("Estimate.xlsx", est, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")),
        ],
        data={"doc_type": "Auto", "sync_mode": "true"},
        headers=auth_hdr,
    )

    client.post(f"/api/projects/{pid}/validate", json={"module_name": "Full Validation"}, headers=auth_hdr)
    findings = client.get(f"/api/projects/{pid}/findings", headers=auth_hdr).json()

    # Must NOT have a duplicate Grand Total finding because item 4.05 delta (1M) == Grand Total delta (1M)
    grand_total_findings = [f for f in findings if "Grand Total" in f["title"]]
    assert len(grand_total_findings) == 0

    # Verify authorized reference citation is attached to matching GAD/DPR findings
    assert any("NHAI-REF-2026" in f["applicable_requirement"] for f in findings)

    # Run ground-truth evaluation
    ev_res = client.post(
        f"/api/projects/{pid}/evaluate",
        json={
            "dataset_name": "NH-65 Synthetic Ground Truth",
            "expected_entities": [
                {"entity_type": "structure_id", "subject_key": "B-20", "raw_value": "B-20"},
                {"entity_type": "chainage", "subject_key": "B-20", "raw_value": "30+000"},
                {"entity_type": "dimension", "subject_key": "B-20", "raw_value": "80 m"},
                {"entity_type": "quantity", "subject_key": "4.05", "raw_value": "1000 m3"},
            ],
            "expected_findings": [
                {"category": "Drawing/report inconsistency", "keyword": "B-20", "source_value": "30+000"},
                {"category": "Drawing/report inconsistency", "keyword": "B-20", "source_value": "80 m"},
                {"category": "Quantity mismatch", "keyword": "4.05", "source_value": "1000 m3"},
            ],
        },
        headers=auth_hdr,
    )
    assert ev_res.status_code == 200
    ev = ev_res.json()
    assert ev["entity_recall"] == 1.0
    assert ev["finding_recall"] == 1.0
    assert ev["cross_doc_match_accuracy"] == 1.0
