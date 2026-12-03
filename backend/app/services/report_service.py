import csv
import io
from collections import Counter
from datetime import datetime, timezone
from typing import Any, Dict, List

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from app.models.document import Document
from app.models.finding import Finding
from app.models.project import Project
from app.models.review import Report
from app.models.validation import ValidationRun

DISCLAIMER_TEXT = (
    "DISCLAIMER: Machine-generated findings are intended to assist expert review and do not replace "
    "the judgement of NHAI Principal/Domain Experts or Appraisal Committees. All AI-generated findings "
    "require expert verification prior to official approval decisions."
)


def build_report_payload(db: Session, project_id: str) -> Dict[str, Any]:
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise ValueError("Project not found")

    docs = db.query(Document).filter(Document.project_id == project_id).order_by(Document.created_at).all()
    findings = db.query(Finding).filter(Finding.project_id == project_id).order_by(Finding.finding_code).all()
    latest_run = (
        db.query(ValidationRun)
        .filter(ValidationRun.project_id == project_id)
        .order_by(ValidationRun.created_at.desc())
        .first()
    )

    sev_counts = Counter(f.severity for f in findings)
    cat_counts = Counter(f.category for f in findings)
    has_incomplete = any(d.processing_status != "completed" or d.extracted_text_status != "completed" for d in docs)

    return {
        "report_title": "NHAI DPR REVIEW REPORT",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "report_status": "partial_extraction_warnings" if has_incomplete else "complete",
        "project": {
            "id": project.id,
            "name": project.name,
            "highway_number": project.highway_number,
            "state": project.state,
            "project_section": project.project_section,
            "length_km": project.length_km,
            "review_date": project.review_date or datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "reviewer_team": project.reviewer_team,
            "is_synthetic_demo": project.is_synthetic_demo,
        },
        "documents_reviewed": [
            {
                "filename": d.original_filename,
                "doc_type": d.doc_type,
                "page_count": d.page_count,
                "tables_detected": d.tables_detected,
                "images_detected": d.images_detected,
                "extracted_text_status": d.extracted_text_status,
                "status": d.processing_status,
            }
            for d in docs
        ],
        "validation_summary": {
            "total_checks": latest_run.total_checks if latest_run else 0,
            "passed": latest_run.passed_checks if latest_run else 0,
            "warnings": latest_run.warning_checks if latest_run else 0,
            "failed": latest_run.failed_checks if latest_run else 0,
            "not_applicable": latest_run.na_checks if latest_run else 0,
            "module": latest_run.module_name if latest_run else "Not yet run",
        },
        "findings_summary": {
            "total": len(findings),
            "critical": sev_counts.get("CRITICAL", 0),
            "major": sev_counts.get("MAJOR", 0),
            "minor": sev_counts.get("MINOR", 0),
            "advisory": sev_counts.get("ADVISORY", 0),
            "by_category": dict(cat_counts),
        },
        "detailed_findings": [
            {
                "finding_code": f.finding_code,
                "category": f.category,
                "severity": f.severity,
                "title": f.title,
                "description": f.description,
                "source": f"{f.source_document_name} (Page {f.source_page or 'N/A'}): {f.source_value}",
                "comparison": (
                    f"{f.related_document_name} (Page {f.related_page or 'N/A'}): {f.related_value}"
                    if f.related_document_name
                    else (f.related_value or "N/A")
                ),
                "difference": f.difference_summary or "N/A",
                "applicable_requirement": f.applicable_requirement,
                "suggested_action": f.suggested_action,
                "confidence": round(f.confidence * 100, 1),
                "review_status": f.status,
                "ai_notice": f.ai_notice,
                "evidences": [
                    {
                        "document": ev.document_name,
                        "page": ev.page_number,
                        "location": ev.source_location,
                        "snippet": ev.extracted_text,
                    }
                    for ev in f.evidences
                ],
                "reviewer_comments": [
                    {
                        "reviewer": ra.reviewer_name,
                        "action": ra.action_type,
                        "status": ra.new_status,
                        "comment": ra.comment or "",
                        "timestamp": ra.created_at.isoformat(),
                    }
                    for ra in f.review_actions
                ],
            }
            for f in findings
        ],
        "limitations": [
            "Automated checks depend on text, table, and OCR extraction quality from submitted DPR files.",
            "Engineering compliance rules are verified only against explicitly configured rules or uploaded authorized reference documents.",
            "Scanned drawings/CAD diagrams without embedded vector text rely on experimental OCR when Tesseract is installed.",
        ],
        "evaluation_status": "Evaluation dataset not yet configured.",
        "disclaimer": DISCLAIMER_TEXT,
    }


def save_report_record(db: Session, project_id: str, generated_by: str = "NHAI Reviewer") -> Report:
    payload = build_report_payload(db, project_id)
    report = Report(
        project_id=project_id,
        title=f"DPR Review Report - {payload['project']['name']}",
        generated_by=generated_by,
        summary_json=payload,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


def export_report_csv(payload: Dict[str, Any]) -> str:
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Finding ID",
        "Severity",
        "Category",
        "Title",
        "Source Document & Value",
        "Comparison Document & Value",
        "Difference",
        "Applicable Requirement",
        "Suggested Action",
        "Confidence (%)",
        "Review Status",
        "Reviewer Comments",
        "AI Notice",
    ])
    for item in payload["detailed_findings"]:
        comments_str = " | ".join(
            f"{rc['reviewer']} ({rc['action']}): {rc['comment']}" for rc in item.get("reviewer_comments", []) if rc.get("comment")
        )
        writer.writerow([
            item["finding_code"],
            item["severity"],
            item["category"],
            item["title"],
            item["source"],
            item["comparison"],
            item["difference"],
            item["applicable_requirement"],
            item["suggested_action"],
            item["confidence"],
            item["review_status"],
            comments_str,
            item["ai_notice"],
        ])
    return output.getvalue()


def export_report_pdf(payload: Dict[str, Any]) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "NhaiTitle",
        parent=styles["Heading1"],
        fontSize=16,
        textColor=colors.HexColor("#0F2942"),
        spaceAfter=4,
    )
    h2_style = ParagraphStyle(
        "NhaiH2",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#1E3A5F"),
        spaceBefore=10,
        spaceAfter=4,
    )
    body_style = ParagraphStyle("NhaiBody", parent=styles["Normal"], fontSize=9, leading=12)
    small_style = ParagraphStyle("NhaiSmall", parent=styles["Normal"], fontSize=8, leading=10.5)

    proj = payload["project"]
    val_sum = payload["validation_summary"]
    f_sum = payload["findings_summary"]

    elements: List[Any] = [
        Paragraph("NHAI DPR REVIEW REPORT", title_style),
        Paragraph(
            f"DPR Intelligence — AI-Assisted DPR Review & Validation Platform | Generated: {payload['generated_at']}",
            small_style,
        ),
        Spacer(1, 6),
    ]

    if proj.get("is_synthetic_demo"):
        elements.append(
            Paragraph(
                "<b>NOTICE:</b> Generated from clearly labeled SYNTHETIC DEMO DATA (not official NHAI project documents).",
                body_style,
            )
        )
        elements.append(Spacer(1, 4))

    meta_rows = [
        ["Project Name", proj["name"], "Highway", proj["highway_number"]],
        ["State / Section", f"{proj['state']} / {proj['project_section']}", "Length (km)", str(proj.get("length_km") or "N/A")],
        ["Review Date", proj["review_date"], "Reviewer Team", proj["reviewer_team"]],
    ]
    meta_tbl = Table(meta_rows, colWidths=[30 * mm, 65 * mm, 28 * mm, 55 * mm])
    meta_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F1F5F9")),
        ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#F1F5F9")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("PADDING", (0, 0), (-1, -1), 4),
    ]))
    elements.extend([meta_tbl, Spacer(1, 8)])

    elements.append(Paragraph("Validation & Findings Summary", h2_style))
    sum_rows = [
        ["Total Checks", "Passed", "Warnings", "Failed", "Critical", "Major", "Minor", "Advisory"],
        [
            str(val_sum["total_checks"]),
            str(val_sum["passed"]),
            str(val_sum["warnings"]),
            str(val_sum["failed"]),
            str(f_sum["critical"]),
            str(f_sum["major"]),
            str(f_sum["minor"]),
            str(f_sum["advisory"]),
        ],
    ]
    sum_tbl = Table(sum_rows, colWidths=[22 * mm] * 8)
    sum_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F2942")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("PADDING", (0, 0), (-1, -1), 4),
    ]))
    elements.extend([sum_tbl, Spacer(1, 8)])

    elements.append(Paragraph("Documents Reviewed", h2_style))
    doc_rows = [["Document", "Classification", "Pages", "Tables", "Status"]]
    for d in payload["documents_reviewed"]:
        doc_rows.append([
            d["filename"][:42],
            d["doc_type"],
            str(d["page_count"]),
            str(d["tables_detected"]),
            f"{d['status']} ({d.get('extracted_text_status', 'ok')})",
        ])
    doc_tbl = Table(doc_rows, colWidths=[68 * mm, 36 * mm, 16 * mm, 16 * mm, 42 * mm])
    doc_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E2E8F0")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("PADDING", (0, 0), (-1, -1), 4),
    ]))
    elements.extend([doc_tbl, Spacer(1, 8)])

    elements.append(Paragraph("Detailed Evidence-Backed Findings", h2_style))
    if not payload["detailed_findings"]:
        elements.append(Paragraph("No discrepancies flagged in the current validation run.", body_style))
    else:
        for f in payload["detailed_findings"]:
            ev_str = "; ".join(f"{ev['location']}: {ev['snippet'][:110]}" for ev in f.get("evidences", [])[:2])
            cmt_str = "; ".join(
                f"{rc['reviewer']} ({rc['action']}): {rc['comment']}" for rc in f.get("reviewer_comments", []) if rc.get("comment")
            )
            block = (
                f"<b>{f['finding_code']} [{f['severity']}] — {f['category']}</b> "
                f"(Confidence: {f['confidence']}% | Status: {f['review_status']})<br/>"
                f"<b>Observation:</b> {f['description']}<br/>"
                f"<b>Source:</b> {f['source']} | <b>Comparison:</b> {f['comparison']} | <b>Delta:</b> {f['difference']}<br/>"
                f"<b>Evidence:</b> {ev_str or 'See workspace'}<br/>"
                f"<b>Applicable Requirement:</b> {f['applicable_requirement']}<br/>"
                f"<b>Suggested Action:</b> {f['suggested_action']}<br/>"
            )
            if cmt_str:
                block += f"<b>Reviewer Comments:</b> {cmt_str}<br/>"
            block += f"<i>{f['ai_notice']}</i>"
            elements.append(Paragraph(block, small_style))
            elements.append(Spacer(1, 6))

    elements.append(Paragraph("Limitations & Disclaimer", h2_style))
    for lim in payload["limitations"]:
        elements.append(Paragraph(f"• {lim}", small_style))
    elements.append(Spacer(1, 5))
    elements.append(Paragraph(f"<b>{payload['disclaimer']}</b>", small_style))

    doc.build(elements)
    return buf.getvalue()
