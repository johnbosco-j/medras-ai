"""
MEDRAS Document Intelligence 2.0 pipeline:
- Hybrid PDF extraction: pdfplumber spatial text and tables + PDFium rendering + mixed-page detection
- Scanned PDF & Image (JPEG/PNG) OCR: 300 DPI rendering, orientation/deskew/denoise/contrast preprocessing,
  multi-pass Tesseract with bounding boxes and layout clustering
- General laboratory analyte, prescription, discharge summary, and bill extraction using the Medical Terminology Registry
- Strict provenance (page, bounding box, source snippet, extraction engine) & prompt-injection/handwriting safeguards
"""
from __future__ import annotations

import hashlib
import json
import re
from contextlib import closing
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pypdfium2 as pdfium
from dateutil import parser as date_parser
from PIL import Image

from app.core.config import get_settings
from app.services.document.preprocessing import (
    LineWithBox,
    OcrPassResult,
    ocr_engine_capabilities,
    preprocess_image_for_ocr_v2,
    run_multi_pass_ocr,
)
from app.services.document.vision_adapter import reconstruct_tables
from app.services.retrieval.terminology import (
    CANONICAL_SYNONYM_MAP,
    MedicalConcept,
    canonicalize_metric,
    slugify_metric,
)
from app.services.safety.bill_audit import audit_bill_items
from app.services.safety.nijam_shield import detect_prompt_injection

try:
    import pdfplumber
except ImportError:
    pdfplumber = None  # type: ignore

try:
    import pytesseract
except ImportError:
    pytesseract = None  # type: ignore

try:
    from medras_intelligence.extraction import normalize_date as sdk_normalize_date
    from medras_intelligence.image_quality import assess_document_quality as sdk_assess_quality
    HAS_SDK_INGEST = True
except ImportError:
    HAS_SDK_INGEST = False
    sdk_normalize_date = None  # type: ignore
    sdk_assess_quality = None  # type: ignore


# Backwards-compatible alias exported to callers/tests
CANONICAL_METRICS: Dict[str, str] = CANONICAL_SYNONYM_MAP

# Broad laboratory unit pattern supporting conventional, SI, Indian, and hematology units
UNIT_PATTERN = (
    r"g/dL|g/L|mg/dL|mg/L|ug/dL|ug/L|mcg/dL|mcg/L|ng/dL|ng/mL|ng/L|pg/mL|pg|fL|mmol/L|mmol/mol|umol/L|"
    r"pmol/L|nmol/L|mEq/L|mIU/L|uIU/mL|mU/L|IU/mL|IU/L|U/L|K/uL|M/uL|"
    r"10\^[0-9]+/uL|million/uL|lakhs?/cumm|cells/cumm|cells/uL|cells/hpf|/cumm|/hpf|/uL|"
    r"mL/min(?:/1\.73\s*m2)?|mm/1st\s*hr|mm/hr|seconds|sec|ratio|%"
)

METADATA_NON_METRIC_PREFIXES = (
    "patient", "name", "age", "sex", "gender", "dob", "date", "report date", "reported",
    "collected", "received", "printed", "issued", "discharged", "admitted", "referred",
    "sample date", "collection date", "bill date", "discharge date",
    "doctor", "dr.", "physician", "consultant", "hospital", "clinic", "diagnostics", "laboratory",
    "lab no", "sample", "specimen", "uhid", "mrn", "visit", "page", "phone", "mobile",
    "email", "address", "pin", "invoice", "bill", "gst", "total bill", "total amount",
    "total payable", "total charges", "grand total", "subtotal", "amount",
    "qty", "quantity", "unit price", "rate", "follow", "next appointment", "rx",
    "tablet", "capsule", "take ", "signature", "verified by", "pathologist", "note",
    "synthetic", "interpretation", "comment", "method", "assay", "biological ref",
    "reference range", "test name", "investigation", "parameter", "observed value",
)

QUALITATIVE_VALUES = {
    "negative", "positive", "trace", "reactive", "non-reactive", "nonreactive",
    "detected", "not detected", "absent", "present", "nil", "normal", "reactive (weak)",
    "borderline", "equivocal",
}

MISSING_TOKENS = {"pending", "missing", "n/a", "na", "unavailable", "-", "—", "--"}


def is_tesseract_available() -> bool:
    return bool(ocr_engine_capabilities()["tesseract"]["available"])


def preprocess_image_for_ocr(img: Image.Image) -> Image.Image:
    """Backwards-compatible preprocessing wrapper returning enhanced grayscale PIL image."""
    enhanced, _, _ = preprocess_image_for_ocr_v2(img)
    return enhanced


def run_ocr_on_image(img: Image.Image) -> Tuple[str, float, str]:
    """Backwards-compatible OCR helper returning (text, confidence, engine_name)."""
    res = run_multi_pass_ocr(img)
    return res.raw_text.strip(), res.confidence, res.engine


def _lines_from_pdfplumber_words(page) -> List[LineWithBox]:
    """Reconstruct rows from positioned words and keep normalized page coordinates."""
    w = max(1.0, float(page.width))
    h = max(1.0, float(page.height))
    words = [
        (word["x0"], word["top"], word["x1"], word["bottom"], word["text"])
        for word in page.extract_words()
    ]
    sorted_words = sorted(words, key=lambda item: (round(item[1], 1), item[0]))
    bands: List[List[Tuple[float, float, float, float, str]]] = []
    for x0, y0, x1, y1, txt, *_ in sorted_words:
        t = (txt or "").strip()
        if not t:
            continue
        yc = (y0 + y1) / 2.0
        wh = max(6.0, y1 - y0)
        placed = False
        for band in bands:
            by = sum((b[1] + b[3]) / 2.0 for b in band) / len(band)
            if abs(yc - by) <= wh * 0.55:
                band.append((x0, y0, x1, y1, t))
                placed = True
                break
        if not placed:
            bands.append([(x0, y0, x1, y1, t)])

    lines: List[LineWithBox] = []
    for band in bands:
        band.sort(key=lambda b: b[0])
        parts: List[str] = []
        prev_x1: Optional[float] = None
        for x0, y0, x1, y1, txt in band:
            if prev_x1 is not None:
                gap = x0 - prev_x1
                if gap > max(14.0, w * 0.025):
                    parts.append(" | ")
                else:
                    parts.append(" ")
            parts.append(txt)
            prev_x1 = x1
        line_text = "".join(parts).strip()
        if not line_text:
            continue
        bx0 = min(b[0] for b in band) / w
        by0 = min(b[1] for b in band) / h
        bx1 = max(b[2] for b in band) / w
        by1 = max(b[3] for b in band) / h
        lines.append(
            LineWithBox(
                text=line_text,
                bbox={
                    "x0": round(bx0, 4),
                    "y0": round(by0, 4),
                    "x1": round(bx1, 4),
                    "y1": round(by1, 4),
                },
                confidence=0.97,
            )
        )
    return lines


def _extract_pdfplumber_tables(file_path: Path) -> Dict[int, List[List[List[str]]]]:
    """Extract structured tables keyed by 1-based page_number."""
    tables_by_page: Dict[int, List[List[List[str]]]] = {}
    if pdfplumber is None:
        return tables_by_page
    try:
        with pdfplumber.open(str(file_path)) as pdoc:
            for idx, pg in enumerate(pdoc.pages, start=1):
                raw_tables = pg.extract_tables() or []
                cleaned_tables: List[List[List[str]]] = []
                for tbl in raw_tables:
                    rows = [
                        [(cell or "").replace("\n", " ").strip() for cell in row]
                        for row in tbl
                        if row and any((c or "").strip() for c in row)
                    ]
                    if rows:
                        cleaned_tables.append(rows)
                if cleaned_tables:
                    tables_by_page[idx] = cleaned_tables
    except Exception:
        return {}
    return tables_by_page


def _render_pdf_page(page: pdfium.PdfPage, dpi: int) -> Image.Image:
    width, height = page.get_size()
    if width <= 0 or height <= 0 or max(width, height) > 10000:
        raise ValueError("PDF page dimensions exceed the supported reader limits.")
    scale = min(dpi / 72, (16_000_000 / (width * height)) ** 0.5)
    with closing(page.render(scale=scale)) as bitmap:
        return bitmap.to_pil().convert("RGB")


def extract_pages(file_path: Path, mime_type: str, previews_dir: Path, doc_id: str) -> List[Dict[str, Any]]:
    """
    Hybrid per-page extraction for PDF, JPEG, or PNG:
    - Detects embedded text, embedded images, and mixed PDF pages
    - Uses high-DPI (300 DPI) rendering + multi-pass OCR for scanned/mixed pages
    - Preserves line-level normalized bounding boxes & pdfplumber table rows
    """
    previews_dir.mkdir(parents=True, exist_ok=True)
    pages: List[Dict[str, Any]] = []

    if mime_type == "application/pdf":
        with pdfplumber.open(str(file_path)) as pdf, pdfium.PdfDocument(file_path) as renderer:
            if len(pdf.pages) != len(renderer) or len(renderer) > 40:
                raise ValueError("PDF page count exceeds the supported reader limits.")
            tables_by_page = _extract_pdfplumber_tables(file_path)
            for idx, page in enumerate(pdf.pages):
                page_num = idx + 1
                raw_embedded = (page.extract_text() or "").strip()
                has_embedded_text = len(raw_embedded) >= 20
                has_images = bool(page.images)
                is_mixed_page = has_embedded_text and has_images

                preview_path = previews_dir / f"{doc_id}_p{page_num}.png"
                with closing(renderer[idx]) as render_page:
                    preview = _render_pdf_page(render_page, 150)
                    preview.save(preview_path)
                    if not has_embedded_text or has_images:
                        ocr_img = _render_pdf_page(render_page, 300)

                embedded_lines = _lines_from_pdfplumber_words(page) if has_embedded_text else []
                page_tables = tables_by_page.get(page_num, [])

                if has_embedded_text and not has_images:
                    # Native digital PDF page: combine spatial text lines with plain text
                    spatial_text = "\n".join(ln.text for ln in embedded_lines) or raw_embedded
                    pages.append(
                        {
                            "page_number": page_num,
                            "raw_text": spatial_text,
                            "plain_text": raw_embedded,
                            "ocr_engine": "pdfplumber",
                            "confidence": 0.97,
                            "preview_image_path": str(preview_path),
                            "width": int(preview.width),
                            "height": int(preview.height),
                            "has_embedded_text": True,
                            "has_images": False,
                            "is_mixed_page": False,
                            "lines": [
                                {"text": ln.text, "bbox": ln.bbox, "confidence": ln.confidence}
                                for ln in embedded_lines
                            ],
                            "tables": page_tables,
                            "ocr_details": {"embedded_line_count": len(embedded_lines), "table_count": len(page_tables)},
                        }
                    )
                else:
                    # Scanned or mixed PDF page: render at 300 DPI and run multi-pass OCR
                    ocr_res: OcrPassResult = run_multi_pass_ocr(ocr_img)

                    if is_mixed_page:
                        # Combine embedded spatial lines + OCR lines avoiding exact duplicate text lines
                        seen_norm = {re.sub(r"\s+", " ", ln.text.lower()) for ln in embedded_lines}
                        merged_lines = [
                            {"text": ln.text, "bbox": ln.bbox, "confidence": ln.confidence}
                            for ln in embedded_lines
                        ]
                        for ocr_ln in ocr_res.lines:
                            norm = re.sub(r"\s+", " ", ocr_ln.text.lower())
                            if norm and norm not in seen_norm:
                                seen_norm.add(norm)
                                merged_lines.append(
                                    {"text": ocr_ln.text, "bbox": ocr_ln.bbox, "confidence": ocr_ln.confidence}
                                )
                        combined_text = "\n".join(item["text"] for item in merged_lines) or raw_embedded
                        conf = round(max(0.75, (0.97 + ocr_res.confidence) / 2.0), 3) if ocr_res.raw_text else 0.85
                        engine = f"hybrid_pdfplumber+{ocr_res.engine}"
                    else:
                        merged_lines = [
                            {"text": ln.text, "bbox": ln.bbox, "confidence": ln.confidence}
                            for ln in ocr_res.lines
                        ]
                        combined_text = ocr_res.raw_text.strip() or raw_embedded
                        conf = ocr_res.confidence if ocr_res.raw_text.strip() else 0.12
                        engine = ocr_res.engine

                    pages.append(
                        {
                            "page_number": page_num,
                            "raw_text": combined_text,
                            "plain_text": raw_embedded or combined_text,
                            "ocr_engine": engine,
                            "confidence": conf,
                            "preview_image_path": str(preview_path),
                            "width": int(ocr_img.width),
                            "height": int(ocr_img.height),
                            "has_embedded_text": has_embedded_text,
                            "has_images": has_images,
                            "is_mixed_page": is_mixed_page,
                            "lines": merged_lines,
                            "tables": page_tables,
                            "ocr_details": ocr_res.details,
                        }
                    )
    else:
        img = Image.open(file_path)
        preview_path = previews_dir / f"{doc_id}_p1.png"
        rgb_img = img.convert("RGB")
        rgb_img.save(str(preview_path), format="PNG")
        ocr_res = run_multi_pass_ocr(rgb_img)
        pages.append(
            {
                "page_number": 1,
                "raw_text": ocr_res.raw_text.strip(),
                "plain_text": ocr_res.raw_text.strip(),
                "ocr_engine": ocr_res.engine,
                "confidence": ocr_res.confidence if ocr_res.raw_text.strip() else 0.12,
                "preview_image_path": str(preview_path),
                "width": ocr_res.width,
                "height": ocr_res.height,
                "has_embedded_text": False,
                "has_images": True,
                "is_mixed_page": False,
                "lines": [
                    {"text": ln.text, "bbox": ln.bbox, "confidence": ln.confidence}
                    for ln in ocr_res.lines
                ],
                "tables": [],
                "ocr_details": ocr_res.details,
            }
        )
    return pages


def classify_document(full_text: str, filename: str) -> str:
    lower = (full_text + " " + filename).lower()
    if any(k in lower for k in ["discharge summary", "admitted", "discharged", "hospital course"]):
        return "discharge_summary"
    if any(
        k in lower
        for k in [
            "hemoglobin", "haemoglobin", "hba1c", "reference range", "biological ref",
            "lab report", "laboratory", "glucose", "creatinine", "blood urea", "urea",
            "bun", "lipid profile", "renal function", "liver function", "thyroid",
            "cbc", "biochemistry", "hematology", "urinalysis", "electrolytes",
        ]
    ):
        return "lab_report"
    if any(k in lower for k in ["rx", "prescription", "tablet", "capsule", "after breakfast", "before breakfast", "dosage", "sig:"]):
        return "prescription"
    if any(k in lower for k in ["bill", "invoice", "subtotal", "amount", "qty", "unit price", "charges", "gst", "grand total"]):
        return "medical_bill"
    if any(k in lower for k in ["insurance", "policy", "claim", "ayushman", "tpa"]):
        return "insurance"
    return "unknown"


def _clean_ocr_month_tokens(raw_date: str) -> str:
    """Repair common OCR 3-letter month misreads (e.g. 'Nev' -> 'Nov', '0ct' -> 'Oct') cleanly."""
    text = raw_date or ""
    subs = (
        (r"\b(?:nev|n0v|now)\b", "Nov"),
        (r"\b(?:0ct|oci|oet)\b", "Oct"),
        (r"\b(?:dec|dee)\b", "Dec"),
        (r"\b(?:sep|s6p)\b", "Sep"),
        (r"\b(?:feb|feh)\b", "Feb"),
        (r"\b(?:jan|jdn)\b", "Jan"),
    )
    for pat, repl in subs:
        text = re.sub(pat, repl, text, flags=re.I)
    return text


def normalize_date(raw_date: str) -> Optional[str]:
    if not raw_date:
        return None
    cleaned = _clean_ocr_month_tokens(raw_date.strip())
    if HAS_SDK_INGEST and sdk_normalize_date is not None:
        res = sdk_normalize_date(cleaned, order="DMY")
        if res.status == "resolved" and res.value is not None:
            return res.value.isoformat()
    try:
        # Use fixed sentinel default (day 1, month 1) only to confirm explicit 3-part parse, never today's clock!
        dt1 = date_parser.parse(cleaned, fuzzy=True, dayfirst=True, default=date_parser.parse("1900-01-01"))
        dt2 = date_parser.parse(cleaned, fuzzy=True, dayfirst=True, default=date_parser.parse("1901-02-02"))
        if dt1.year == dt2.year and dt1.month == dt2.month and dt1.day == dt2.day and 1990 <= dt1.year <= 2035:
            return dt1.strftime("%Y-%m-%d")
    except Exception:
        return None
    return None


def assess_image_file_quality(file_path: Path) -> Tuple[List[str], List[str]]:
    if not HAS_SDK_INGEST or sdk_assess_quality is None:
        return [], []
    try:
        q = sdk_assess_quality(file_path.read_bytes())
        return list(q.flags), list(q.suggestions)
    except Exception:
        return [], []


def _extract_date_from_text(text: str) -> Optional[str]:
    m_date = re.search(
        r"(?:date|collected|reported|issued|discharged|report\s*date|sample\s*date)\s*[:\-]?\s*"
        r"([0-9]{1,2}[\s/\-][A-Za-z0-9]{2,9}[\s/\-][0-9]{2,4}|[0-9]{4}-[0-9]{2}-[0-9]{2})",
        text,
        re.I,
    )
    if m_date:
        parsed = normalize_date(m_date.group(1))
        if parsed:
            return parsed
    m_any = re.search(
        r"\b([0-9]{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+[0-9]{4}"
        r"|[0-9]{4}-[0-9]{2}-[0-9]{2}|[0-9]{1,2}/[0-9]{1,2}/[0-9]{4}|[0-9]{1,2}-[0-9]{1,2}-[0-9]{4})\b",
        text,
        re.I,
    )
    if m_any:
        return normalize_date(m_any.group(1))
    return None


def extract_metadata(full_text: str) -> Tuple[Optional[str], Optional[str], str]:
    facility = None
    doc_date = _extract_date_from_text(full_text)
    title = "Medical Document"

    for line in full_text.splitlines():
        s = re.sub(r"\s*\|\s*", " ", line).strip()
        if not s:
            continue
        low = s.lower()
        if not facility and any(
            k in low for k in ["hospital", "clinic", "diagnostics", "diagnostic", "lab", "laboratory", "medical centre", "institute"]
        ):
            if not low.startswith(("lab no", "lab id")):
                facility = s[:120]
        if title == "Medical Document" and any(
            k in low for k in ["report", "summary", "prescription", "invoice", "bill", "panel", "profile"]
        ):
            # Avoid picking bare date metadata lines like "Report Date: 26-11-2026" as the main title
            if re.match(r"^(?:report|sample|collected)\s*date\b", low):
                continue
            if "synthetic" not in low or len(s) > 25:
                title = s[:140]

    if title == "Medical Document" and facility:
        title = f"{facility} Record"
    return facility, doc_date, title


def _clean_metric_label(raw: str) -> str:
    cleaned = re.sub(r"\s+", " ", raw or "").strip(" :|-–•*")
    return cleaned


def _looks_like_non_metric(label: str) -> bool:
    low = label.lower().strip()
    if len(low) < 2 or len(low) > 64:
        return True
    if not re.search(r"[a-z]", low):
        return True
    if low.endswith(" date") or low.endswith(" time") or low.endswith(" id") or low.endswith(" no"):
        return True
    if any(low.startswith(pref) for pref in METADATA_NON_METRIC_PREFIXES):
        return True
    # Reject lines with too many digits or punctuation (likely dates, phone numbers, addresses)
    digits = sum(ch.isdigit() for ch in low)
    if digits > 4:
        return True
    return False


_NUM_TOKEN_RE = r"(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?"
_PRINTED_FLAG_RE = re.compile(r"^(?:HIGH|LOW|NORMAL|ABNORMAL|CRITICAL|H|L|N)$", re.I)


def _normalize_printed_flag(raw_flag: Optional[str]) -> Optional[str]:
    if not raw_flag:
        return None
    f = raw_flag.strip().lower()
    if f in {"h", "high", "abnormal high"}:
        return "high"
    if f in {"l", "low", "abnormal low"}:
        return "low"
    if f in {"n", "normal", "within range"}:
        return "normal"
    if f in {"abnormal", "critical"}:
        return "abnormal"
    return None


def _parse_value_token(val_raw: str) -> Tuple[Optional[float], str, Optional[str], Optional[str], bool]:
    """
    Parse numeric (decimal, comma-grouped, scientific notation 2.45E5, optional <, >, <=, >=),
    qualitative, or missing value tokens.
    Returns (value_numeric, value_text, operator_symbol, qualitative_value, is_missing).
    """
    token = re.sub(r"\s+", " ", (val_raw or "").strip())
    if not token or token.lower() in MISSING_TOKENS:
        return None, (token.upper() if token and token.lower() not in {"-", "—", "--"} else "MISSING"), None, None, True

    low = token.lower()
    if low in QUALITATIVE_VALUES:
        return None, token.title(), None, token.title(), False

    m_num = re.match(rf"^(?P<op><=|>=|<|>)?\s*(?P<num>{_NUM_TOKEN_RE})$", token)
    if m_num:
        op = m_num.group("op")
        raw_num_str = m_num.group("num")
        num = float(raw_num_str.replace(",", ""))
        display = f"{op} {raw_num_str}" if op else raw_num_str
        return num, display, op, None, False

    return None, token, None, None, True


def _compute_status_flag(
    val_num: Optional[float],
    operator_sym: Optional[str],
    qual_val: Optional[str],
    ref_range: Optional[str],
    explicit_flag: Optional[str] = None,
) -> str:
    printed = _normalize_printed_flag(explicit_flag)
    if printed is not None:
        return printed

    if qual_val:
        qlow = qual_val.lower()
        if qlow in {"positive", "reactive", "present", "detected"}:
            return "abnormal"
        if qlow in {"negative", "non-reactive", "nonreactive", "absent", "not detected", "nil", "normal"}:
            return "normal"
        return "unknown"

    if val_num is None or not ref_range:
        return "unknown"

    rng = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*(?:[-–=~]+|to)\s*([0-9]+(?:\.[0-9]+)?)", ref_range, re.I)
    if rng:
        lo, hi = float(rng.group(1)), float(rng.group(2))
        if lo <= hi:
            if val_num < lo or (operator_sym in {"<", "<="} and val_num <= lo):
                return "low"
            if val_num > hi or (operator_sym in {">", ">="} and val_num >= hi):
                return "high"
            return "normal"

    upper = re.match(r"^<\s*=?\s*([0-9]+(?:\.[0-9]+)?)$", ref_range.strip())
    if upper:
        return "high" if val_num > float(upper.group(1)) else "normal"

    lower = re.match(r"^>\s*=?\s*([0-9]+(?:\.[0-9]+)?)$", ref_range.strip())
    if lower:
        return "low" if val_num < float(lower.group(1)) else "normal"

    return "unknown"


def _normalize_unit_display(unit: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
    if not unit:
        return None, None
    u = re.sub(r"\s+", "", unit.strip())
    canonical_units = {
        "mg/dl": "mg/dL",
        "mg/l": "mg/L",
        "g/dl": "g/dL",
        "g/l": "g/L",
        "ug/l": "ug/L",
        "mcg/l": "mcg/L",
        "ng/l": "ng/L",
        "mmol/l": "mmol/L",
        "mmol/mol": "mmol/mol",
        "umol/l": "umol/L",
        "meq/l": "mEq/L",
        "miu/l": "mIU/L",
        "uiu/ml": "uIU/mL",
        "iu/l": "IU/L",
        "u/l": "U/L",
        "ng/dl": "ng/dL",
        "ng/ml": "ng/mL",
        "pg/ml": "pg/mL",
        "ug/dl": "ug/dL",
        "mcg/dl": "mcg/dL",
        "k/ul": "K/uL",
        "m/ul": "M/uL",
        "cells/ul": "cells/uL",
        "cells/cumm": "cells/cumm",
        "/cumm": "/cumm",
        "/hpf": "/hpf",
        "fl": "fL",
        "pg": "pg",
        "%": "%",
        "mm/hr": "mm/hr",
    }
    norm = canonical_units.get(u.lower(), unit.strip())
    return unit.strip(), norm


def _unit_compatible_with_concept(norm_unit: Optional[str], concept: Optional[MedicalConcept]) -> bool:
    if not norm_unit or concept is None or not concept.expected_units:
        return True
    expected = {u.lower() for u in concept.expected_units}
    return norm_unit.lower() in expected


def _build_observation_record(
    *,
    page_num: int,
    page_conf: float,
    page_engine: str,
    raw_metric: str,
    val_raw: str,
    unit_raw: Optional[str],
    ref_raw: Optional[str],
    obs_date: Optional[str],
    snippet: str,
    bbox: Optional[Dict[str, float]],
    source_engine: str,
    flag_raw: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    metric_label = _clean_metric_label(raw_metric)
    if _looks_like_non_metric(metric_label):
        return None

    canonical, concept = canonicalize_metric(metric_label)
    val_num, val_text, op_sym, qual_val, is_missing = _parse_value_token(val_raw)
    unit_clean, norm_unit = _normalize_unit_display(unit_raw)
    ref_clean = re.sub(r"\s+", " ", (ref_raw or "").strip(" ()[]|")) or None
    if ref_clean:
        ref_clean = re.sub(r"^(?:ref(?:erence)?\s*(?:range|interval)?\s*[:\-]?\s*)", "", ref_clean, flags=re.I).strip()
        ref_clean = re.sub(r"([0-9])\s*[=~–—]\s*([0-9])", r"\1 - \2", ref_clean)

    status_flag = _compute_status_flag(val_num, op_sym, qual_val, ref_clean, explicit_flag=flag_raw)

    # Confidence calculation considers OCR pass confidence, completeness, and unit consistency
    needs_review = page_conf < 0.60 or is_missing
    unit_ok = _unit_compatible_with_concept(norm_unit, concept)
    if not unit_ok and norm_unit is not None:
        needs_review = True

    if is_missing:
        conf = min(0.40, max(0.20, page_conf * 0.5))
    elif val_num is None and qual_val is None:
        conf = 0.35
        needs_review = True
    else:
        conf = min(0.98, max(0.45, page_conf))
        if not unit_ok:
            conf = round(conf * 0.72, 3)

    return {
        "page_number": page_num,
        "metric_name": metric_label[:120],
        "canonical_metric": canonical,
        "value_numeric": val_num,
        "value_text": val_text[:120],
        "unit": unit_clean[:64] if unit_clean else None,
        "normalized_unit": norm_unit[:64] if norm_unit else None,
        "qualitative_value": qual_val,
        "operator_symbol": op_sym,
        "reference_range": ref_clean[:120] if ref_clean else None,
        "status_flag": status_flag,
        "observed_date": obs_date,
        "report_date": obs_date,
        "confidence": round(conf, 3),
        "needs_review": needs_review,
        "extraction_engine": source_engine,
        "verification_status": "needs_review" if needs_review else "unverified",
        "bbox_json": json.dumps(bbox) if bbox else None,
        "source_snippet": snippet[:240],
    }


def _match_header_roles(header_cells: List[str]) -> Dict[str, int]:
    found: Dict[str, int] = {}
    for ci, cell in enumerate(header_cells):
        low = cell.lower().strip()
        if any(k in low for k in ("test", "parameter", "investigation", "analyte", "examination")):
            found.setdefault("metric", ci)
        elif any(k in low for k in ("result", "observed", "value", "finding")):
            found.setdefault("value", ci)
        elif any(k in low for k in ("unit", "uom")):
            found.setdefault("unit", ci)
        elif any(k in low for k in ("ref", "range", "normal", "interval")):
            found.setdefault("ref", ci)
        elif any(k in low for k in ("flag", "status", "alert")):
            found.setdefault("flag", ci)
    return found


def _infer_column_roles_from_rows(
    header_cells: Optional[List[str]],
    data_rows: List[List[str]],
) -> Dict[str, int]:
    """
    Combine header keyword matching with column-content typing across table data rows.
    Handles fused/OCR-corrupted headers (e.g. 'Reference intervdlnit', 'aUlnit') and arbitrary column orders.
    """
    col_map: Dict[str, int] = _match_header_roles(header_cells) if header_cells else {}
    max_cols = max((len(r) for r in data_rows), default=0)
    if max_cols < 2 or not data_rows:
        return col_map

    # If header length differs from data rows (merged adjacent header words), re-align/fill via content
    if header_cells and len(header_cells) < max_cols:
        # Keep only roles whose header column didn't swallow multiple columns on the right
        col_map = {role: idx for role, idx in col_map.items() if idx == 0}

    used_cols = set(col_map.values())
    unit_re = re.compile(rf"^(?:{UNIT_PATTERN})$", re.I)
    ref_re = re.compile(r"^(?:ref[:\s]*)?(?:[0-9.]+\s*(?:[-–=~]+|to)\s*[0-9.]+|[<>]=?\s*[0-9.]+)$", re.I)
    val_re = re.compile(rf"^(?:<=|>=|<|>)?\s*{_NUM_TOKEN_RE}(?:\s*(?:{UNIT_PATTERN}))?$", re.I)

    role_scores: Dict[str, Dict[int, float]] = {
        r: {} for r in ("flag", "unit", "ref", "value", "metric")
    }
    for ci in range(max_cols):
        cells = [r[ci].strip() for r in data_rows if ci < len(r) and r[ci].strip()]
        if not cells:
            continue
        n = float(len(cells))
        role_scores["flag"][ci] = sum(1 for c in cells if _PRINTED_FLAG_RE.match(c)) / n
        role_scores["unit"][ci] = sum(1 for c in cells if unit_re.match(c)) / n
        role_scores["ref"][ci] = sum(1 for c in cells if ref_re.match(c)) / n
        role_scores["value"][ci] = sum(
            1 for c in cells if val_re.match(c) or c.lower() in QUALITATIVE_VALUES | MISSING_TOKENS
        ) / n
        role_scores["metric"][ci] = sum(
            1
            for c in cells
            if not unit_re.match(c)
            and not _PRINTED_FLAG_RE.match(c)
            and not ref_re.match(c)
            and not val_re.match(c)
            and c.lower() not in QUALITATIVE_VALUES | MISSING_TOKENS
            and re.search(r"[a-zA-Z]{2,}", c)
        ) / n

    for role in ("flag", "unit", "ref", "value", "metric"):
        if role in col_map:
            continue
        best_ci: Optional[int] = None
        best_sc = 0.45
        for ci, sc in role_scores[role].items():
            if ci in used_cols:
                continue
            if sc > best_sc:
                best_sc = sc
                best_ci = ci
        if best_ci is not None:
            col_map[role] = best_ci
            used_cols.add(best_ci)

    return col_map


def _extract_observations_from_table(
    table: List[List[str]],
    page_num: int,
    page_conf: float,
    obs_date: Optional[str],
    page_lines: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Extract observations from a structured table regardless of column order."""
    if not table or len(table) < 2:
        return []

    header_idx: Optional[int] = None
    for idx, row in enumerate(table[:3]):
        found = _match_header_roles(row)
        if "metric" in found and ("value" in found or len(found) >= 2):
            header_idx = idx
            break

    if header_idx is None:
        return []

    data_rows = table[header_idx + 1:]
    col_map = _infer_column_roles_from_rows(table[header_idx], data_rows)
    if "metric" not in col_map or "value" not in col_map:
        return []

    extracted: List[Dict[str, Any]] = []
    for row in data_rows:
        if len(row) <= max(col_map["metric"], col_map["value"]):
            continue
        raw_metric = row[col_map["metric"]].strip()
        raw_val = row[col_map["value"]].strip()
        raw_unit = row[col_map["unit"]].strip() if "unit" in col_map and col_map["unit"] < len(row) else None
        raw_ref = row[col_map["ref"]].strip() if "ref" in col_map and col_map["ref"] < len(row) else None
        raw_flag = row[col_map["flag"]].strip() if "flag" in col_map and col_map["flag"] < len(row) else None
        if not raw_metric:
            continue

        # Handle value+unit combined in the value cell (e.g. "42 mg/dL")
        if not raw_unit and raw_val:
            vu = re.match(
                rf"^(?P<v>(?:<=|>=|<|>)?\s*{_NUM_TOKEN_RE})\s*(?P<u>{UNIT_PATTERN})$",
                raw_val,
                re.I,
            )
            if vu:
                raw_val = vu.group("v").strip()
                raw_unit = vu.group("u").strip()

        snippet = " | ".join(c for c in row if c)
        bbox = _find_line_bbox(raw_metric, page_lines)
        obs = _build_observation_record(
            page_num=page_num,
            page_conf=page_conf,
            page_engine="pdfplumber_table",
            raw_metric=raw_metric,
            val_raw=raw_val,
            unit_raw=raw_unit,
            ref_raw=raw_ref,
            obs_date=obs_date,
            snippet=snippet,
            bbox=bbox,
            source_engine="pdfplumber_table",
            flag_raw=raw_flag,
        )
        if obs:
            extracted.append(obs)
    return extracted


def _find_line_bbox(needle: str, page_lines: List[Dict[str, Any]]) -> Optional[Dict[str, float]]:
    n_low = (needle or "").strip().lower()
    if not n_low:
        return None
    for item in page_lines:
        txt = (item.get("text") or "").lower()
        if n_low in txt:
            return item.get("bbox")
    return None


def _detect_column_order_from_pipe_header(cols: List[str]) -> Optional[Dict[str, int]]:
    found = _match_header_roles(cols)
    if "metric" in found and ("value" in found or len(found) >= 2):
        return found
    return None


def _parse_pipe_row(
    line: str,
    header_map: Optional[Dict[str, int]],
    page_num: int,
    page_conf: float,
    obs_date: Optional[str],
    bbox: Optional[Dict[str, float]],
    engine: str,
) -> Optional[Dict[str, Any]]:
    cols = [c.strip() for c in line.split("|") if c.strip()]
    if len(cols) < 2:
        return None

    if header_map and "metric" in header_map and "value" in header_map and len(cols) > max(header_map["metric"], header_map["value"]):
        raw_metric = cols[header_map["metric"]]
        raw_val = cols[header_map["value"]]
        raw_unit = cols[header_map["unit"]] if "unit" in header_map and header_map["unit"] < len(cols) else None
        raw_ref = cols[header_map["ref"]] if "ref" in header_map and header_map["ref"] < len(cols) else None
        raw_flag = cols[header_map["flag"]] if "flag" in header_map and header_map["flag"] < len(cols) else None
        if not raw_unit and raw_val:
            vu = re.match(
                rf"^(?P<v>(?:<=|>=|<|>)?\s*{_NUM_TOKEN_RE})\s*(?P<u>{UNIT_PATTERN})$",
                raw_val,
                re.I,
            )
            if vu:
                raw_val = vu.group("v").strip()
                raw_unit = vu.group("u").strip()
        return _build_observation_record(
            page_num=page_num,
            page_conf=page_conf,
            page_engine=engine,
            raw_metric=raw_metric,
            val_raw=raw_val,
            unit_raw=raw_unit,
            ref_raw=raw_ref,
            obs_date=obs_date,
            snippet=line,
            bbox=bbox,
            source_engine=engine,
            flag_raw=raw_flag,
        )

    # Heuristic pipe parsing when no explicit header row matched (handles Test | Val | Unit | Ref or Test | Ref | Unit | Val)
    raw_metric = cols[0]
    raw_val: Optional[str] = None
    raw_unit: Optional[str] = None
    raw_ref: Optional[str] = None
    raw_flag: Optional[str] = None

    for cell in cols[1:]:
        if _PRINTED_FLAG_RE.match(cell) and raw_flag is None:
            raw_flag = cell
        elif re.match(r"^(?:ref[:\s]*)?(?:[0-9.]+\s*(?:[-–=~]+|to)\s*[0-9.]+|[<>]=?\s*[0-9.]+)$", cell, re.I) and raw_val is not None:
            raw_ref = cell
        elif re.match(rf"^(?:<=|>=|<|>)?\s*{_NUM_TOKEN_RE}(?:\s*(?:{UNIT_PATTERN}))?$", cell, re.I) and raw_val is None:
            vu = re.match(rf"^(?P<v>(?:<=|>=|<|>)?\s*{_NUM_TOKEN_RE})\s*(?P<u>{UNIT_PATTERN})?$", cell, re.I)
            if vu:
                raw_val = vu.group("v").strip()
                if vu.group("u"):
                    raw_unit = vu.group("u").strip()
        elif cell.lower() in QUALITATIVE_VALUES | MISSING_TOKENS and raw_val is None:
            raw_val = cell
        elif re.match(rf"^(?:{UNIT_PATTERN})$", cell, re.I) and raw_unit is None:
            raw_unit = cell
        elif re.search(r"[0-9.]+\s*[-–=~]\s*[0-9.]+", cell) and raw_ref is None:
            raw_ref = cell

    if raw_val is None:
        return None
    return _build_observation_record(
        page_num=page_num,
        page_conf=page_conf,
        page_engine=engine,
        raw_metric=raw_metric,
        val_raw=raw_val,
        unit_raw=raw_unit,
        ref_raw=raw_ref,
        obs_date=obs_date,
        snippet=line,
        bbox=bbox,
        source_engine=engine,
        flag_raw=raw_flag,
    )


# General lab key-value line regex: catches BOTH known metrics AND arbitrary unknown laboratory analytes!
_GENERAL_KV_RE = re.compile(
    rf"^(?P<metric>[A-Za-z][A-Za-z0-9\s\(\)\-\./,%+]{{1,56}}?)"
    rf"(?:\s*[:=|\-–]\s*|\s{{2,}}|\s+(?=(?:<=|>=|<|>)?\s*{_NUM_TOKEN_RE}\s*(?:{UNIT_PATTERN})|\b(?:MISSING|PENDING|N/A|Positive|Negative|Trace|Reactive|Non-Reactive|Detected|Not Detected)\b))"
    rf"(?P<val>(?:<=|>=|<|>)?\s*{_NUM_TOKEN_RE}|pending|missing|n/a|unavailable|positive|negative|trace|reactive|non-reactive|nonreactive|detected|not\s+detected|nil|present|absent|—|-)"
    rf"(?:\s*(?P<unit>{UNIT_PATTERN}))?"
    rf"(?:\s*[\(|]?\s*(?:ref(?:erence)?\s*(?:range|interval)?\s*[:\-]?\s*)?(?P<ref>[0-9.]+\s*[-–]\s*[0-9.]+|[<>]=?\s*[0-9.]+)[\)|]?)?",
    re.I,
)


def _obs_dedup_key(pnum: int, obs: Dict[str, Any]) -> Tuple[int, str, str]:
    num = obs.get("value_numeric")
    vkey = f"{float(num):.6g}" if num is not None else str(obs.get("value_text") or "")
    return (pnum, str(obs["canonical_metric"]), vkey)


def extract_observations(pages: List[Dict[str, Any]], fallback_date: Optional[str]) -> List[Dict[str, Any]]:
    """
    Extract structured clinical observations across tables, pipe-delimited OCR rows, and general key-value lines.
    Supports known medical panels (CBC, renal including Blood Urea vs BUN, liver, lipid, thyroid, glucose,
    electrolytes, urinalysis) AND previously unseen laboratory analytes.
    """
    results: List[Dict[str, Any]] = []
    seen_keys: set[Tuple[int, str, str]] = set()

    for page in pages:
        pnum = page["page_number"]
        pconf = float(page.get("confidence", 0.7))
        pengine = str(page.get("ocr_engine", "hybrid"))
        page_lines: List[Dict[str, Any]] = page.get("lines") or []
        page_date = _extract_date_from_text(page.get("raw_text") or "") or fallback_date

        # Pass 1: pdfplumber structured tables (highest structural precision)
        for tbl in page.get("tables") or []:
            for obs in _extract_observations_from_table(tbl, pnum, pconf, page_date, page_lines):
                key = _obs_dedup_key(pnum, obs)
                if key not in seen_keys:
                    seen_keys.add(key)
                    results.append(obs)

        # Pass 2: line-by-line (pipe table blocks with header lookahead + general key-value extraction)
        active_header_map: Optional[Dict[str, int]] = None
        raw_lines = page_lines if page_lines else [
            {"text": ln, "bbox": None, "confidence": pconf}
            for ln in (page.get("raw_text") or "").splitlines()
        ]

        for idx, line_item in enumerate(raw_lines):
            line = (line_item.get("text") or "").strip()
            if not line or detect_prompt_injection(line):
                continue
            line_conf = float(line_item.get("confidence", pconf))
            bbox = line_item.get("bbox")

            if "|" in line:
                cols = [c.strip() for c in line.split("|") if c.strip()]
                # A printed result before a split reference range takes precedence.
                first = _GENERAL_KV_RE.match(cols[0]) if cols else None
                if first and first.group("unit") and first.group("val"):
                    obs = _build_observation_record(
                        page_num=pnum, page_conf=min(pconf, line_conf), page_engine=pengine,
                        raw_metric=first.group("metric"), val_raw=first.group("val"),
                        unit_raw=first.group("unit"), ref_raw=first.group("ref"),
                        obs_date=page_date, snippet=line, bbox=bbox, source_engine=pengine,
                    )
                    if obs and (key := _obs_dedup_key(pnum, obs)) not in seen_keys:
                        seen_keys.add(key)
                        results.append(obs)
                    continue
                hdr = _detect_column_order_from_pipe_header(cols)
                if hdr:
                    # Collect subsequent pipe rows in this table block to resolve fused/OCR-garbled headers
                    block_rows: List[List[str]] = []
                    for nxt in raw_lines[idx + 1:]:
                        nxt_txt = (nxt.get("text") or "").strip()
                        if "|" not in nxt_txt:
                            break
                        nxt_cols = [c.strip() for c in nxt_txt.split("|") if c.strip()]
                        if _detect_column_order_from_pipe_header(nxt_cols):
                            break
                        block_rows.append(nxt_cols)
                    active_header_map = _infer_column_roles_from_rows(cols, block_rows) if block_rows else hdr
                    continue
                if active_header_map is None and re.search(r"\bref(?:erence)?\b", line, re.I):
                    continue
                obs = _parse_pipe_row(
                    line,
                    active_header_map,
                    pnum,
                    min(pconf, line_conf) if line_conf > 0 else pconf,
                    page_date,
                    bbox,
                    pengine,
                )
                if obs:
                    key = _obs_dedup_key(pnum, obs)
                    if key not in seen_keys:
                        seen_keys.add(key)
                        results.append(obs)
                # Never fall through to inline regex on structured pipe-table rows when header matched
                if active_header_map is not None:
                    continue

            # Try matching key-value syntax (colon/pipe/unit-anchored), rejecting reference-interval lower bounds
            clean_line = re.sub(r"\s*\|\s*", "  ", line).strip()
            m = _GENERAL_KV_RE.match(clean_line)
            if m:
                after_val = clean_line[m.end("val"):]
                if re.match(r"^\s*[-–=~]\s*[0-9]", after_val):
                    continue
                raw_metric = m.group("metric").strip()
                raw_val = (m.group("val") or "").strip()
                unit = (m.group("unit") or "").strip() or None
                ref = (m.group("ref") or "").strip() or None
                obs = _build_observation_record(
                    page_num=pnum,
                    page_conf=min(pconf, line_conf) if line_conf > 0 else pconf,
                    page_engine=pengine,
                    raw_metric=raw_metric,
                    val_raw=raw_val,
                    unit_raw=unit,
                    ref_raw=ref,
                    obs_date=page_date,
                    snippet=clean_line,
                    bbox=bbox,
                    source_engine=pengine,
                )
                if obs:
                    key = _obs_dedup_key(pnum, obs)
                    if key not in seen_keys:
                        seen_keys.add(key)
                        results.append(obs)

    return results


def extract_medications(pages: List[Dict[str, Any]], fallback_date: Optional[str]) -> List[Dict[str, Any]]:
    meds: List[Dict[str, Any]] = []
    med_re = re.compile(
        r"(?:rx[:\s]+|tab(?:let)?\.?\s+|cap(?:sule)?\.?\s+|syr(?:up)?\.?\s+|med(?:ication)?[:\s]+)?(?P<name>Medicine\s+[A-Z]|[A-Z][a-zA-Z0-9\-]{2,24})\s*(?P<strength>[0-9]+(?:\.[0-9]+)?\s*(?:mg|mcg|ml|g))?\s*(?:[-–:|,]\s*|\s+)(?P<instr>(?:take\s+|1\s+tablet\s+|once\s+|twice\s+)?.*?(?:after\s+breakfast|before\s+breakfast|after\s+food|before\s+food|after\s+dinner|before\s+dinner|at\s+bedtime|once\s+daily|twice\s+daily|thrice\s+daily|1-0-1|1-0-0|0-0-1|morning|evening|night)[^.\n]*)",
        re.I,
    )
    timing_re = re.compile(
        r"(after\s+breakfast|before\s+breakfast|after\s+dinner|before\s+dinner|after\s+food|before\s+food|at\s+bedtime|empty\s+stomach)",
        re.I,
    )
    for page in pages:
        pnum = page["page_number"]
        for raw_line in (page.get("raw_text") or "").splitlines():
            line = re.sub(r"\s*\|\s*", " ", raw_line).strip()
            if not line or len(line) < 8 or detect_prompt_injection(line):
                continue
            m = med_re.search(line)
            if not m:
                continue
            name = m.group("name").strip()
            if name.lower() in {"follow", "review", "patient", "synthetic", "note", "date", "visit"}:
                continue
            strength = m.group("strength").strip() if m.group("strength") else None
            instr = m.group("instr").strip()
            t_match = timing_re.search(instr)
            timing_rule = t_match.group(1).lower() if t_match else None
            freq_match = re.search(r"(once\s+daily|twice\s+daily|thrice\s+daily|1-0-1|1-0-0|0-0-1)", instr, re.I)
            meds.append(
                {
                    "page_number": pnum,
                    "medication_name": name,
                    "strength": strength,
                    "dosage_instruction": instr[:240],
                    "timing_rule": timing_rule,
                    "frequency": freq_match.group(1).lower() if freq_match else None,
                    "prescribed_date": fallback_date,
                    "confidence": round(min(0.95, max(0.55, page["confidence"])), 3),
                    "needs_review": page["confidence"] < 0.65,
                    "source_snippet": line[:240],
                }
            )
    return meds


def extract_followups(pages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    tasks: List[Dict[str, Any]] = []
    fu_re = re.compile(
        r"(?:follow[\s\-]?up|next\s+appointment|review\s+visit|appointment|clinic\s+visit)[^.\n]*?(?P<date>[0-9]{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+[0-9]{4}|[0-9]{4}-[0-9]{2}-[0-9]{2}|[0-9]{1,2}/[0-9]{1,2}/[0-9]{2,4})(?:\s*(?:at|@|,)?\s*(?P<time>[0-9]{1,2}:[0-9]{2}\s*(?:AM|PM)?))?",
        re.I,
    )
    for page in pages:
        pnum = page["page_number"]
        for raw_line in (page.get("raw_text") or "").splitlines():
            line = re.sub(r"\s*\|\s*", " ", raw_line).strip()
            if not line or detect_prompt_injection(line):
                continue
            m = fu_re.search(line)
            if not m:
                continue
            raw_date = m.group("date").strip()
            raw_time = m.group("time").strip() if m.group("time") else None
            iso_date = normalize_date(raw_date)
            if not iso_date:
                continue

            if raw_time:
                try:
                    t_obj = date_parser.parse(raw_time)
                    scheduled_at = f"{iso_date}T{t_obj.strftime('%H:%M')}:00+05:30"
                    all_day = False
                    date_ambiguous = False
                    ambiguity_prompt = None
                except Exception:
                    scheduled_at = iso_date
                    all_day = True
                    date_ambiguous = True
                    ambiguity_prompt = f"Time '{raw_time}' was unclear; please confirm time or schedule all-day."
            else:
                scheduled_at = iso_date
                all_day = True
                date_ambiguous = True
                ambiguity_prompt = (
                    f"Follow-up date {iso_date} has no time specified in the document. "
                    "Would you like to schedule it as an all-day reminder or specify a time?"
                )

            tasks.append(
                {
                    "page_number": pnum,
                    "task_type": "appointment",
                    "title": f"Follow-up Visit ({iso_date})",
                    "generic_title": "Scheduled Healthcare Follow-up",
                    "description": line[:240],
                    "scheduled_at": scheduled_at,
                    "all_day": all_day,
                    "timezone": "Asia/Kolkata",
                    "date_ambiguous": date_ambiguous,
                    "ambiguity_prompt": ambiguity_prompt,
                    "source_snippet": line[:240],
                }
            )
    return tasks


def extract_bill_items(pages: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], Optional[float], Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    stated_total: Optional[float] = None
    item_re = re.compile(
        r"^(?P<desc>[A-Za-z0-9\s\-\(\)/]+?)\s*(?:\|\s*Qty[:\s]*(?P<qty>[0-9.]+)\s*\|\s*(?:Unit|Rate)[:\s]*(?:Rs\.?|INR|₹)?\s*(?P<unit>[0-9.]+)\s*\|\s*(?:Total|Amt)[:\s]*(?:Rs\.?|INR|₹)?\s*(?P<total>[0-9.]+)|-\s*(?P<qty2>[0-9.]+)\s*x\s*(?:Rs\.?|INR|₹)?\s*(?P<unit2>[0-9.]+)\s*=\s*(?:Rs\.?|INR|₹)?\s*(?P<total2>[0-9.]+))",
        re.I,
    )
    tax_or_disc_re = re.compile(
        r"^(?P<desc>(?:CGST|SGST|IGST|GST|Tax|Discount)[^:|]*)\s*[:|\-]\s*(?P<amt>-?[0-9]+(?:\.[0-9]+)?)",
        re.I,
    )
    total_re = re.compile(
        r"(?:grand\s*total|total\s*bill|stated\s*total|amount\s*payable)\s*[:\-|]?\s*(?:Rs\.?|INR|₹)?\s*([0-9]+(?:\.[0-9]+)?)",
        re.I,
    )

    for page in pages:
        pnum = page["page_number"]
        for raw_line in (page.get("raw_text") or "").splitlines():
            line = raw_line.strip()
            if not line:
                continue
            tm = total_re.search(line)
            if tm:
                stated_total = float(tm.group(1))
                continue
            im = item_re.search(line)
            if im:
                desc = im.group("desc").strip()
                qty = float(im.group("qty") or im.group("qty2") or 1.0)
                unit_p = float(im.group("unit") or im.group("unit2") or 0.0)
                line_t = float(im.group("total") or im.group("total2") or 0.0)
                items.append(
                    {
                        "page_number": pnum,
                        "description": desc[:200],
                        "quantity": qty,
                        "unit_price": unit_p,
                        "line_total": line_t,
                        "source_snippet": line[:240],
                    }
                )
                continue
            tdm = tax_or_disc_re.match(line)
            if tdm:
                amt = float(tdm.group("amt"))
                desc = tdm.group("desc").strip()
                if "discount" in desc.lower() and amt > 0:
                    amt = -amt
                items.append(
                    {
                        "page_number": pnum,
                        "description": desc[:200],
                        "quantity": 1.0,
                        "unit_price": amt,
                        "line_total": amt,
                        "source_snippet": line[:240],
                    }
                )

    audit = audit_bill_items(items, stated_total)
    mismatch_indices = {m["index"] for m in audit["line_mismatches"]}
    dup_keys = {(d["description"], d["line_total"]) for d in audit["duplicate_candidates"]}
    for idx, it in enumerate(items):
        it["stated_document_total"] = stated_total
        it["arithmetic_mismatch"] = idx in mismatch_indices or bool(audit["total_mismatch"])
        it["is_duplicate_candidate"] = (it["description"].lower(), round(it["line_total"], 2)) in dup_keys
    return items, stated_total, audit


def split_into_spans(pages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    spans: List[Dict[str, Any]] = []
    for page in pages:
        pnum = page["page_number"]
        page_lines = page.get("lines") or []
        if not page_lines:
            text = page.get("raw_text") or ""
            if not text.strip():
                continue
            lines_iter = [
                {"text": ln.strip(), "bbox": None, "confidence": float(page.get("confidence", 0.7))}
                for ln in text.splitlines()
                if ln.strip()
            ]
        else:
            lines_iter = [ln for ln in page_lines if (ln.get("text") or "").strip()]

        if not lines_iter:
            continue

        chunk_lines: List[Dict[str, Any]] = []
        offset = 0
        for item in lines_iter:
            chunk_lines.append(item)
            if sum(len(x["text"]) for x in chunk_lines) >= 260:
                joined = "\n".join(x["text"] for x in chunk_lines)
                boxes = [x["bbox"] for x in chunk_lines if x.get("bbox")]
                merged_bbox = (
                    {
                        "x0": min(b["x0"] for b in boxes),
                        "y0": min(b["y0"] for b in boxes),
                        "x1": max(b["x1"] for b in boxes),
                        "y1": max(b["y1"] for b in boxes),
                    }
                    if boxes
                    else None
                )
                avg_c = sum(float(x.get("confidence", page["confidence"])) for x in chunk_lines) / len(chunk_lines)
                spans.append(
                    {
                        "page_number": pnum,
                        "span_type": "chunk",
                        "text": joined,
                        "char_start": offset,
                        "char_end": offset + len(joined),
                        "confidence": round(avg_c, 3),
                        "bbox_json": json.dumps(merged_bbox) if merged_bbox else None,
                    }
                )
                offset += len(joined) + 1
                chunk_lines = []
        if chunk_lines:
            joined = "\n".join(x["text"] for x in chunk_lines)
            boxes = [x["bbox"] for x in chunk_lines if x.get("bbox")]
            merged_bbox = (
                {
                    "x0": min(b["x0"] for b in boxes),
                    "y0": min(b["y0"] for b in boxes),
                    "x1": max(b["x1"] for b in boxes),
                    "y1": max(b["y1"] for b in boxes),
                }
                if boxes
                else None
            )
            avg_c = sum(float(x.get("confidence", page["confidence"])) for x in chunk_lines) / len(chunk_lines)
            spans.append(
                {
                    "page_number": pnum,
                    "span_type": "chunk",
                    "text": joined,
                    "char_start": offset,
                    "char_end": offset + len(joined),
                    "confidence": round(avg_c, 3),
                    "bbox_json": json.dumps(merged_bbox) if merged_bbox else None,
                }
            )
    return spans


def compute_sha256(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


@dataclass
class IngestedDocumentBundle:
    document_id: str
    document_type: str
    title: str
    facility: Optional[str]
    document_date: Optional[str]
    page_count: int
    overall_confidence: float
    status: str
    processing_stage: str = "READY"
    index_status: str = "indexed"
    extraction_version: str = "2.0"
    low_confidence_fields: List[str] = field(default_factory=list)
    quality_flags: List[str] = field(default_factory=list)
    quality_suggestions: List[str] = field(default_factory=list)
    injection_detected: bool = False
    injection_flags: List[str] = field(default_factory=list)
    pages: List[Dict[str, Any]] = field(default_factory=list)
    spans: List[Dict[str, Any]] = field(default_factory=list)
    observations: List[Dict[str, Any]] = field(default_factory=list)
    medications: List[Dict[str, Any]] = field(default_factory=list)
    tasks: List[Dict[str, Any]] = field(default_factory=list)
    bill_items: List[Dict[str, Any]] = field(default_factory=list)
    bill_audit: Dict[str, Any] = field(default_factory=dict)


def ingest_document_file(
    doc_id: str, file_path: Path, mime_type: str, original_filename: str, previews_dir: Path
) -> IngestedDocumentBundle:
    quality_flags: List[str] = []
    quality_suggestions: List[str] = []
    if mime_type in {"image/jpeg", "image/png"}:
        quality_flags, quality_suggestions = assess_image_file_quality(file_path)

    pages = extract_pages(file_path, mime_type, previews_dir, doc_id)
    full_text = "\n\n".join(p["raw_text"] for p in pages)
    doc_type = classify_document(full_text, original_filename)
    facility, doc_date, title = extract_metadata(full_text)
    inj_flags = detect_prompt_injection(full_text)

    tables, used_vision = reconstruct_tables(file_path, mime_type, doc_id, pages)
    observations = extract_observations(
        [page for page in pages if page["page_number"] not in tables], doc_date
    )
    observations.extend(record for records in tables.values() for record in records)
    medications = extract_medications(pages, doc_date)
    tasks = extract_followups(pages)
    bill_items, _, bill_audit = extract_bill_items(pages)
    spans = split_into_spans(pages)

    low_conf: List[str] = []
    for obs in observations:
        if obs["needs_review"]:
            low_conf.append(f"observation:{obs['metric_name']}={obs['value_text']}")
    for med in medications:
        if med["needs_review"]:
            low_conf.append(f"medication:{med['medication_name']}")
    for p in pages:
        if p["confidence"] < 0.60:
            low_conf.append(f"page_{p['page_number']}:low_ocr_confidence ({p['ocr_engine']})")
            # Check for unreadable handwriting / heavily degraded lines
            raw_p = p.get("raw_text") or ""
            non_ws = "".join(raw_p.split())
            if non_ws:
                weird = sum(1 for c in non_ws if not (c.isalnum() or c in ".,:/-%()[]|+-<>"))
                if weird / len(non_ws) > 0.30 or p["confidence"] < 0.42:
                    low_conf.append(f"page_{p['page_number']}:unreadable_or_handwritten_section")
                    if "unsupported_or_unclear_handwriting" not in quality_flags:
                        quality_flags.append("unsupported_or_unclear_handwriting")
    for qf in quality_flags:
        if qf in {"low_resolution", "low_light", "low_contrast", "possible_blur_or_blank", "possible_clipped_edges"}:
            low_conf.append(f"scan_quality:{qf}")

    page_confs = [p["confidence"] for p in pages]
    overall_conf = round(sum(page_confs) / len(page_confs), 3) if page_confs else 0.0

    # Keep backwards-compatible "ready" / "needs_review" status while also tracking lifecycle stage!
    if not full_text.strip() and not observations and not medications and not bill_items:
        status = "needs_review"
        processing_stage = "FAILED"
    elif low_conf or overall_conf < 0.60:
        status = "needs_review"
        processing_stage = "PARTIAL" if (observations or medications or bill_items) else "REVIEW_REQUIRED"
    else:
        status = "ready"
        processing_stage = "READY"

    return IngestedDocumentBundle(
        document_id=doc_id,
        document_type=doc_type,
        title=title,
        facility=facility,
        document_date=doc_date,
        page_count=len(pages),
        overall_confidence=overall_conf,
        status=status,
        processing_stage=processing_stage,
        index_status="indexed" if spans or observations else "empty",
        extraction_version="3.0-vision" if used_vision else "2.0",
        low_confidence_fields=low_conf,
        quality_flags=quality_flags,
        quality_suggestions=quality_suggestions,
        injection_detected=bool(inj_flags),
        injection_flags=inj_flags,
        pages=pages,
        spans=spans,
        observations=observations,
        medications=medications,
        tasks=tasks,
        bill_items=bill_items,
        bill_audit=bill_audit,
    )
