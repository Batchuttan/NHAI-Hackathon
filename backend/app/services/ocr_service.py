import importlib
import io
import re
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image

from app.config import get_settings
from app.utils.logging import logger

settings = get_settings()

_pytesseract: Optional[Any] = None
try:
    _pytesseract = importlib.import_module("pytesseract")
except ImportError:  # pragma: no cover
    _pytesseract = None

_rapidocr_cls: Optional[Any] = None
_rapidocr_instance: Optional[Any] = None
try:
    _rapidocr_mod = importlib.import_module("rapidocr_onnxruntime")
    _rapidocr_cls = getattr(_rapidocr_mod, "RapidOCR", None)
except ImportError:  # pragma: no cover
    _rapidocr_cls = None


def _get_rapidocr() -> Optional[Any]:
    global _rapidocr_instance
    if _rapidocr_cls is None:
        return None
    if _rapidocr_instance is None:
        _rapidocr_instance = _rapidocr_cls()
    return _rapidocr_instance


def _find_tesseract_executable() -> Optional[str]:
    if _pytesseract is None:
        return None
    configured = (settings.TESSERACT_CMD or "").strip()
    if configured:
        cmd_path = Path(configured)
        if cmd_path.is_file():
            _pytesseract.pytesseract.tesseract_cmd = str(cmd_path)
            return str(cmd_path)
        return None

    detected = shutil.which("tesseract")
    if detected:
        return detected

    for candidate in (
        Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
        Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
        Path.home() / "AppData" / "Local" / "Programs" / "Tesseract-OCR" / "tesseract.exe",
    ):
        if candidate.is_file():
            _pytesseract.pytesseract.tesseract_cmd = str(candidate)
            return str(candidate)
    return None


def get_ocr_status() -> Dict[str, Any]:
    """Inspect Tesseract and RapidOCR ONNX availability."""
    tess_exec = _find_tesseract_executable()
    if tess_exec:
        return {
            "available": True,
            "engine": "tesseract",
            "executable": tess_exec,
            "reason": "Native Tesseract OCR verified.",
        }

    if _rapidocr_cls is not None:
        return {
            "available": True,
            "engine": "rapidocr_onnxruntime",
            "executable": "rapidocr-onnxruntime (ONNX)",
            "reason": "Tesseract binary not installed; RapidOCR ONNX engine active for scanned PDFs and images.",
        }

    return {
        "available": False,
        "engine": None,
        "executable": None,
        "reason": "Neither Tesseract executable nor RapidOCR is available (native text & table extraction active).",
    }


def is_ocr_available() -> bool:
    return bool(get_ocr_status()["available"])


def _preprocess_for_ocr(img: Image.Image) -> Image.Image:
    """Normalize color mode and upscale low-resolution scans (< 1200 px wide)."""
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    elif img.mode == "L":
        img = img.convert("RGB")

    w, _h = img.size
    if w > 0 and w < 1200:
        scale = min(2.5, 1400.0 / float(w))
        img = img.resize((int(w * scale), int(img.height * scale)), Image.Resampling.LANCZOS)
    return img


def _run_tesseract(img: Image.Image) -> Tuple[str, Optional[float]]:
    assert _pytesseract is not None
    if img.width >= 300 and img.height >= 300:
        try:
            osd = _pytesseract.image_to_osd(img)
            rot_match = re.search(r"Rotate:\s*(\d+)", str(osd))
            if rot_match:
                angle = int(rot_match.group(1))
                if angle in (90, 180, 270):
                    img = img.rotate(-angle, expand=True)
        except Exception:
            pass

    data = _pytesseract.image_to_data(img, output_type=_pytesseract.Output.DICT)
    words: List[str] = []
    confs: List[float] = []
    for txt, conf in zip(data.get("text", []), data.get("conf", [])):
        cleaned = (txt or "").strip()
        if cleaned:
            words.append(cleaned)
        try:
            c_val = float(conf)
            if c_val >= 0:
                confs.append(c_val)
        except (TypeError, ValueError):
            pass
    avg_conf = round(sum(confs) / len(confs) / 100.0, 3) if confs else None
    return " ".join(words), avg_conf


def _run_rapidocr(img: Image.Image) -> Tuple[str, Optional[float]]:
    engine = _get_rapidocr()
    if engine is None:
        return "", None
    result, _ = engine(np.array(img))
    if not result:
        # Try 90/270 degree rotation fallback for rotated scans
        for rot in (90, 270):
            rot_img = img.rotate(rot, expand=True)
            rot_res, _ = engine(np.array(rot_img))
            if rot_res and len(rot_res) > 0:
                result = rot_res
                break
    if not result:
        return "", None

    lines: List[str] = []
    confs: List[float] = []
    for item in result:
        if len(item) >= 3:
            text_val = str(item[1]).strip()
            if text_val:
                lines.append(text_val)
            try:
                confs.append(float(item[2]))
            except (TypeError, ValueError):
                pass
    avg_conf = round(sum(confs) / len(confs), 3) if confs else None
    return "\n".join(lines), avg_conf


def ocr_image_bytes(image_bytes: bytes) -> Tuple[str, Optional[float], str]:
    """Run real OCR (Tesseract if available, otherwise RapidOCR ONNX); returns explicit status."""
    status = get_ocr_status()
    if not status["available"]:
        return "", None, "ocr_unavailable"

    try:
        with Image.open(io.BytesIO(image_bytes)) as raw_img:
            img = _preprocess_for_ocr(raw_img)
            if status["engine"] == "tesseract":
                txt, conf = _run_tesseract(img)
            else:
                txt, conf = _run_rapidocr(img)
        return txt, conf, "ocr"
    except Exception as exc:
        logger.warning(f"OCR execution failed: {exc}")
        return "", None, "ocr_error"
