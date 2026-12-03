import csv
import io
import re
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Tuple

import openpyxl
import pdfplumber
import pymupdf as fitz
import xlrd
from xlrd.biffh import XLRDError
from docx import Document as DocxDocument
from PIL import Image

from app.config import get_settings
from app.services.ocr_service import is_ocr_available, ocr_image_bytes
from app.utils.logging import logger

settings = get_settings()

CLASSIFICATION_KEYWORDS: Dict[str, List[str]] = {
    "GAD": ["general arrangement drawing", "gad", "abutment", "pier", "superstructure", "deck slab", "span arrangement"],
    "Drawing": ["drawing no", "drg no", "scale 1:", "cross section", "plan & profile", "typical cross section", "alignment drawing", "revision"],
    "Technical Schedule": ["technical schedule", "schedule-a", "schedule-b", "schedule b", "schedule c", "structure schedule", "salient features", "chainage"],
    "BOQ": ["bill of quantities", "boq", "item no", "unit rate", "estimated qty", "quantity", "amount (inr)"],
    "Cost Estimate": ["cost estimate", "abstract of cost", "abstract cost", "project cost", "summary of cost", "civil cost", "centages", "grand total"],
    "Survey Data": ["topographic survey", "traffic survey", "axle load", "pcu", "adt", "benchmark", "tbm", "survey data", "hfl"],
    "Investigation Report": ["geotechnical", "soil investigation", "borehole", "cbr", "subgrade", "hydrological", "investigation report", "sbc"],
    "DPR Report": ["detailed project report", "executive summary", "project highway", "design standards", "alignment", "pavement design"],
}


def classify_document(
    filename: str,
    sample_text: str,
    table_headers: Optional[List[str]] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> Tuple[str, float]:
    """
    Deterministically classify an engineering DPR document using filename, headings,
    extracted table headers, and metadata. Never forces low-confidence documents into a wrong category.
    """
    name_lower = filename.lower().replace("_", " ").replace("-", " ")
    text_lower = (sample_text or "")[:8000].lower().replace("_", " ")
    headers_lower = " ".join(table_headers or []).lower()
    meta_lower = " ".join(str(v) for v in (metadata or {}).values()).lower()

    scores: Dict[str, float] = {k: 0.0 for k in CLASSIFICATION_KEYWORDS}
    for doc_type, keywords in CLASSIFICATION_KEYWORDS.items():
        for kw in keywords:
            if kw in name_lower:
                scores[doc_type] += 3.5
            if kw in text_lower:
                scores[doc_type] += 1.2
            if kw in headers_lower:
                scores[doc_type] += 1.8
            if kw in meta_lower:
                scores[doc_type] += 1.0

    if "gad" in name_lower:
        scores["GAD"] += 5.0
    if "boq" in name_lower or "bill of quantities" in name_lower:
        scores["BOQ"] += 8.0
    if "schedule" in name_lower and "boq" not in name_lower:
        scores["Technical Schedule"] += 6.0
    if "cost" in name_lower or "estimate" in name_lower or "abstract" in name_lower:
        scores["Cost Estimate"] += 8.0
    if "total amount" in headers_lower or "abstract of cost" in text_lower or "abstract cost" in text_lower:
        scores["Cost Estimate"] += 4.0
    if "survey" in name_lower:
        scores["Survey Data"] += 3.5
    if "geotech" in name_lower or "investigation" in name_lower:
        scores["Investigation Report"] += 3.5
    if "dpr" in name_lower or "report" in name_lower:
        scores["DPR Report"] += 2.5

    best_type = max(scores, key=lambda k: scores[k])
    best_score = scores[best_type]
    if best_score < 2.2:
        return "Other", round(max(0.25, min(0.55, best_score / 4.5)), 2)

    confidence = min(0.98, round(0.55 + (best_score / (best_score + 5.0)) * 0.43, 2))
    if confidence < 0.58:
        return "Other", confidence
    return best_type, confidence


def _detect_section_title(text: str) -> Optional[str]:
    for line in text.splitlines()[:10]:
        cleaned = line.strip()
        if 4 <= len(cleaned) <= 100 and (
            re.match(r"^(chapter|section|schedule|annexure|\d+\.\d*)\b", cleaned, re.IGNORECASE)
            or cleaned.isupper()
        ):
            return cleaned
    return None


def _clean_table_rows(raw_table: List[List[Any]]) -> List[List[str]]:
    cleaned_rows: List[List[str]] = []
    for row in raw_table:
        if not row:
            continue
        cells = [re.sub(r"\s+", " ", str(cell or "")).strip() for cell in row]
        if any(cells):
            cleaned_rows.append(cells)
    return cleaned_rows


def _classify_table_category(rows: List[List[str]]) -> str:
    if not rows:
        return "general"
    header = " ".join(rows[0]).lower()
    if any(k in header for k in ["amount", "cost", "total"]) and any(k in header for k in ["rate", "qty", "quantity"]):
        if "abstract" in header or "estimate" in header or "total amount" in header:
            return "cost_estimate"
        return "boq"
    if any(k in header for k in ["structure", "bridge", "chainage", "span", "clearance"]):
        return "technical_schedule"
    return "general"


def _compute_table_confidence(rows: List[List[str]]) -> float:
    if not rows:
        return 0.0
    col_count = max(len(r) for r in rows) or 1
    total_cells = len(rows) * col_count
    non_empty = sum(1 for r in rows for c in r if c.strip())
    width_consistent = sum(1 for r in rows if len(r) == col_count) / len(rows)
    density = non_empty / max(1, total_cells)
    return round(min(0.98, 0.50 + 0.30 * width_consistent + 0.20 * density), 2)


def _format_xlrd_cell(cell: xlrd.sheet.Cell, datemode: int) -> str:
    if cell.ctype == xlrd.XL_CELL_EMPTY:
        return ""
    if cell.ctype == xlrd.XL_CELL_DATE:
        try:
            dm: Literal[0, 1] = 1 if datemode == 1 else 0
            dt = xlrd.xldate_as_datetime(float(cell.value), dm)
            return dt.strftime("%Y-%m-%d")
        except Exception:
            return str(cell.value)
    if cell.ctype == xlrd.XL_CELL_NUMBER:
        val = float(cell.value)
        return str(int(val)) if val.is_integer() else str(val)
    if cell.ctype == xlrd.XL_CELL_BOOLEAN:
        return "TRUE" if cell.value else "FALSE"
    return re.sub(r"\s+", " ", str(cell.value)).strip()


def parse_document_file(file_path: Path, file_ext: str) -> Dict[str, Any]:
    """
    Parse a DPR document (PDF, DOCX, XLSX, XLS, CSV, PNG/JPG, TXT) into structured page records.
    Preserves original page numbers, table metadata, OCR confidence, and explicit warnings on
    corrupted/password-protected/image-only content.
    """
    ext = file_ext.lower()
    pages: List[Dict[str, Any]] = []
    total_tables = 0
    total_images = 0
    ocr_pages = 0
    image_only_pages = 0
    table_headers_all: List[str] = []
    pdf_metadata: Dict[str, Any] = {}
    warnings: List[str] = []

    if ext == ".pdf":
        try:
            fitz_doc = fitz.open(str(file_path))
        except Exception as exc:
            raise ValueError(f"Corrupted or unreadable PDF file: {exc}") from exc

        if fitz_doc.needs_pass:
            fitz_doc.close()
            raise ValueError("Password-protected PDF files are not supported. Please unlock and re-upload.")

        if len(fitz_doc) > settings.MAX_PDF_PAGES:
            page_limit = settings.MAX_PDF_PAGES
            warnings.append(
                f"PDF has {len(fitz_doc)} pages; safely capped extraction at {page_limit} pages."
            )
        else:
            page_limit = len(fitz_doc)

        pdf_metadata = dict(fitz_doc.metadata or {})

        plumber_doc = None
        try:
            plumber_doc = pdfplumber.open(str(file_path))
        except Exception as exc:
            logger.warning(f"pdfplumber could not open {file_path.name}: {exc}")

        prev_table_header: Optional[List[str]] = None
        prev_table_number: Optional[str] = None

        try:
            for idx in range(page_limit):
                page_num = idx + 1
                fitz_page: Any = fitz_doc[idx]
                raw_page_text = fitz_page.get_text("text")
                text = raw_page_text.strip() if isinstance(raw_page_text, str) else ""
                images = list(fitz_page.get_images(full=True))
                images_count = len(images)
                total_images += images_count
                method = "native"
                ocr_conf = None

                # Scanned page fallback: render at 250 DPI and attempt OCR
                if len(text) < 40 and images_count > 0:
                    if is_ocr_available():
                        pix: Any = fitz_page.get_pixmap(dpi=250)
                        ocr_text, ocr_conf, ocr_status = ocr_image_bytes(pix.tobytes("png"))
                        if ocr_text.strip():
                            text = ocr_text.strip()
                            method = "ocr"
                            ocr_pages += 1
                        else:
                            method = ocr_status
                            image_only_pages += 1
                    else:
                        method = "ocr_unavailable"
                        image_only_pages += 1

                page_tables: List[Dict[str, Any]] = []
                if plumber_doc and idx < len(plumber_doc.pages):
                    try:
                        raw_tables = plumber_doc.pages[idx].extract_tables() or []
                        for t_idx, raw_t in enumerate(raw_tables):
                            cleaned = _clean_table_rows(raw_t)
                            if not cleaned:
                                continue
                            table_num = f"Table {page_num}.{t_idx + 1}"
                            header_row = cleaned[0]
                            is_continuation = False
                            if prev_table_header and header_row == prev_table_header and t_idx == 0 and len(cleaned) > 1:
                                is_continuation = True
                                # Keep header internally for column mapping while tagging continuation
                            table_headers_all.extend(header_row)
                            tbl_cat = _classify_table_category(cleaned)
                            tbl_conf = _compute_table_confidence(cleaned)
                            page_tables.append({
                                "table_number": table_num,
                                "table_category": tbl_cat,
                                "confidence": tbl_conf,
                                "is_continuation": is_continuation,
                                "continued_from": prev_table_number if is_continuation else None,
                                "rows": cleaned,
                            })
                            prev_table_header = header_row
                            prev_table_number = table_num
                            total_tables += 1
                    except Exception as exc:
                        logger.debug(f"Table extraction skipped on page {page_num}: {exc}")

                pages.append({
                    "page_number": page_num,
                    "section_title": _detect_section_title(text),
                    "text_content": text,
                    "extraction_method": method,
                    "ocr_confidence": ocr_conf,
                    "tables_json": page_tables,
                    "images_count": images_count,
                })
        finally:
            fitz_doc.close()
            if plumber_doc:
                plumber_doc.close()

        if image_only_pages > 0 and not is_ocr_available():
            warnings.append(
                f"{image_only_pages} scanned/image-only page(s) could not be OCR-processed because Tesseract OCR is unavailable."
            )

    elif ext == ".docx":
        try:
            doc = DocxDocument(str(file_path))
        except Exception as exc:
            raise ValueError(f"Corrupted or unreadable Word (.docx) file: {exc}") from exc

        paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        tables_extracted: List[Dict[str, Any]] = []
        for t_idx, tbl in enumerate(doc.tables):
            docx_rows: List[List[str]] = []
            for row in tbl.rows:
                docx_rows.append([re.sub(r"\s+", " ", cell.text).strip() for cell in row.cells])
            cleaned = _clean_table_rows(docx_rows)
            if cleaned:
                table_headers_all.extend(cleaned[0])
                tables_extracted.append({
                    "table_number": f"Table {t_idx + 1}",
                    "table_category": _classify_table_category(cleaned),
                    "confidence": _compute_table_confidence(cleaned),
                    "rows": cleaned,
                })
                total_tables += 1

        chunks: List[str] = []
        buf: List[str] = []
        buf_len = 0
        for p in paragraphs:
            buf.append(p)
            buf_len += len(p)
            if buf_len >= 2500:
                chunks.append("\n".join(buf))
                buf = []
                buf_len = 0
        if buf or not chunks:
            chunks.append("\n".join(buf))

        for idx, chunk_text in enumerate(chunks):
            docx_page_tables = tables_extracted if idx == 0 else []
            pages.append({
                "page_number": idx + 1,
                "section_title": _detect_section_title(chunk_text),
                "text_content": chunk_text,
                "extraction_method": "native",
                "ocr_confidence": None,
                "tables_json": docx_page_tables,
                "images_count": 0,
            })

    elif ext == ".xlsx":
        try:
            wb = openpyxl.load_workbook(str(file_path), data_only=True)
        except Exception as exc:
            raise ValueError(f"Corrupted or password-protected .xlsx workbook: {exc}") from exc

        try:
            for idx, sheet_name in enumerate(wb.sheetnames):
                ws = wb[sheet_name]
                # Forward-fill merged cell values into memory grid for reliable header/row association
                merged_lookup: Dict[Tuple[int, int], Any] = {}
                for merged_range in ws.merged_cells.ranges:
                    top_val = ws.cell(merged_range.min_row, merged_range.min_col).value
                    for r in range(merged_range.min_row, merged_range.max_row + 1):
                        for c in range(merged_range.min_col, merged_range.max_col + 1):
                            merged_lookup[(r, c)] = top_val

                xlsx_rows: List[List[str]] = []
                xlsx_lines: List[str] = [f"Sheet: {sheet_name}"]
                for r_idx, row in enumerate(ws.iter_rows(values_only=False), start=1):
                    cells: List[str] = []
                    for c_idx, cell in enumerate(row, start=1):
                        val = cell.value if cell.value is not None else merged_lookup.get((r_idx, c_idx))
                        cells.append(re.sub(r"\s+", " ", str(val)).strip() if val is not None else "")
                    if any(cells):
                        xlsx_rows.append(cells)
                        xlsx_lines.append(" | ".join(c for c in cells if c))

                xlsx_page_tables: List[Dict[str, Any]] = []
                if xlsx_rows:
                    table_headers_all.extend(xlsx_rows[0])
                    xlsx_page_tables.append({
                        "table_number": f"Sheet: {sheet_name}",
                        "table_category": _classify_table_category(xlsx_rows),
                        "confidence": _compute_table_confidence(xlsx_rows),
                        "rows": xlsx_rows,
                    })
                    total_tables += 1
                pages.append({
                    "page_number": idx + 1,
                    "section_title": sheet_name,
                    "text_content": "\n".join(xlsx_lines),
                    "extraction_method": "native",
                    "ocr_confidence": None,
                    "tables_json": xlsx_page_tables,
                    "images_count": 0,
                })
        finally:
            wb.close()

    elif ext == ".xls":
        try:
            xls_wb = xlrd.open_workbook(filename=str(file_path))
        except XLRDError as exc:
            msg = str(exc)
            if "encrypted" in msg.lower():
                raise ValueError("Password-protected .xls workbook is not supported. Remove password and re-upload.") from exc
            raise ValueError(f"Corrupted or unreadable legacy .xls workbook: {msg}") from exc
        except Exception as exc:
            raise ValueError(f"Failed to parse legacy .xls workbook: {exc}") from exc

        for idx in range(xls_wb.nsheets):
            sheet = xls_wb.sheet_by_index(idx)
            xls_rows: List[List[str]] = []
            xls_lines: List[str] = [f"Sheet: {sheet.name}"]
            for r_idx in range(sheet.nrows):
                cells = [
                    _format_xlrd_cell(sheet.cell(r_idx, c_idx), xls_wb.datemode)
                    for c_idx in range(sheet.ncols)
                ]
                if any(cells):
                    xls_rows.append(cells)
                    xls_lines.append(" | ".join(c for c in cells if c))

            xls_page_tables: List[Dict[str, Any]] = []
            if xls_rows:
                table_headers_all.extend(xls_rows[0])
                xls_page_tables.append({
                    "table_number": f"Sheet: {sheet.name}",
                    "table_category": _classify_table_category(xls_rows),
                    "confidence": _compute_table_confidence(xls_rows),
                    "rows": xls_rows,
                })
                total_tables += 1
            pages.append({
                "page_number": idx + 1,
                "section_title": sheet.name,
                "text_content": "\n".join(xls_lines),
                "extraction_method": "native",
                "ocr_confidence": None,
                "tables_json": xls_page_tables,
                "images_count": 0,
            })

    elif ext == ".csv":
        raw_text = file_path.read_text(encoding="utf-8", errors="replace")
        reader = csv.reader(io.StringIO(raw_text))
        csv_rows = _clean_table_rows(list(reader))
        csv_lines = [" | ".join(r) for r in csv_rows]
        if csv_rows:
            total_tables = 1
            table_headers_all.extend(csv_rows[0])
        pages.append({
            "page_number": 1,
            "section_title": file_path.stem,
            "text_content": "\n".join(csv_lines),
            "extraction_method": "native",
            "ocr_confidence": None,
            "tables_json": [
                {
                    "table_number": "CSV Table 1",
                    "table_category": _classify_table_category(csv_rows),
                    "confidence": _compute_table_confidence(csv_rows),
                    "rows": csv_rows,
                }
            ]
            if csv_rows
            else [],
            "images_count": 0,
        })

    elif ext in {".png", ".jpg", ".jpeg"}:
        img_bytes = file_path.read_bytes()
        try:
            with Image.open(io.BytesIO(img_bytes)) as im:
                w, h = im.size
                fmt = im.format
        except Exception as exc:
            raise ValueError(f"Corrupted or unreadable image file: {exc}") from exc

        ocr_text, ocr_conf, method = ocr_image_bytes(img_bytes)
        if method == "ocr":
            ocr_pages = 1
        else:
            image_only_pages = 1
            warnings.append(
                "OCR is unavailable or produced no text; drawing requires manual engineering verification."
            )
        total_images = 1
        summary = f"Drawing/Image File: {file_path.name} ({w}x{h} {fmt})\n"
        if ocr_text:
            summary += (
                "\n[Experimental — Requires Manual Engineering Verification | OCR Text]\n"
                f"{ocr_text}"
            )
        else:
            summary += (
                "\n[Experimental — Requires Manual Engineering Verification | "
                "OCR text unavailable or empty — verify drawing geometry manually]"
            )
        pages.append({
            "page_number": 1,
            "section_title": f"Drawing {file_path.stem}",
            "text_content": summary,
            "extraction_method": method,
            "ocr_confidence": ocr_conf,
            "tables_json": [],
            "images_count": 1,
        })

    else:  # .txt
        raw_text = file_path.read_text(encoding="utf-8", errors="replace")
        pages.append({
            "page_number": 1,
            "section_title": _detect_section_title(raw_text),
            "text_content": raw_text,
            "extraction_method": "native",
            "ocr_confidence": None,
            "tables_json": [],
            "images_count": 0,
        })

    sample_text = "\n".join(p["text_content"][:1500] for p in pages[:3])
    # Determine honest text extraction status
    if pages and image_only_pages == len(pages):
        extracted_text_status = "ocr_unavailable"
    elif image_only_pages > 0:
        extracted_text_status = "partial"
    else:
        extracted_text_status = "completed"

    return {
        "pages": pages,
        "page_count": len(pages),
        "tables_detected": total_tables,
        "images_detected": total_images,
        "ocr_pages_count": ocr_pages,
        "image_only_pages_count": image_only_pages,
        "extracted_text_status": extracted_text_status,
        "table_headers": table_headers_all,
        "metadata": pdf_metadata,
        "warnings": warnings,
        "sample_text": sample_text,
    }
