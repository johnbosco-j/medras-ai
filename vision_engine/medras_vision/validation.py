"""Critical medical value, unit, reference interval, flag, and date validation."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Optional, Tuple

from dateutil import parser as date_parser

# Broad clinical unit regex including SI, conventional, hematology, and ratio units
UNIT_RE = re.compile(
    r"^(?:g/dL|g/L|mg/dL|mg/L|ug/dL|ug/L|mcg/dL|mcg/L|ng/dL|ng/mL|ng/L|pg/mL|pg|fL|"
    r"mmol/L|mmol/mol|umol/L|pmol/L|nmol/L|mEq/L|mIU/L|uIU/mL|mU/L|IU/mL|IU/L|U/L|"
    r"K/uL|M/uL|10\^[0-9]+/uL|million/uL|lakhs?/cumm|cells/cumm|cells/uL|cells/hpf|"
    r"/cumm|/hpf|/uL|mL/min(?:/1\.73\s*m2)?|mm/1st\s*hr|mm/hr|seconds|sec|ratio|%)$",
    re.I,
)

VALUE_UNIT_INLINE_RE = re.compile(
    r"^(?P<val>(?:<=|>=|<|>)?\s*[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?)\s*"
    r"(?P<unit>g/dL|g/L|mg/dL|mg/L|ug/dL|ug/L|mcg/dL|mcg/L|ng/dL|ng/mL|ng/L|pg/mL|pg|fL|"
    r"mmol/L|mmol/mol|umol/L|pmol/L|nmol/L|mEq/L|mIU/L|uIU/mL|mU/L|IU/mL|IU/L|U/L|"
    r"K/uL|M/uL|/cumm|/hpf|/uL|mL/min(?:/1\.73\s*m2)?|mm/hr|%)$",
    re.I,
)

RANGE_RE = re.compile(
    r"^\s*(?:ref(?:erence)?\s*(?:range|interval)?\s*[:\-]?\s*)?"
    r"(?:[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?\s*[-–—=to]+\s*[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?|"
    r"(?:<=|>=|<|>)\s*[-+]?\d+(?:\.\d+)?)\s*$",
    re.I,
)

NUMERIC_SCI_RE = re.compile(
    r"^(?P<op><=|>=|<|>|~)?\s*(?P<num>[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?)$"
)

QUALITATIVE_VALUES = {
    "negative",
    "positive",
    "trace",
    "reactive",
    "non-reactive",
    "nonreactive",
    "detected",
    "not detected",
    "absent",
    "present",
    "nil",
    "normal",
    "borderline",
    "equivocal",
}

MISSING_TOKENS = {"pending", "missing", "n/a", "na", "unavailable", "-", "—", "--", ""}

FLAG_TOKENS = {
    "normal": "normal",
    "n": "normal",
    "within range": "normal",
    "high": "high",
    "h": "high",
    "abnormal high": "high",
    "low": "low",
    "l": "low",
    "abnormal low": "low",
    "abnormal": "abnormal",
    "critical": "abnormal",
}

CANONICAL_UNIT_CASES = {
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
    "/ul": "/uL",
    "/hpf": "/hpf",
    "ml/min/1.73m2": "mL/min/1.73m2",
    "ml/min": "mL/min",
    "fl": "fL",
    "pg": "pg",
    "%": "%",
    "mm/hr": "mm/hr",
}


@dataclass(frozen=True)
class ParsedResultValue:
    exact_raw: str
    value_numeric: Optional[float]
    operator_symbol: Optional[str]
    qualitative_value: Optional[str]
    is_missing: bool
    extracted_inline_unit: Optional[str] = None


def parse_result_cell(raw_text: str) -> ParsedResultValue:
    """
    Parse measured result cell without stripping precision or distorting scientific notation.
    Never converts a reference interval ('15 - 40') into a measured result!
    """
    raw = re.sub(r"\s+", " ", (raw_text or "").strip())
    if not raw or raw.lower() in MISSING_TOKENS:
        return ParsedResultValue(
            exact_raw=raw or "MISSING",
            value_numeric=None,
            operator_symbol=None,
            qualitative_value=None,
            is_missing=True,
        )

    # Guard: never mistake a range ("15 - 40" or "7.0 = 20.0") for a result
    if re.search(r"\d\s*[-–—=]\s*\d", raw) and not re.match(r"^[+-]?\d", raw):
        return ParsedResultValue(
            exact_raw=raw,
            value_numeric=None,
            operator_symbol=None,
            qualitative_value=None,
            is_missing=True,
        )
    if re.match(r"^\d+(?:\.\d+)?\s*[-–—=]\s*\d+(?:\.\d+)?$", raw):
        return ParsedResultValue(
            exact_raw=raw,
            value_numeric=None,
            operator_symbol=None,
            qualitative_value=None,
            is_missing=True,
        )

    low = raw.lower()
    if low in QUALITATIVE_VALUES:
        return ParsedResultValue(
            exact_raw=raw,
            value_numeric=None,
            operator_symbol=None,
            qualitative_value=raw.title(),
            is_missing=False,
        )

    # Pure numeric or scientific notation (with optional <, >, <=, >=)
    m = NUMERIC_SCI_RE.match(raw)
    if m:
        op = m.group("op")
        num_str = m.group("num")
        try:
            num_val = float(num_str)
            return ParsedResultValue(
                exact_raw=raw,
                value_numeric=num_val,
                operator_symbol=op,
                qualitative_value=None,
                is_missing=False,
            )
        except ValueError:
            pass

    # Combined value + unit in one cell (e.g. "42.1 mg/dL" or "2.45E5 /uL")
    mu = VALUE_UNIT_INLINE_RE.match(raw)
    if mu:
        v_part = mu.group("val").strip()
        u_part = mu.group("unit").strip()
        inner = parse_result_cell(v_part)
        return ParsedResultValue(
            exact_raw=v_part,
            value_numeric=inner.value_numeric,
            operator_symbol=inner.operator_symbol,
            qualitative_value=inner.qualitative_value,
            is_missing=inner.is_missing,
            extracted_inline_unit=u_part,
        )

    return ParsedResultValue(
        exact_raw=raw,
        value_numeric=None,
        operator_symbol=None,
        qualitative_value=None,
        is_missing=True,
    )


def normalize_unit(raw_unit: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
    if not raw_unit:
        return None, None
    cleaned = re.sub(r"\s+", "", raw_unit.strip())
    if not cleaned or cleaned in {"-", "—", "N/A", "n/a"}:
        return None, None
    # Fix common OCR artifacts in units: mg/dl, /ul, mg/d1 -> mg/dL
    ocr_fixed = cleaned
    if re.fullmatch(r"mg/d[1lI]", ocr_fixed, re.I):
        ocr_fixed = "mg/dL"
    elif re.fullmatch(r"g/d[1lI]", ocr_fixed, re.I):
        ocr_fixed = "g/dL"
    elif re.fullmatch(r"mmol/[1lI]", ocr_fixed, re.I):
        ocr_fixed = "mmol/L"
    elif re.fullmatch(r"/u[1lI]", ocr_fixed, re.I):
        ocr_fixed = "/uL"
    norm = CANONICAL_UNIT_CASES.get(ocr_fixed.lower(), raw_unit.strip())
    return norm, norm


def normalize_reference_range(raw_ref: Optional[str]) -> Optional[str]:
    if not raw_ref:
        return None
    s = re.sub(r"\s+", " ", raw_ref.strip(" ()[]|"))
    if not s:
        return None
    s = re.sub(r"^(?:ref(?:erence)?\s*(?:range|interval)?\s*[:\-]?\s*)", "", s, flags=re.I).strip()
    # Fix OCR "=" in "7.0 = 20.0" -> "7.0 - 20.0" when flanked by numbers
    s = re.sub(r"(?<=\d)\s*=\s*(?=\d)", " - ", s)
    s = re.sub(r"(?<=\d)\s*[–—]\s*(?=\d)", " - ", s)
    return s or None


def has_result_flag_conflict(
    measured: ParsedResultValue, source_flag: Optional[str], reference_range: Optional[str]
) -> bool:
    """Flag likely decimal loss when a reported integer contradicts the source row."""
    stated = FLAG_TOKENS.get((source_flag or "").casefold())
    value = measured.value_numeric
    number = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?"
    interval = re.fullmatch(rf"({number})\s*(?:-|–|—|to)\s*({number})", reference_range or "", re.I)
    if (stated not in {"normal", "low", "high"} or value is None or not interval
            or not re.fullmatch(r"[-+]?\d+", measured.exact_raw)
            or not all("." in bound for bound in interval.groups())):
        return False
    low, high = map(float, interval.groups())
    if low >= high or not all(map(math.isfinite, (value, low, high))):
        return False
    measured_flag = "low" if value < low else "high" if value > high else "normal"
    return measured_flag != stated


def normalize_flag(
    raw_flag: Optional[str],
    val_num: Optional[float],
    op_sym: Optional[str],
    qual_val: Optional[str],
    ref_range: Optional[str],
) -> Tuple[Optional[str], str]:
    """Return (original_flag, normalized_status_flag)."""
    orig = raw_flag.strip() if raw_flag and raw_flag.strip() else None
    if orig:
        mapped = FLAG_TOKENS.get(orig.lower())
        if mapped:
            return orig, mapped

    if qual_val:
        ql = qual_val.lower()
        if ql in {"positive", "reactive", "present", "detected"}:
            return orig, "abnormal"
        if ql in {"negative", "non-reactive", "nonreactive", "absent", "not detected", "nil", "normal"}:
            return orig, "normal"
        return orig, "unknown"

    if val_num is None or not ref_range:
        return orig, "unknown"

    rng = re.search(
        r"([-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)\s*[-–—to]+\s*([-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)",
        ref_range,
        re.I,
    )
    if rng:
        lo, hi = float(rng.group(1)), float(rng.group(2))
        if lo <= hi:
            if val_num < lo or (op_sym in {"<", "<="} and val_num <= lo):
                return orig, "low"
            if val_num > hi or (op_sym in {">", ">="} and val_num >= hi):
                return orig, "high"
            return orig, "normal"

    upper = re.match(r"^<\s*=?\s*([-+]?\d+(?:\.\d+)?)$", ref_range.strip())
    if upper:
        return orig, ("high" if val_num > float(upper.group(1)) else "normal")

    lower = re.match(r"^>\s*=?\s*([-+]?\d+(?:\.\d+)?)$", ref_range.strip())
    if lower:
        return orig, ("low" if val_num < float(lower.group(1)) else "normal")

    return orig, "unknown"


def extract_dates_from_text(text: str) -> Tuple[Optional[str], Optional[str]]:
    """Return (report_date, collection_date) normalized to ISO YYYY-MM-DD when unambiguous."""
    report_date: Optional[str] = None
    collection_date: Optional[str] = None

    def _parse(cand: str) -> Optional[str]:
        try:
            dt = date_parser.parse(cand, fuzzy=True, dayfirst=True)
            if 1990 <= dt.year <= 2035:
                return dt.strftime("%Y-%m-%d")
        except Exception:
            return None
        return None

    date_pat = r"([0-9]{1,2}[\s/\-][A-Za-z0-9]{2,9}[\s/\-][0-9]{2,4}|[0-9]{4}-[0-9]{2}-[0-9]{2})"
    m_rep = re.search(rf"(?:report(?:ed)?\s*date|reported|issued|date)\s*[:\-]?\s*{date_pat}", text, re.I)
    if m_rep:
        report_date = _parse(m_rep.group(1))

    m_col = re.search(rf"(?:collected|collection\s*date|sample\s*date|drawn)\s*[:\-]?\s*{date_pat}", text, re.I)
    if m_col:
        collection_date = _parse(m_col.group(1))

    if not report_date:
        m_any = re.search(
            r"\b([0-9]{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+[0-9]{4}"
            r"|[0-9]{4}-[0-9]{2}-[0-9]{2}|[0-9]{1,2}/[0-9]{1,2}/[0-9]{4}|[0-9]{1,2}-[0-9]{1,2}-[0-9]{4})\b",
            text,
            re.I,
        )
        if m_any:
            report_date = _parse(m_any.group(1))

    return report_date, collection_date
