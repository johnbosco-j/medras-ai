"""Document date and time evidence. No use of the current clock or implicit date order."""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, time
from typing import Literal

from .evidence import SourceRef
from .nlp import APPOINTMENT, INJECTION, Entity, extract_entities, matches, normalized

DateOrder = Literal["DMY", "MDY"]
MONTHS = (
    "jan january ஜனவரி जनवरी", "feb february பிப்ரவரி फरवरी फ़रवरी", "mar march மார்ச் मार्च",
    "apr april ஏப்ரல் अप्रैल", "may மே मई", "jun june ஜூன் जून", "jul july ஜூலை जुलाई",
    "aug august ஆகஸ்ட் अगस्त", "sep sept september செப்டம்பர் सितंबर",
    "oct october அக்டோபர் अक्टूबर", "nov november நவம்பர் नवंबर", "dec december டிசம்பர் दिसंबर",
)
MONTH_LOOKUP = {name: index for index, names in enumerate(MONTHS, 1) for name in names.split()}


@dataclass(frozen=True)
class DateResult:
    original: str
    status: Literal["resolved", "ambiguous", "invalid", "missing"]
    value: date | None = None
    alternatives: tuple[date, ...] = ()


def normalize_date(text: str, order: DateOrder | None = None) -> DateResult:
    if order not in ("DMY", "MDY", None):
        raise ValueError("order must be DMY or MDY")
    value = normalized(text).strip()
    if not value:
        return DateResult(text, "missing")
    candidates = []
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        candidates = [tuple(map(int, value.split("-")))]
    elif numeric := re.fullmatch(r"(\d{1,2})([/.-])(\d{1,2})(?:\2(\d{2}|\d{4}))?", value):
        first, _, second, year = numeric.groups()
        if year is None or len(year) != 4:
            return DateResult(text, "ambiguous")
        a, b = int(first), int(second)
        if order != "MDY":
            candidates.append((int(year), b, a))
        if order != "DMY":
            candidates.append((int(year), a, b))
    else:
        fields = value.replace(",", " ").split()
        if len(fields) in (2, 3):
            if fields[0] in MONTH_LOOKUP:
                fields[:2] = fields[1], fields[0]
            if fields[1] in MONTH_LOOKUP and fields[0].isdecimal():
                if len(fields) == 2 or len(fields[2]) == 2 and fields[2].isdecimal():
                    return DateResult(text, "ambiguous")
                if len(fields[2]) == 4 and fields[2].isdecimal():
                    candidates = [(int(fields[2]), MONTH_LOOKUP[fields[1]], int(fields[0]))]

    valid = []
    for components in candidates:
        try:
            valid.append(date(*components))
        except ValueError:
            continue
    alternatives = tuple(sorted(set(valid)))
    if len(alternatives) == 1:
        return DateResult(text, "resolved", alternatives[0])
    if alternatives:
        return DateResult(text, "ambiguous", alternatives=alternatives)
    return DateResult(text, "invalid")


@dataclass(frozen=True)
class Appointment:
    status: Literal["resolved", "review", "missing"]
    source: SourceRef
    date_entity: Entity | None = None
    time_entity: Entity | None = None
    on: date | None = None
    at: time | None = None
    timezone: str | None = None
    reason: str | None = None


UNCLEAR = (
    r"cancel(?:led|ed)?|reschedul(?:e|ed)|postpone(?:d)?|previous|last visit|tentative|"
    r"pending|unscheduled|no appointment|no follow[ -]?up|not scheduled|declined|"
    r"possibly|maybe|approximately|call to|book your|if needed|as needed|within|before|after|"
    r"between|around|by|due date|report date|collection date|invoice date|issued on|admission date|"
    r"tomorrow|next (?:week|month)|நாளை|ரத்து|தள்ளிவைப்பு|रद्द|स्थगित|संभावित"
)
TIMEZONE = r"(?:asia/kolkata|\bist\b|\butc\b|\bgmt\b|\b[a-z]+/[a-z_]+\b|[+-]\d{2}:?\d{2})"
APPOINTMENT_LABEL = (
    rf"^\s*(?:(?:next|booked|scheduled|अगली|अगला)\s+)?(?:{APPOINTMENT})"
    rf"(?:\s+(?:appointment|details|scheduled|on|date|booked|is)){{0,4}}\s*[:\-=]?\s*"
)
APPOINTMENT_SEPARATOR = r"\s*(?:,\s*)?(?:at\s+|நேரம்\s*[:：]?\s*|बजे\s*)?"


def normalize_clock(value: str) -> time | None:
    match = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?\s*([ap]m)?", normalized(value))
    if match is None:
        return None
    hour, minute, meridiem = match.groups()
    h, m = int(hour), int(minute or 0)
    if m > 59 or h > 23 or (meridiem and not 1 <= h <= 12):
        return None
    if meridiem:
        h = h % 12 + (12 if meridiem == "pm" else 0)
    return time(h, m)


def extract_appointment(source: SourceRef, order: DateOrder | None = None) -> Appointment:
    """Extract from a single explicit appointment field. Default timezone is caller-owned."""
    text = source.snippet
    value = normalized(text)
    if not matches(value, APPOINTMENT):
        return Appointment("missing", source, reason="no_appointment_label")
    if ("\n" in text.strip() or source.confidence is None or source.confidence < 0.75
            or matches(value, UNCLEAR + "|" + INJECTION)):
        return Appointment("review", source, reason="unclear_appointment_statement")
    dates = [e for e in extract_entities(text) if e.kind == "date"]
    zones = re.findall(TIMEZONE, value)
    # A timezone offset contains a colon too. Exclude it from the time candidates.
    times = [e for e in extract_entities(text) if e.kind == "time"]
    if len(dates) != 1 or len(times) > 1 or len(zones) > 1:
        return Appointment("review", source, reason="missing_or_multiple_date_time_fields")
    day = dates[0]
    clock = times[0] if times else None
    # Restrict machine-actionable extraction to a labelled date optionally followed by a time.
    prefix = re.fullmatch(APPOINTMENT_LABEL, normalized(text[:day.start]))
    separator = text[day.end:clock.start] if clock else ""
    tail = normalized(text[clock.end if clock else day.end:]).strip()
    tail = tail.removesuffix(".").strip()
    if not prefix or (clock and not re.fullmatch(APPOINTMENT_SEPARATOR, normalized(separator))):
        return Appointment("review", source, day, clock, reason="date_time_relationship_unclear")
    if tail and (not clock or not re.fullmatch(TIMEZONE, tail)):
        return Appointment("review", source, day, clock, reason="unrecognized_appointment_qualifier")
    parsed = normalize_date(day.text, order)
    at = normalize_clock(clock.text) if clock else None
    if parsed.status != "resolved" or clock and at is None:
        return Appointment("review", source, day, clock, reason="ambiguous_or_invalid_date_time")
    # IST can mean multiple zones. Preserve the printed string and let the backend verify it.
    return Appointment("resolved", source, day, clock, parsed.value, at, tail or None)
