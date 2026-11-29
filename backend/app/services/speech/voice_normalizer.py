"""
Voice quality normalization pipeline:
- Separates display answers from natural speakable text.
- Strips markdown, formatting artifacts, URLs, and non-spoken citation brackets.
- Normalizes dates, decimals, percentages, currency, laboratory units, and medical abbreviations
  without ever altering medication names or dosages.
- Preserves Tamil script for Tamil text and Latin script for medical terminology.
- Segments text into natural sentence-level chunks for low-latency streaming TTS.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Tuple

from dateutil import parser as date_parser

# Clinical pronunciation dictionary:
# - Exact terms are preserved in display text and optionally formatted for clear spoken rhythm.
# - Medication names & numerical dosages are NEVER altered.
MEDICAL_PRONUNCIATION_DICTIONARY: Dict[str, Dict[str, str]] = {
    "blood urea": {"display": "Blood Urea", "spoken_en": "blood urea", "spoken_ta": "blood urea"},
    "bun": {"display": "BUN", "spoken_en": "B U N", "spoken_ta": "B U N"},
    "creatinine": {"display": "Creatinine", "spoken_en": "creatinine", "spoken_ta": "creatinine"},
    "haemoglobin": {"display": "Haemoglobin", "spoken_en": "haemoglobin", "spoken_ta": "haemoglobin"},
    "hemoglobin": {"display": "Hemoglobin", "spoken_en": "haemoglobin", "spoken_ta": "haemoglobin"},
    "hba1c": {"display": "HbA1c", "spoken_en": "H b A 1 c", "spoken_ta": "H b A 1 c"},
    "egfr": {"display": "eGFR", "spoken_en": "e G F R", "spoken_ta": "e G F R"},
    "sgot": {"display": "SGOT", "spoken_en": "S G O T", "spoken_ta": "S G O T"},
    "sgpt": {"display": "SGPT", "spoken_en": "S G P T", "spoken_ta": "S G P T"},
    "ecg": {"display": "ECG", "spoken_en": "E C G", "spoken_ta": "E C G"},
    "mri": {"display": "MRI", "spoken_en": "M R I", "spoken_ta": "M R I"},
    "ultrasound": {"display": "Ultrasound", "spoken_en": "ultrasound", "spoken_ta": "ultrasound"},
    "tsh": {"display": "TSH", "spoken_en": "T S H", "spoken_ta": "T S H"},
    "wbc": {"display": "WBC", "spoken_en": "W B C", "spoken_ta": "W B C"},
    "bp": {"display": "BP", "spoken_en": "blood pressure", "spoken_ta": "blood pressure"},
}

UNIT_EXPANSIONS_EN: List[Tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bmL/min/1\.73\s*m2\b", re.I), "milliliters per minute per 1.73 square meters"),
    (re.compile(r"\bg/dL\b", re.I), "grams per deciliter"),
    (re.compile(r"\bmg/dL\b", re.I), "milligrams per deciliter"),
    (re.compile(r"\bmg/L\b", re.I), "milligrams per liter"),
    (re.compile(r"\bmmol/L\b", re.I), "millimoles per liter"),
    (re.compile(r"\bmEq/L\b", re.I), "milliequivalents per liter"),
    (re.compile(r"\bng/mL\b", re.I), "nanograms per milliliter"),
    (re.compile(r"\bpg/mL\b", re.I), "picograms per milliliter"),
    (re.compile(r"\bmIU/L\b", re.I), "milli-international units per liter"),
    (re.compile(r"\bU/L\b"), "units per liter"),
    (re.compile(r"\bmL/min\b", re.I), "milliliters per minute"),
    (re.compile(r"\bK/uL\b", re.I), "thousand per microliter"),
    (re.compile(r"\bcells/uL\b", re.I), "cells per microliter"),
    (re.compile(r"\bmm/hr\b", re.I), "millimeters per hour"),
]

UNIT_EXPANSIONS_TA: List[Tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bmL/min/1\.73\s*m2\b", re.I), "milliliters per minute per 1.73 square meters"),
    (re.compile(r"\bg/dL\b", re.I), "grams per deciliter"),
    (re.compile(r"\bmg/dL\b", re.I), "milligrams per deciliter"),
    (re.compile(r"\bmg/L\b", re.I), "milligrams per liter"),
    (re.compile(r"\bmmol/L\b", re.I), "millimoles per liter"),
    (re.compile(r"\bmEq/L\b", re.I), "milliequivalents per liter"),
    (re.compile(r"\bng/mL\b", re.I), "nanograms per milliliter"),
    (re.compile(r"\bmIU/L\b", re.I), "milli-international units per liter"),
    (re.compile(r"\bU/L\b"), "units per liter"),
    (re.compile(r"\bmL/min\b", re.I), "milliliters per minute"),
    (re.compile(r"\bK/uL\b", re.I), "thousand per microliter"),
    (re.compile(r"\bcells/uL\b", re.I), "cells per microliter"),
]

TAMIL_MONTHS = {
    1: "ஜனவரி", 2: "பிப்ரவரி", 3: "மார்ச்", 4: "ஏப்ரல்",
    5: "மே", 6: "ஜூன்", 7: "ஜூலை", 8: "ஆகஸ்ட்",
    9: "செப்டம்பர்", 10: "அக்டோபர்", 11: "நவம்பர்", 12: "டிசம்பர்",
}

ISO_DATETIME_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2})(?::\d{2})?(?:\+\d{2}:\d{2}|Z)?\b")
ISO_DATE_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
CURRENCY_RE = re.compile(r"(?:₹|Rs\.?|INR)\s*([0-9]+(?:,[0-9]+)*(?:\.[0-9]+)?)", re.I)
PERCENT_RE = re.compile(r"([0-9]+(?:\.[0-9]+)?)\s*%")
URL_RE = re.compile(r"https?://\S+", re.I)


def _format_date_spoken(raw: str, is_tamil: bool, has_time: bool = False) -> str:
    try:
        dt = date_parser.parse(raw)
    except Exception:
        return raw
    if is_tamil:
        month = TAMIL_MONTHS.get(dt.month, dt.strftime("%B"))
        base = f"{month} {dt.day}, {dt.year}"
        if has_time:
            hr = dt.hour
            period = "காலை" if hr < 12 else "மதியம்" if hr < 16 else "மாலை" if hr < 19 else "இரவு"
            hr12 = hr % 12 or 12
            if dt.minute == 0:
                return f"{base} {period} {hr12} மணிக்கு"
            return f"{base} {period} {hr12}:{dt.minute:02d} மணிக்கு"
        return base
    base = dt.strftime("%-d %B %Y") if hasattr(dt, "strftime") else raw
    if has_time:
        return f"{base} at {dt.strftime('%-I:%M %p')}"
    return base


def _expand_medical_abbreviations(text: str, is_tamil: bool) -> str:
    out = text
    # Keep medication names and exact numeric dosages untouched; only normalize standalone diagnostic terms
    for key, entry in MEDICAL_PRONUNCIATION_DICTIONARY.items():
        spoken = entry["spoken_ta"] if is_tamil else entry["spoken_en"]
        out = re.sub(rf"\b{re.escape(key)}\b", spoken, out, flags=re.I)
    return out


def prepare_speakable_text(
    display_text: str,
    language: str = "en",
    protected_terms: List[str] | None = None,
) -> Tuple[str, List[str]]:
    """
    Convert display text into natural speakable prose while preserving exact numbers,
    clinician-approved medication names, and dosages.
    Returns (speakable_text, matched_pronunciation_terms).
    """
    is_tamil = language.startswith("ta")
    is_hindi = language.startswith("hi")
    text = (display_text or "").strip()

    # Track protected medication names (never mutated) using Private Use Area sentinels
    protected_map: Dict[str, str] = {}
    for idx, term in enumerate(protected_terms or []):
        t = (term or "").strip()
        if t and len(t) >= 3:
            placeholder = f"\ue000MEDTERM{idx}\ue001"
            pattern = re.compile(re.escape(t), re.I)
            if pattern.search(text):
                protected_map[placeholder] = t
                text = pattern.sub(placeholder, text)

    # Strip non-spoken formatting artifacts, bracketed page/date tags, and raw system error codes
    text = URL_RE.sub("", text)
    text = re.sub(r"\[[^\]]*(?:\bp\.?\s*\d+|\bpage\s*\d+|\bdated\s+[^\]]+)\]", "", text, flags=re.I)
    text = re.sub(r"\b(?:ERR|HTTP|STATUS|CODE)[_:\s-]*[A-Z0-9_]*[0-9]{3,}\b", "", text)
    text = re.sub(r"[*_`#>]+", "", text)
    text = text.replace("→", ", to ").replace("—", ", ").replace("|", ". ")

    # Normalize ISO datetimes and dates
    text = ISO_DATETIME_RE.sub(lambda m: _format_date_spoken(m.group(0), is_tamil, has_time=True), text)
    text = ISO_DATE_RE.sub(lambda m: _format_date_spoken(m.group(0), is_tamil, has_time=False), text)

    # Normalize timezone noise
    text = re.sub(r"\(\s*Asia/Kolkata\s*\)", "IST" if not is_tamil else "", text, flags=re.I)

    # Normalize currency
    if is_tamil:
        text = CURRENCY_RE.sub(r"\1 ரூபாய்", text)
    elif is_hindi:
        text = CURRENCY_RE.sub(r"\1 रुपये", text)
    else:
        text = CURRENCY_RE.sub(r"\1 rupees", text)

    # Normalize percentages
    if is_tamil:
        text = PERCENT_RE.sub(r"\1 சதவீதம்", text)
    elif is_hindi:
        text = PERCENT_RE.sub(r"\1 प्रतिशत", text)
    else:
        text = PERCENT_RE.sub(r"\1 percent", text)

    # Normalize lab units
    unit_rules = UNIT_EXPANSIONS_TA if is_tamil else UNIT_EXPANSIONS_EN
    for pat, repl in unit_rules:
        text = pat.sub(repl, text)

    # Track medical terms encountered for provider telemetry / keyterms
    matched_terms: List[str] = []
    lower_snapshot = text.lower()
    for term_key, entry in MEDICAL_PRONUNCIATION_DICTIONARY.items():
        if re.search(rf"\b{re.escape(term_key)}\b", lower_snapshot):
            matched_terms.append(entry["display"])

    text = _expand_medical_abbreviations(text, is_tamil)

    # Restore protected medication names verbatim
    for placeholder, original in protected_map.items():
        text = text.replace(placeholder, original)
        matched_terms.append(original)

    # Clean whitespace & ensure natural sentence pauses
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\s+([,.!?])", r"\1", text)
    if text and text[-1] not in ".!?।":
        text += "."

    return text, sorted(set(matched_terms))


def segment_for_streaming(speakable_text: str, max_chunk_chars: int = 320) -> List[str]:
    """
    Split speakable prose along natural sentence boundaries so first audio chunk
    can begin playing immediately without cutting words or numbers.
    """
    clean = (speakable_text or "").strip()
    if not clean:
        return []
    sentences = [s.strip() for s in re.split(r"(?<=[.!?।])\s+", clean) if s.strip()]
    chunks: List[str] = []
    current = ""
    for sent in sentences:
        if len(sent) > max_chunk_chars:
            if current:
                chunks.append(current)
                current = ""
            # Split long sentence on commas/semicolons
            subparts = [p.strip() for p in re.split(r"(?<=[,;:])\s+", sent) if p.strip()]
            buf = ""
            for p in subparts:
                if len(buf) + len(p) + 1 <= max_chunk_chars:
                    buf = f"{buf} {p}".strip()
                else:
                    if buf:
                        chunks.append(buf)
                    buf = p
            if buf:
                chunks.append(buf)
        elif len(current) + len(sent) + 1 <= max_chunk_chars:
            current = f"{current} {sent}".strip()
        else:
            if current:
                chunks.append(current)
            current = sent
    if current:
        chunks.append(current)
    return chunks


@dataclass
class VoicePresentation:
    display_answer: str
    speakable_answer: str
    speech_segments: List[str] = field(default_factory=list)
    pronunciation_terms: List[str] = field(default_factory=list)


def build_voice_presentation(
    display_answer: str,
    language: str = "en",
    protected_terms: List[str] | None = None,
) -> VoicePresentation:
    speakable, terms = prepare_speakable_text(display_answer, language, protected_terms)
    segments = segment_for_streaming(speakable)
    return VoicePresentation(
        display_answer=display_answer,
        speakable_answer=speakable,
        speech_segments=segments,
        pronunciation_terms=terms,
    )
