"""Conservative evidence checks and arithmetic on comparable observations."""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Sequence, Union

from .evidence import Chunk, SourceRef, safe_chunk
from .nlp import normalized

Numeric = Union[str, int, Decimal, float]


def decimal_number(value: Numeric) -> Decimal:
    try:
        number = Decimal(str(value))
    except InvalidOperation as error:
        raise ValueError("expected a decimal number") from error
    if not number.is_finite() or len(number.as_tuple().digits) > 18 or not -12 <= number.adjusted() <= 12:
        raise ValueError("number outside supported finite decimal range")
    return number


def canonical_unit(unit: str) -> str:
    # SI prefix case matters. Normalize only explicit equivalent typography.
    result = re.sub(r"\s+", "", unit.strip()).replace("μ", "µ").replace("⁹", "^9").replace("⁶", "^6")
    return {"mg/dl": "mg/dL", "g/dl": "g/dL", "mmol/l": "mmol/L", "µl": "µL",
            "ug": "µg", "mcg": "µg", "mL": "mL", "ml": "mL", "g/l": "g/L"}.get(result, result)


def units_compatible(first: str | None, second: str | None) -> bool:
    return bool(first and second and canonical_unit(first) and canonical_unit(first) == canonical_unit(second))


@dataclass(frozen=True)
class Observation:
    metric: str
    value: Numeric | None
    unit: str | None
    source: SourceRef
    observed_on: date | None = None
    specimen: str | None = None
    method: str | None = None
    context: str | None = None
    reference_range: str | None = None
    needs_review: bool = False


@dataclass(frozen=True)
class ObservationComparison:
    status: str
    previous: Observation
    current: Observation
    delta: Decimal | None = None
    reason: str | None = None


def supports_observation(observation: Observation) -> bool:
    """Check an explicit reading on a single labelled line, excluding reference ranges."""
    if (observation.value is None or not observation.unit or not observation.metric.strip()
            or observation.needs_review or not safe_chunk(Chunk(observation.source))
            or observation.source.confidence is None or observation.source.confidence < 0.75):
        return False
    metric = re.escape(normalized(observation.metric.strip()))
    for line in observation.source.snippet.splitlines():
        match = re.match(rf"^\s*{metric}(?:\s*[:=]\s*|\s+)(-?\d+(?:\.\d+)?)\s*([^\s;,(]+)"
                         r"(?:\s+(?:[HL]|high|low|reference range[: ].*)|\s*\([^)]*\))?\s*$",
                         line.strip(), re.I)
        # Case is ignored on the analyte label only. Preserve the unit glyphs from the original.
        if not match or not units_compatible(observation.unit, match[2]):
            continue
        try:
            if decimal_number(match[1]) == decimal_number(observation.value):
                return True
        except ValueError:
            continue
    return False


def observation_chunk(observation: Observation) -> Chunk:
    return Chunk(observation.source, kind="observation", recorded_on=observation.observed_on,
                 needs_review=not supports_observation(observation))


def compare_observations(previous: Observation, current: Observation) -> ObservationComparison:
    if previous.source.patient_id != current.source.patient_id:
        raise ValueError("observations must be patient-scoped")
    for reason, failed in (
        ("different_test", not previous.metric.strip() or normalized(previous.metric.strip()) != normalized(current.metric.strip())),
        ("different_specimen_method_or_context", any(
            normalized(a or "").strip() != normalized(b or "").strip()
            for a, b in ((previous.specimen, current.specimen), (previous.method, current.method),
                         (previous.context, current.context)))),
        ("missing_value", previous.value is None or current.value is None),
        ("incompatible_or_missing_unit", not units_compatible(previous.unit, current.unit)),
        ("missing_or_unordered_dates", not previous.observed_on or not current.observed_on
         or previous.observed_on >= current.observed_on),
        ("source_requires_review", not supports_observation(previous) or not supports_observation(current)),
    ):
        if failed:
            return ObservationComparison("review", previous, current, reason=reason)
    return ObservationComparison("comparable", previous, current,
                                 decimal_number(current.value) - decimal_number(previous.value))


@dataclass(frozen=True)
class ClaimCheck:
    supported: bool
    sources: tuple[SourceRef, ...]
    unsupported: tuple[str, ...]


def validate_medical_claims(answer: str, evidence: Sequence[Chunk], *, patient_id: str) -> ClaimCheck:
    """Verify one verbatim evidence line or a whole span with exact case, text and numbers."""
    if not patient_id.strip():
        raise ValueError("patient_id is required")
    claim = answer.strip()
    sources = tuple(chunk.source for chunk in evidence
                    if claim and chunk.source.patient_id == patient_id and safe_chunk(chunk)
                    and chunk.source.confidence is not None and chunk.source.confidence >= 0.75
                    and (claim == chunk.source.snippet.strip()
                         or claim in (line.strip() for line in chunk.source.snippet.splitlines())))
    return ClaimCheck(bool(sources), sources, () if sources else (answer,))
