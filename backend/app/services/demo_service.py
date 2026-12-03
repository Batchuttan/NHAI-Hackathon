import io
from pathlib import Path
from typing import List, Tuple

import openpyxl
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Flowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.graphics.shapes import Drawing, Line, Rect, String
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.document import Document
from app.models.project import Project
from app.services.validation_service import execute_project_validation
from app.utils.file_utils import safe_storage_path, sha256_bytes
from app.workers.document_worker import process_document_sync

settings = get_settings()

WATERMARK = "SYNTHETIC DEMO DATA — NOT AN OFFICIAL NHAI DOCUMENT"


def build_dpr_report_pdf() -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=18 * mm, bottomMargin=18 * mm)
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("H1", parent=styles["Heading1"], fontSize=14, textColor=colors.HexColor("#0F2942"))
    h2 = ParagraphStyle("H2", parent=styles["Heading2"], fontSize=11, textColor=colors.HexColor("#1E3A5F"))
    body = ParagraphStyle("Body", parent=styles["Normal"], fontSize=9.5, leading=13)
    warn = ParagraphStyle("Warn", parent=styles["Normal"], fontSize=8.5, textColor=colors.HexColor("#B45309"))

    story: List[Flowable] = [
        Paragraph(WATERMARK, warn),
        Spacer(1, 4),
        Paragraph("DETAILED PROJECT REPORT (SYNTHETIC DEMO)", h1),
        Paragraph("Project Highway: NH-44 Six-Laning Bypass Section (Km 38+000 to Km 72+500)", body),
        Spacer(1, 8),
        Paragraph("1. DESIGN STANDARDS & TECHNICAL PARAMETERS", h2),
        Paragraph("Design Speed: 100 kmph (ruling gradient 2.0%, camber 2.5%).", body),
        Paragraph("Carriageway Width: 21.0 m (dual 3-lane divided carriageway).", body),
        Paragraph("Formation Width: 29.5 m | Design Subgrade CBR: 10 % | Total Crust Thickness: 620 mm.", body),
        Paragraph("Vertical Clearance for Underpasses/Bridges: 5.5 m.", body),
        Spacer(1, 8),
        Paragraph("2. ALIGNMENT & MAJOR STRUCTURE INVENTORY", h2),
        Paragraph("Bridge B-12 (Major Bridge across River Narmada Tributary) is proposed at Chainage 45+200 with a Bridge Length of 120 m and Deck Width of 12.5 m (Drawing Ref: GAD-BR-12).", body),
        Paragraph("Structure MNB-04 (Minor Bridge) is located at Chainage 61+400 with Total Length 24 m and Width 12.5 m.", body),
        Paragraph("Structure ROB-02 (Road Over Bridge) is proposed at Chainage 54+800 with Total Length 75 m and Vertical Clearance 6.5 m.", body),
        Paragraph("Structure VUP-01 (Vehicular Underpass) is located at Chainage 41+100 with Span 20 m and Vertical Clearance 5.5 m.", body),
    ]
    doc.build(story)
    return buf.getvalue()


def build_technical_schedule_pdf() -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=16 * mm, bottomMargin=16 * mm)
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("H1", parent=styles["Heading1"], fontSize=14, textColor=colors.HexColor("#0F2942"))
    warn = ParagraphStyle("Warn", parent=styles["Normal"], fontSize=8.5, textColor=colors.HexColor("#B45309"))
    body = ParagraphStyle("Body", parent=styles["Normal"], fontSize=9.5, leading=13)

    rows = [
        ["Structure ID", "Structure Type", "Chainage", "Length (m)", "Width (m)", "Clearance (m)", "Drawing Ref"],
        ["B-12", "Major Bridge", "45+350", "120 m", "12.5 m", "5.5 m", "GAD-BR-12"],
        ["MNB-04", "Minor Bridge", "61+400", "24 m", "12.5 m", "5.0 m", "GAD-MNB-04"],
        ["ROB-02", "Road Over Bridge", "54+800", "-", "12.5 m", "6.5 m", "GAD-ROB-02"],
        ["VUP-01", "Vehicular Underpass", "41+100", "20 m", "12.0 m", "5.5 m", "GAD-VUP-01"],
        ["S-21", "Box Culvert", "66+750", "12 m", "12.0 m", "3.0 m", "DRG-CUL-21"],
    ]
    tbl = Table(rows, colWidths=[22 * mm, 34 * mm, 22 * mm, 22 * mm, 22 * mm, 24 * mm, 28 * mm])
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F2942")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("PADDING", (0, 0), (-1, -1), 4),
    ]))

    story: List[Flowable] = [
        Paragraph(WATERMARK, warn),
        Spacer(1, 4),
        Paragraph("TECHNICAL SCHEDULE-B: STRUCTURE INVENTORY (SYNTHETIC DEMO)", h1),
        Paragraph("Design Speed: 80 kmph | Carriageway Width: 21.0 m | Design Subgrade CBR: 10 %.", body),
        Spacer(1, 8),
        tbl,
    ]
    doc.build(story)
    return buf.getvalue()


def build_gad_drawing_pdf() -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=16 * mm, bottomMargin=16 * mm)
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("H1", parent=styles["Heading1"], fontSize=13, textColor=colors.HexColor("#0F2942"))
    warn = ParagraphStyle("Warn", parent=styles["Normal"], fontSize=8.5, textColor=colors.HexColor("#B45309"))
    body = ParagraphStyle("Body", parent=styles["Normal"], fontSize=9.5, leading=13)

    d = Drawing(460, 140)
    bg = Rect(10, 10, 440, 120)
    bg.strokeColor = colors.HexColor("#334155")
    bg.fillColor = colors.HexColor("#F8FAFC")
    d.add(bg)
    deck = Rect(40, 75, 380, 14)
    deck.strokeColor = colors.HexColor("#0F2942")
    deck.fillColor = colors.HexColor("#CBD5E1")
    d.add(deck)
    for x in (40, 165, 295, 405):
        pier = Rect(x, 32, 15, 43)
        pier.strokeColor = colors.HexColor("#1E3A5F")
        pier.fillColor = colors.HexColor("#94A3B8")
        d.add(pier)
    dim_line = Line(40, 102, 420, 102)
    dim_line.strokeColor = colors.HexColor("#DC2626")
    d.add(dim_line)

    lbl1 = String(165, 108, "OVERALL BRIDGE LENGTH = 125.0 m (5 x 25m)")
    lbl1.fontSize = 9
    lbl1.fillColor = colors.HexColor("#DC2626")
    d.add(lbl1)

    lbl2 = String(135, 18, "GAD-BR-12 | BRIDGE B-12 | CH. 45+200 (SYNTHETIC)")
    lbl2.fontSize = 8.5
    lbl2.fillColor = colors.HexColor("#0F2942")
    d.add(lbl2)

    story: List[Flowable] = [
        Paragraph(WATERMARK, warn),
        Spacer(1, 4),
        Paragraph("GENERAL ARRANGEMENT DRAWING: GAD-BR-12 (SYNTHETIC DEMO)", h1),
        Paragraph("Drawing No: GAD-BR-12 | Structure ID: B-12 | Chainage: 45+200", body),
        Paragraph("Bridge Length: 125 m (5 Spans x 25.0 m) | Deck Width: 12.5 m | Vertical Clearance: 5.5 m", body),
        Spacer(1, 10),
        d,
    ]
    doc.build(story)
    return buf.getvalue()


def build_boq_xlsx() -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active or wb.create_sheet("BOQ_Civil_Works")
    ws.title = "BOQ_Civil_Works"
    ws.append(["Item No", "Description", "Unit", "Quantity", "Rate (INR)", "Amount (INR)"])
    ws.append(["2.01", "Roadway Excavation in Soil", "m3", 48500, 185, 8972500])
    ws.append(["3.04", "Granular Sub-Base (GSB)", "m3", 18400, 1450, 26680000])
    ws.append(["4.02", "RCC M35 Superstructure Concrete (Bridge B-12)", "m3", 1250, 8200, 10250000])
    ws.append(["5.01", "Dense Bituminous Macadam (DBM)", "m3", 9600, 9100, 87360000])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def build_cost_estimate_xlsx() -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active or wb.create_sheet("Abstract_Cost_Estimate")
    ws.title = "Abstract_Cost_Estimate"
    ws.append(["Item No", "Item Description", "Unit", "Quantity", "Rate (INR)", "Total Amount (INR)"])
    ws.append(["2.01", "Roadway Excavation in Soil", "m3", 48500, 185, 8972500])
    ws.append(["3.04", "Granular Sub-Base (GSB)", "m3", 18400, 1450, 26680000])
    ws.append(["4.02", "RCC M35 Superstructure Concrete (Bridge B-12)", "m3", 1350, 8200, 11070000])
    ws.append(["5.01", "Dense Bituminous Macadam (DBM)", "m3", 9600, 9100, 87360000])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def create_synthetic_demo_project(db: Session, owner_id: str | None = None) -> Tuple[Project, int]:
    """Create a complete synthetic demo project, store generated files, process & validate them."""
    project = Project(
        name="Synthetic Demo: NH-44 Bypass DPR Review",
        highway_number="NH-44",
        state="Madhya Pradesh",
        project_section="Km 38+000 to Km 72+500 (Synthetic Demo)",
        length_km=34.5,
        review_date="2026-12-03",
        reviewer_team="NHAI Demo Appraisal Cell",
        description=(
            "Clearly labeled SYNTHETIC DEMO dataset illustrating automated DPR extraction, "
            "cross-document chainage/dimension/BOQ consistency checks, evidence tracing, and expert review."
        ),
        is_synthetic_demo=True,
        owner_id=owner_id,
    )
    db.add(project)
    db.commit()
    db.refresh(project)

    demo_files = [
        ("Synthetic_DPR_Report.pdf", ".pdf", "DPR Report", build_dpr_report_pdf()),
        ("Synthetic_Technical_Schedule.pdf", ".pdf", "Technical Schedule", build_technical_schedule_pdf()),
        ("Synthetic_GAD_Bridge_B12.pdf", ".pdf", "GAD", build_gad_drawing_pdf()),
        ("Synthetic_BOQ_Schedule.xlsx", ".xlsx", "BOQ", build_boq_xlsx()),
        ("Synthetic_Cost_Estimate.xlsx", ".xlsx", "Cost Estimate", build_cost_estimate_xlsx()),
    ]

    for fname, ext, doc_type, content in demo_files:
        target_path: Path = safe_storage_path(settings.storage_path, project.id, fname)
        target_path.write_bytes(content)
        doc_row = Document(
            project_id=project.id,
            filename=target_path.name,
            original_filename=fname,
            file_ext=ext,
            file_size_bytes=len(content),
            file_hash=sha256_bytes(content),
            storage_path=str(target_path),
            doc_type=doc_type,
            auto_classified_type=doc_type,
            classification_confidence=0.96,
            processing_status="queued",
            metadata_json={"synthetic_demo": True},
        )
        db.add(doc_row)
        db.commit()
        db.refresh(doc_row)
        process_document_sync(db, doc_row.id)

    execute_project_validation(db, project.id, module_name="Full Validation")
    return project, len(demo_files)
