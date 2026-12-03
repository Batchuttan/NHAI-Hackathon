import re
from typing import Any, Dict, List, Optional, Tuple

CHAINAGE_RE = re.compile(
    r"(?:(?:km|ch\.?|chainage)\s*[:=]?\s*)?(\d{1,3})\s*\+\s*(\d{3}(?:\.\d+)?)",
    re.IGNORECASE,
)

CHAINAGE_RANGE_RE = re.compile(
    r"(?:from\s+)?(?:km|ch\.?)?\s*(\d{1,3}\s*\+\s*\d{3}(?:\.\d+)?)\s*(?:to|-|–)\s*(?:km|ch\.?)?\s*(\d{1,3}\s*\+\s*\d{3}(?:\.\d+)?)",
    re.IGNORECASE,
)

HIGHWAY_RE = re.compile(r"\b((?:NH|SH|NE|AH)[-\s]?\d{1,4}[A-Z]?)\b", re.IGNORECASE)

STRUCTURE_ID_RE = re.compile(
    r"\b((?:MJB|MNB|ROB|RUB|VUP|LVUP|SVUP|CUP|PUP|BOX|HPC|BR|STR|S|B|C)[-\s]?\d{1,3}[A-Z]?)\b"
    r"|\b((?:Bridge|Culvert|Structure|Flyover|Underpass)\s+(?:No\.?|ID)?\s*[A-Z]?-?\d{1,3})\b",
    re.IGNORECASE,
)

DRAWING_REF_RE = re.compile(
    r"\b((?:NHAI|DPR|GAD|DRG|DWG|STR|HWY)[/\-_][A-Z0-9/\-_]{2,24})\b",
    re.IGNORECASE,
)

DRAWING_REV_RE = re.compile(
    r"\b(?:rev(?:ision)?\.?\s*[:=\-]?\s*|rev[-_])([A-Z0-9]{1,4})\b",
    re.IGNORECASE,
)

SPAN_ARRANGEMENT_RE = re.compile(
    r"(?:span(?:\s+arrangement)?\s*[:=\-]?\s*)?(\d{1,2})\s*[x×]\s*(\d+(?:\.\d+)?)\s*(m|mm)?\b",
    re.IGNORECASE,
)

DIMENSION_RE = re.compile(
    r"(?:(total\s+length|bridge\s+length|length|span\s+arrangement|span|deck\s+width|carriageway\s+width|formation\s+width|width|vertical\s+clearance|clearance|height|vent\s+size)\s*(?:of\s+(?:structure\s+)?[A-Z]+-\d+[A-Z]?\s*)?(?:is|=|:|-|\bof\b)?\s*)"
    r"(\d+(?:,\d{3})*(?:\.\d+)?)\s*(mm|cm|m|km)\b",
    re.IGNORECASE,
)

TECH_PARAM_PATTERNS: List[Tuple[str, re.Pattern[str], str]] = [
    ("design_speed", re.compile(r"design\s+speed\s*[:=\-]?\s*(\d+(?:\.\d+)?)\s*(kmph|km/h)", re.IGNORECASE), "kmph"),
    ("carriageway_width", re.compile(r"carriageway\s+width\s*[:=\-]?\s*(\d+(?:\.\d+)?)\s*(m|mm)", re.IGNORECASE), "m"),
    ("formation_width", re.compile(r"formation\s+width\s*[:=\-]?\s*(\d+(?:\.\d+)?)\s*(m|mm)", re.IGNORECASE), "m"),
    ("vertical_clearance", re.compile(r"(?:vertical\s+)?clearance\s*[:=\-]?\s*(\d+(?:\.\d+)?)\s*(m|mm)", re.IGNORECASE), "m"),
    ("design_cbr", re.compile(r"(?:design\s+)?(?:subgrade\s+)?cbr\s*[:=\-]?\s*(\d+(?:\.\d+)?)\s*(%)", re.IGNORECASE), "%"),
    ("camber", re.compile(r"camber\s*[:=\-]?\s*(\d+(?:\.\d+)?)\s*(%)", re.IGNORECASE), "%"),
    ("pavement_crust", re.compile(r"(?:total\s+)?(?:pavement\s+)?(?:crust\s+)?thickness\s*[:=\-]?\s*(\d+(?:\.\d+)?)\s*(mm)", re.IGNORECASE), "mm"),
]

SURVEY_GEOTECH_PATTERNS: List[Tuple[str, re.Pattern[str], str]] = [
    ("traffic_pcu", re.compile(r"(?:design\s+)?traffic\s*(?:volume)?\s*[:=\-]?\s*(\d+(?:,\d{3})*(?:\.\d+)?)\s*(pcu(?:/day)?)", re.IGNORECASE), "PCU/day"),
    ("traffic_adt", re.compile(r"\badt\s*[:=\-]?\s*(\d+(?:,\d{3})*(?:\.\d+)?)\s*(vehicles(?:/day)?|veh/day)?", re.IGNORECASE), "veh/day"),
    ("hfl", re.compile(r"\bhfl\s*[:=\-]?\s*(\d+(?:\.\d+)?)\s*(m|RL)", re.IGNORECASE), "m"),
    ("safe_bearing_capacity", re.compile(r"(?:safe\s+bearing\s+capacity|sbc)\s*[:=\-]?\s*(\d+(?:\.\d+)?)\s*(kpa|t/m2|kn/m2)", re.IGNORECASE), "kPa"),
]


def normalize_structure_id(raw_id: str) -> str:
    cleaned = re.sub(r"\s+", " ", raw_id.strip().upper())
    m = re.search(r"\b([A-Z]{1,4}[-\s]?\d{1,3}[A-Z]?)\b", cleaned)
    if m:
        token = m.group(1).replace(" ", "-")
        if "-" not in token:
            alpha = re.match(r"([A-Z]+)(\d+[A-Z]?)", token)
            if alpha:
                token = f"{alpha.group(1)}-{alpha.group(2)}"
        return token
    return cleaned


def normalize_chainage_meters(km_part: str, m_part: str) -> float:
    return float(int(km_part) * 1000 + float(m_part))


def normalize_unit(unit: str) -> str:
    u = unit.lower().strip()
    mapping = {
        "m³": "m3",
        "cum": "m3",
        "cu.m": "m3",
        "cu.m.": "m3",
        "m²": "sqm",
        "sq.m": "sqm",
        "sq.m.": "sqm",
        "m2": "sqm",
        "tonnes": "MT",
        "tonne": "MT",
        "mt": "MT",
        "km/h": "kmph",
        "kmph": "kmph",
        "nos.": "nos",
        "no": "nos",
        "rmt": "rm",
    }
    return mapping.get(u, u)


def normalize_length_to_m(val: float, unit: str) -> float:
    u = unit.lower().strip()
    if u == "mm":
        return round(val / 1000.0, 4)
    if u == "cm":
        return round(val / 100.0, 4)
    if u == "km":
        return round(val * 1000.0, 4)
    return round(val, 4)


def _find_nearest_structure_id(text: str) -> Optional[str]:
    cleaned_text = DRAWING_REF_RE.sub(" ", text)
    m = STRUCTURE_ID_RE.search(cleaned_text)
    if not m:
        return None
    raw = m.group(1) or m.group(2)
    return normalize_structure_id(raw)


def _find_drawing_ref(text: str) -> Optional[str]:
    m = DRAWING_REF_RE.search(text)
    return m.group(1).upper() if m else None


def extract_entities_from_page(
    project_id: str,
    document_id: str,
    page_number: int,
    section_title: Optional[str],
    text_content: str,
    tables_json: List[Dict[str, Any]],
    extraction_method: str = "native",
    ocr_confidence: Optional[float] = None,
) -> List[Dict[str, Any]]:
    """
    Extract structured highway DPR entities from page text and extracted tables.
    Preserves raw value, normalized value, provenance, and confidence.
    """
    entities: List[Dict[str, Any]] = []
    seen_keys = set()
    is_experimental = extraction_method in {"ocr", "ocr_unavailable", "image_only"}
    conf_scale = (ocr_confidence or 0.72) if extraction_method == "ocr" else 1.0

    def add_entity(item: Dict[str, Any]) -> None:
        if is_experimental:
            item["confidence"] = round(min(item["confidence"], max(0.45, conf_scale * item["confidence"])), 2)
            item.setdefault("metadata_json", {})["experimental"] = True
            item["metadata_json"]["extraction_method"] = extraction_method
        dedup_key = (
            item["entity_type"],
            item.get("subject_key"),
            item.get("attribute_name"),
            item["raw_value"],
            item["page_number"],
            item.get("table_ref"),
        )
        if dedup_key not in seen_keys:
            seen_keys.add(dedup_key)
            entities.append(item)

    raw_lines = [ln.strip() for ln in text_content.splitlines() if ln.strip()]
    merged_segments: List[str] = []
    for ln in raw_lines:
        if (
            merged_segments
            and not merged_segments[-1].endswith((".", ":", ";", "|"))
            and not re.match(r"^(Bridge|Structure|Design|Carriageway|Formation|Vertical|Drawing|\d+\.)", ln, re.IGNORECASE)
        ):
            merged_segments[-1] = f"{merged_segments[-1]} {ln}"
        else:
            merged_segments.append(ln)

    current_subject: Optional[str] = None
    for stripped in merged_segments:
        if not stripped:
            continue
        line_struct = _find_nearest_structure_id(stripped)
        if line_struct:
            current_subject = line_struct
        line_drg = _find_drawing_ref(stripped)

        # Highway number
        for hm in HIGHWAY_RE.finditer(stripped):
            hwy = re.sub(r"\s+", "-", hm.group(1).upper())
            add_entity({
                "project_id": project_id,
                "document_id": document_id,
                "page_number": page_number,
                "section": section_title,
                "table_ref": None,
                "drawing_ref": line_drg,
                "entity_type": "highway_number",
                "subject_key": "PROJECT_HIGHWAY",
                "attribute_name": "highway_number",
                "raw_value": hwy,
                "normalized_value": None,
                "unit": None,
                "snippet": stripped[:350],
                "confidence": 0.92,
                "metadata_json": {},
            })

        # Start and end chainage ranges (project section)
        for crm in CHAINAGE_RANGE_RE.finditer(stripped):
            ch_start = crm.group(1).replace(" ", "")
            ch_end = crm.group(2).replace(" ", "")
            s_m = CHAINAGE_RE.search(ch_start)
            e_m = CHAINAGE_RE.search(ch_end)
            if s_m and e_m:
                add_entity({
                    "project_id": project_id,
                    "document_id": document_id,
                    "page_number": page_number,
                    "section": section_title,
                    "table_ref": None,
                    "drawing_ref": line_drg,
                    "entity_type": "start_chainage",
                    "subject_key": "PROJECT_SECTION",
                    "attribute_name": "start_chainage",
                    "raw_value": ch_start,
                    "normalized_value": normalize_chainage_meters(s_m.group(1), s_m.group(2)),
                    "unit": "m",
                    "snippet": stripped[:350],
                    "confidence": 0.91,
                    "metadata_json": {},
                })
                add_entity({
                    "project_id": project_id,
                    "document_id": document_id,
                    "page_number": page_number,
                    "section": section_title,
                    "table_ref": None,
                    "drawing_ref": line_drg,
                    "entity_type": "end_chainage",
                    "subject_key": "PROJECT_SECTION",
                    "attribute_name": "end_chainage",
                    "raw_value": ch_end,
                    "normalized_value": normalize_chainage_meters(e_m.group(1), e_m.group(2)),
                    "unit": "m",
                    "snippet": stripped[:350],
                    "confidence": 0.91,
                    "metadata_json": {},
                })

        if line_struct:
            add_entity({
                "project_id": project_id,
                "document_id": document_id,
                "page_number": page_number,
                "section": section_title,
                "table_ref": None,
                "drawing_ref": line_drg,
                "entity_type": "structure_id",
                "subject_key": line_struct,
                "attribute_name": "presence",
                "raw_value": line_struct,
                "normalized_value": None,
                "unit": None,
                "snippet": stripped[:350],
                "confidence": 0.92,
                "metadata_json": {},
            })

        # Chainages
        for cm in CHAINAGE_RE.finditer(stripped):
            raw_ch = f"{cm.group(1)}+{cm.group(2)}"
            meters = normalize_chainage_meters(cm.group(1), cm.group(2))
            subj = line_struct or current_subject
            add_entity({
                "project_id": project_id,
                "document_id": document_id,
                "page_number": page_number,
                "section": section_title,
                "table_ref": None,
                "drawing_ref": line_drg,
                "entity_type": "chainage",
                "subject_key": subj,
                "attribute_name": "chainage",
                "raw_value": raw_ch,
                "normalized_value": meters,
                "unit": "m",
                "snippet": stripped[:350],
                "confidence": 0.94 if subj else 0.86,
                "metadata_json": {},
            })

        # Span arrangement (e.g. 5 x 25.0 m)
        for sm in SPAN_ARRANGEMENT_RE.finditer(stripped):
            cnt = int(sm.group(1))
            span_len = float(sm.group(2))
            unit = (sm.group(3) or "m").lower()
            total_span_m = normalize_length_to_m(cnt * span_len, unit)
            subj = line_struct or current_subject
            if subj:
                add_entity({
                    "project_id": project_id,
                    "document_id": document_id,
                    "page_number": page_number,
                    "section": section_title,
                    "table_ref": None,
                    "drawing_ref": line_drg,
                    "entity_type": "span_detail",
                    "subject_key": subj,
                    "attribute_name": "span_arrangement",
                    "raw_value": f"{cnt} x {sm.group(2)} {unit}",
                    "normalized_value": total_span_m,
                    "unit": "m",
                    "snippet": stripped[:350],
                    "confidence": 0.91,
                    "metadata_json": {"span_count": cnt, "span_length": span_len},
                })

        # Dimensions
        for dm in DIMENSION_RE.finditer(stripped):
            attr_raw = dm.group(1).lower()
            attr_norm = (
                "length"
                if "length" in attr_raw
                else (
                    "width"
                    if "width" in attr_raw
                    else ("clearance" if "clearance" in attr_raw or "height" in attr_raw else attr_raw.replace(" ", "_"))
                )
            )
            val = float(dm.group(2).replace(",", ""))
            unit = dm.group(3).lower()
            norm_m = normalize_length_to_m(val, unit)
            subj = line_struct or current_subject
            add_entity({
                "project_id": project_id,
                "document_id": document_id,
                "page_number": page_number,
                "section": section_title,
                "table_ref": None,
                "drawing_ref": line_drg,
                "entity_type": "dimension",
                "subject_key": subj,
                "attribute_name": attr_norm,
                "raw_value": f"{dm.group(2)} {unit}",
                "normalized_value": norm_m,
                "unit": "m",
                "snippet": stripped[:350],
                "confidence": 0.91 if subj else 0.82,
                "metadata_json": {"raw_attribute": attr_raw},
            })

        # Technical parameters
        for param_name, pattern, target_unit in TECH_PARAM_PATTERNS:
            for pm in pattern.finditer(stripped):
                val = float(pm.group(1))
                unit = pm.group(2)
                norm_val = normalize_length_to_m(val, unit) if target_unit == "m" else val
                add_entity({
                    "project_id": project_id,
                    "document_id": document_id,
                    "page_number": page_number,
                    "section": section_title,
                    "table_ref": None,
                    "drawing_ref": line_drg,
                    "entity_type": "technical_parameter",
                    "subject_key": param_name,
                    "attribute_name": param_name,
                    "raw_value": f"{pm.group(1)} {unit}",
                    "normalized_value": norm_val,
                    "unit": target_unit,
                    "snippet": stripped[:350],
                    "confidence": 0.90,
                    "metadata_json": {},
                })

        # Survey & geotechnical parameters
        for param_name, pattern, target_unit in SURVEY_GEOTECH_PATTERNS:
            for pm in pattern.finditer(stripped):
                val = float(pm.group(1).replace(",", ""))
                unit = pm.group(2) or target_unit
                add_entity({
                    "project_id": project_id,
                    "document_id": document_id,
                    "page_number": page_number,
                    "section": section_title,
                    "table_ref": None,
                    "drawing_ref": line_drg,
                    "entity_type": "survey_parameter",
                    "subject_key": param_name,
                    "attribute_name": param_name,
                    "raw_value": f"{pm.group(1)} {unit}".strip(),
                    "normalized_value": val,
                    "unit": target_unit,
                    "snippet": stripped[:350],
                    "confidence": 0.88,
                    "metadata_json": {},
                })

        # Drawing references & revisions
        if line_drg:
            add_entity({
                "project_id": project_id,
                "document_id": document_id,
                "page_number": page_number,
                "section": section_title,
                "table_ref": None,
                "drawing_ref": line_drg,
                "entity_type": "drawing_ref",
                "subject_key": line_struct or line_drg,
                "attribute_name": "drawing_reference",
                "raw_value": line_drg,
                "normalized_value": None,
                "unit": None,
                "snippet": stripped[:350],
                "confidence": 0.93,
                "metadata_json": {},
            })
            rev_m = DRAWING_REV_RE.search(stripped)
            if rev_m:
                add_entity({
                    "project_id": project_id,
                    "document_id": document_id,
                    "page_number": page_number,
                    "section": section_title,
                    "table_ref": None,
                    "drawing_ref": line_drg,
                    "entity_type": "drawing_revision",
                    "subject_key": line_drg,
                    "attribute_name": "revision",
                    "raw_value": f"Rev {rev_m.group(1).upper()}",
                    "normalized_value": None,
                    "unit": None,
                    "snippet": stripped[:350],
                    "confidence": 0.90,
                    "metadata_json": {},
                })

    # 2. Structured table extraction
    for tbl in tables_json:
        table_ref = tbl.get("table_number", "Table")
        tbl_conf = float(tbl.get("confidence", 0.92))
        rows = tbl.get("rows", [])
        if len(rows) < 2:
            continue

        headers = [h.lower().strip() for h in rows[0]]
        col_map: Dict[str, int] = {}
        for idx, h in enumerate(headers):
            if any(k in h for k in ["structure", "bridge", "id", "culvert"]):
                col_map.setdefault("structure", idx)
            if any(k in h for k in ["chainage", "km", "location"]):
                col_map.setdefault("chainage", idx)
            if "span" in h:
                col_map.setdefault("span", idx)
            if "length" in h:
                col_map.setdefault("length", idx)
            if "width" in h:
                col_map.setdefault("width", idx)
            if "clearance" in h or "height" in h:
                col_map.setdefault("clearance", idx)
            if any(k in h for k in ["item no", "boq", "code", "sl"]):
                col_map.setdefault("item_code", idx)
            if any(k in h for k in ["description", "particulars", "item description"]):
                col_map.setdefault("description", idx)
            if any(k in h for k in ["qty", "quantity"]):
                col_map.setdefault("quantity", idx)
            if "unit" in h and "rate" not in h:
                col_map.setdefault("unit", idx)
            if "rate" in h:
                col_map.setdefault("rate", idx)
            if any(k in h for k in ["amount", "cost", "total"]):
                col_map.setdefault("amount", idx)
            if any(k in h for k in ["drawing", "gad", "drg"]):
                col_map.setdefault("drawing", idx)

        for r_idx, row in enumerate(rows[1:], start=2):
            row_text = " | ".join(c for c in row if c)
            if not row_text:
                continue

            # Detect subtotal / grand total rows in BOQ or Cost Estimate
            lower_row = row_text.lower()
            if any(k in lower_row for k in ["grand total", "total civil cost", "sub total", "subtotal"]):
                nums = re.findall(r"(\d+(?:,\d{2,3})*(?:\.\d+)?)", row_text)
                if nums:
                    total_val = float(nums[-1].replace(",", ""))
                    add_entity({
                        "project_id": project_id,
                        "document_id": document_id,
                        "page_number": page_number,
                        "section": section_title,
                        "table_ref": table_ref,
                        "drawing_ref": None,
                        "entity_type": "cost_total",
                        "subject_key": "GRAND_TOTAL" if "grand" in lower_row else "SUBTOTAL",
                        "attribute_name": "total_amount",
                        "raw_value": f"INR {nums[-1]}",
                        "normalized_value": total_val,
                        "unit": "INR",
                        "snippet": f"Row {r_idx} ({table_ref}): {row_text[:320]}",
                        "confidence": round(min(0.95, tbl_conf), 2),
                        "metadata_json": {"row_index": r_idx},
                    })
                continue

            row_struct = None
            if "structure" in col_map and col_map["structure"] < len(row):
                cell_val = row[col_map["structure"]].strip()
                if cell_val and cell_val.lower() not in {"-", "na", "n/a", "nil"}:
                    row_struct = normalize_structure_id(cell_val)
            if not row_struct:
                row_struct = _find_nearest_structure_id(row_text)

            row_drg = None
            if "drawing" in col_map and col_map["drawing"] < len(row):
                row_drg = _find_drawing_ref(row[col_map["drawing"]])
            if not row_drg:
                row_drg = _find_drawing_ref(row_text)

            if row_struct:
                add_entity({
                    "project_id": project_id,
                    "document_id": document_id,
                    "page_number": page_number,
                    "section": section_title,
                    "table_ref": table_ref,
                    "drawing_ref": row_drg,
                    "entity_type": "structure_id",
                    "subject_key": row_struct,
                    "attribute_name": "presence",
                    "raw_value": row_struct,
                    "normalized_value": None,
                    "unit": None,
                    "snippet": f"Row {r_idx} ({table_ref}): {row_text[:320]}",
                    "confidence": round(min(0.96, tbl_conf), 2),
                    "metadata_json": {"row_index": r_idx, "headers": rows[0]},
                })
                if "drawing" in col_map and col_map["drawing"] < len(row):
                    drg_cell = row[col_map["drawing"]].strip()
                    if drg_cell.lower() in {"", "-", "na", "n/a", "tbd", "missing"}:
                        add_entity({
                            "project_id": project_id,
                            "document_id": document_id,
                            "page_number": page_number,
                            "section": section_title,
                            "table_ref": table_ref,
                            "drawing_ref": None,
                            "entity_type": "missing_field",
                            "subject_key": row_struct,
                            "attribute_name": "drawing_reference",
                            "raw_value": drg_cell or "BLANK",
                            "normalized_value": None,
                            "unit": None,
                            "snippet": f"Row {r_idx} ({table_ref}): {row_text[:320]}",
                            "confidence": 0.92,
                            "metadata_json": {"row_index": r_idx},
                        })

            if "chainage" in col_map and col_map["chainage"] < len(row):
                ch_cell = row[col_map["chainage"]].strip()
                cm = CHAINAGE_RE.search(ch_cell)
                if cm:
                    raw_ch = f"{cm.group(1)}+{cm.group(2)}"
                    add_entity({
                        "project_id": project_id,
                        "document_id": document_id,
                        "page_number": page_number,
                        "section": section_title,
                        "table_ref": table_ref,
                        "drawing_ref": row_drg,
                        "entity_type": "chainage",
                        "subject_key": row_struct,
                        "attribute_name": "chainage",
                        "raw_value": raw_ch,
                        "normalized_value": normalize_chainage_meters(cm.group(1), cm.group(2)),
                        "unit": "m",
                        "snippet": f"Row {r_idx} ({table_ref}): {row_text[:320]}",
                        "confidence": round(min(0.97, tbl_conf), 2),
                        "metadata_json": {"row_index": r_idx},
                    })
                elif row_struct and ch_cell.lower() in {"", "-", "na", "n/a", "tbd", "missing"}:
                    add_entity({
                        "project_id": project_id,
                        "document_id": document_id,
                        "page_number": page_number,
                        "section": section_title,
                        "table_ref": table_ref,
                        "drawing_ref": row_drg,
                        "entity_type": "missing_field",
                        "subject_key": row_struct,
                        "attribute_name": "chainage",
                        "raw_value": ch_cell or "BLANK",
                        "normalized_value": None,
                        "unit": None,
                        "snippet": f"Row {r_idx} ({table_ref}): {row_text[:320]}",
                        "confidence": 0.93,
                        "metadata_json": {"row_index": r_idx},
                    })

            if "span" in col_map and col_map["span"] < len(row) and row_struct:
                sp_cell = row[col_map["span"]].strip()
                sm = SPAN_ARRANGEMENT_RE.search(sp_cell)
                if sm:
                    cnt = int(sm.group(1))
                    sp_l = float(sm.group(2))
                    unit = (sm.group(3) or "m").lower()
                    add_entity({
                        "project_id": project_id,
                        "document_id": document_id,
                        "page_number": page_number,
                        "section": section_title,
                        "table_ref": table_ref,
                        "drawing_ref": row_drg,
                        "entity_type": "span_detail",
                        "subject_key": row_struct,
                        "attribute_name": "span_arrangement",
                        "raw_value": sp_cell,
                        "normalized_value": normalize_length_to_m(cnt * sp_l, unit),
                        "unit": "m",
                        "snippet": f"Row {r_idx} ({table_ref}): {row_text[:320]}",
                        "confidence": 0.94,
                        "metadata_json": {"row_index": r_idx},
                    })
                elif sp_cell.lower() in {"", "-", "na", "n/a", "tbd", "missing"}:
                    add_entity({
                        "project_id": project_id,
                        "document_id": document_id,
                        "page_number": page_number,
                        "section": section_title,
                        "table_ref": table_ref,
                        "drawing_ref": row_drg,
                        "entity_type": "missing_field",
                        "subject_key": row_struct,
                        "attribute_name": "span_arrangement",
                        "raw_value": sp_cell or "BLANK",
                        "normalized_value": None,
                        "unit": None,
                        "snippet": f"Row {r_idx} ({table_ref}): {row_text[:320]}",
                        "confidence": 0.91,
                        "metadata_json": {"row_index": r_idx},
                    })

            for dim_attr in ("length", "width", "clearance"):
                if dim_attr in col_map and col_map[dim_attr] < len(row):
                    dim_cell = row[col_map[dim_attr]].strip()
                    num_m = re.search(r"(-?\d+(?:,\d{3})*(?:\.\d+)?)\s*(mm|cm|m|km)?", dim_cell, re.IGNORECASE)
                    if num_m and row_struct:
                        val = float(num_m.group(1).replace(",", ""))
                        unit = (num_m.group(2) or "m").lower()
                        add_entity({
                            "project_id": project_id,
                            "document_id": document_id,
                            "page_number": page_number,
                            "section": section_title,
                            "table_ref": table_ref,
                            "drawing_ref": row_drg,
                            "entity_type": "dimension",
                            "subject_key": row_struct,
                            "attribute_name": dim_attr,
                            "raw_value": f"{num_m.group(1)} {unit}",
                            "normalized_value": normalize_length_to_m(val, unit),
                            "unit": "m",
                            "snippet": f"Row {r_idx} ({table_ref}): {row_text[:320]}",
                            "confidence": round(min(0.96, tbl_conf), 2),
                            "metadata_json": {"row_index": r_idx},
                        })
                    elif row_struct and dim_cell.lower() in {"", "-", "na", "n/a", "tbd", "missing"}:
                        add_entity({
                            "project_id": project_id,
                            "document_id": document_id,
                            "page_number": page_number,
                            "section": section_title,
                            "table_ref": table_ref,
                            "drawing_ref": row_drg,
                            "entity_type": "missing_field",
                            "subject_key": row_struct,
                            "attribute_name": dim_attr,
                            "raw_value": dim_cell or "BLANK",
                            "normalized_value": None,
                            "unit": None,
                            "snippet": f"Row {r_idx} ({table_ref}): {row_text[:320]}",
                            "confidence": 0.93,
                            "metadata_json": {"row_index": r_idx},
                        })

            item_code = row[col_map["item_code"]].strip() if "item_code" in col_map and col_map["item_code"] < len(row) else ""
            desc_text = row[col_map["description"]].strip() if "description" in col_map and col_map["description"] < len(row) else ""
            unit_cell = row[col_map["unit"]].strip() if "unit" in col_map and col_map["unit"] < len(row) else ""
            subj_key = item_code.upper() if item_code else re.sub(r"\W+", "_", desc_text.upper())[:48]

            if "quantity" in col_map and col_map["quantity"] < len(row):
                qty_cell = row[col_map["quantity"]].strip()
                q_match = re.search(r"(\d+(?:,\d{3})*(?:\.\d+)?)", qty_cell)
                if q_match and (item_code or desc_text):
                    qty_val = float(q_match.group(1).replace(",", ""))
                    norm_unit = normalize_unit(unit_cell) if unit_cell else "unit"
                    add_entity({
                        "project_id": project_id,
                        "document_id": document_id,
                        "page_number": page_number,
                        "section": section_title,
                        "table_ref": table_ref,
                        "drawing_ref": row_drg,
                        "entity_type": "quantity",
                        "subject_key": subj_key,
                        "attribute_name": desc_text[:80] or "quantity",
                        "raw_value": f"{q_match.group(1)} {norm_unit}".strip(),
                        "normalized_value": qty_val,
                        "unit": norm_unit,
                        "snippet": f"Row {r_idx} ({table_ref}): {row_text[:320]}",
                        "confidence": round(min(0.96, tbl_conf), 2),
                        "metadata_json": {"item_code": item_code, "description": desc_text, "row_index": r_idx},
                    })

            if "rate" in col_map and col_map["rate"] < len(row):
                rate_cell = row[col_map["rate"]].strip()
                r_match = re.search(r"(\d+(?:,\d{2,3})*(?:\.\d+)?)", rate_cell)
                if r_match and (item_code or desc_text):
                    rate_val = float(r_match.group(1).replace(",", ""))
                    add_entity({
                        "project_id": project_id,
                        "document_id": document_id,
                        "page_number": page_number,
                        "section": section_title,
                        "table_ref": table_ref,
                        "drawing_ref": row_drg,
                        "entity_type": "unit_rate",
                        "subject_key": subj_key,
                        "attribute_name": desc_text[:80] or "unit_rate",
                        "raw_value": f"INR {r_match.group(1)}",
                        "normalized_value": rate_val,
                        "unit": "INR",
                        "snippet": f"Row {r_idx} ({table_ref}): {row_text[:320]}",
                        "confidence": round(min(0.94, tbl_conf), 2),
                        "metadata_json": {"item_code": item_code, "description": desc_text, "row_index": r_idx},
                    })

            if "amount" in col_map and col_map["amount"] < len(row):
                amt_cell = row[col_map["amount"]].strip()
                c_match = re.search(r"(\d+(?:,\d{2,3})*(?:\.\d+)?)", amt_cell)
                if c_match and (item_code or desc_text):
                    cost_val = float(c_match.group(1).replace(",", ""))
                    add_entity({
                        "project_id": project_id,
                        "document_id": document_id,
                        "page_number": page_number,
                        "section": section_title,
                        "table_ref": table_ref,
                        "drawing_ref": row_drg,
                        "entity_type": "cost",
                        "subject_key": subj_key,
                        "attribute_name": desc_text[:80] or "amount",
                        "raw_value": f"INR {c_match.group(1)}",
                        "normalized_value": cost_val,
                        "unit": "INR",
                        "snippet": f"Row {r_idx} ({table_ref}): {row_text[:320]}",
                        "confidence": round(min(0.93, tbl_conf), 2),
                        "metadata_json": {"item_code": item_code, "description": desc_text, "row_index": r_idx},
                    })

    return entities
