"""Black-box comparison of the baseline and MEDRAS Vision document readers."""
from __future__ import annotations

import re
import time
from collections import Counter
from hashlib import sha256
from time import perf_counter

from .checks import Blocked, Client, expect
from .metrics import accuracy
from .vision_fixtures import (
    ExpectedTableField,
    TableReadingFixture,
    table_reading_fixtures,
)

_NUMBER = re.compile(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?")


def _number(value) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _same_number(actual, expected: float) -> bool:
    parsed = _number(actual)
    return parsed is not None and abs(parsed - expected) <= max(1e-6, abs(expected) * 1e-9)


def _same_date(actual, expected: str) -> bool:
    if not actual:
        return False
    raw = str(actual).strip()
    if raw[:10] == expected:
        return True
    from .checks import _same_date as check_date

    return check_date(raw, expected)


def _range_numbers(value) -> tuple[float, ...]:
    return tuple(float(number) for number in _NUMBER.findall(str(value or "")))


def _same_range(actual, expected: str) -> bool:
    left = _range_numbers(actual)
    right = _range_numbers(expected)
    return len(left) == len(right) and all(
        abs(a - b) <= max(1e-6, abs(b) * 1e-9) for a, b in zip(left, right)
    )


def _flag(value) -> str:
    raw = str(value or "").strip().casefold()
    if raw in {"h", "high", "abnormal high"}:
        return "high"
    if raw in {"l", "low", "abnormal low"}:
        return "low"
    if raw in {"n", "normal", "within range"}:
        return "normal"
    return raw


def _score_candidate(expected: ExpectedTableField, actual: dict) -> tuple[int, ...]:
    return (
        int(actual.get("page_number") == expected.page),
        int(_same_date(actual.get("observed_date"), expected.report_date)),
        int(_same_number(actual.get("value_numeric"), expected.value)),
        int(str(actual.get("unit") or "").strip().casefold() == expected.unit.casefold()),
        int(_same_range(actual.get("reference_range"), expected.reference_range)),
    )


def _evaluate_fixture(
    fixture: TableReadingFixture, status: dict, source_matches: bool
) -> dict:
    observations = status.get("observations")
    if not isinstance(observations, list):
        observations = []

    used: set[int] = set()
    field_results = []
    review_cases = []
    missing = 0
    incorrect_values = 0
    incorrect_fields = 0
    row_association_errors = 0
    substituted_ranges = 0
    exact_value = 0
    exact_unit = 0
    exact_date = 0
    exact_page = 0
    exact_range = 0
    exact_flag = 0
    complete = 0

    for expected in fixture.expected_fields:
        candidates = [
            (idx, row)
            for idx, row in enumerate(observations)
            if idx not in used and row.get("canonical_metric") == expected.metric
        ]
        if candidates:
            idx, actual = max(candidates, key=lambda pair: _score_candidate(expected, pair[1]))
            used.add(idx)
        else:
            actual = None

        if actual is None or actual.get("value_numeric") is None:
            missing += 1
        value_ok = actual is not None and _same_number(actual.get("value_numeric"), expected.value)
        unit_ok = (
            actual is not None
            and str(actual.get("unit") or "").strip().casefold() == expected.unit.casefold()
        )
        actual_date = actual.get("observed_date") if actual else None
        date_ok = _same_date(actual_date, expected.report_date)
        page_ok = actual is not None and actual.get("page_number") == expected.page
        range_ok = actual is not None and _same_range(actual.get("reference_range"), expected.reference_range)
        flag_ok = actual is not None and _flag(actual.get("status_flag")) == expected.flag.casefold()
        parsed_actual = _number(actual.get("value_numeric")) if actual else None
        range_values = _range_numbers(expected.reference_range)
        range_substitution = (
            parsed_actual is not None
            and not value_ok
            and any(abs(parsed_actual - edge) <= max(1e-6, abs(edge) * 1e-9) for edge in range_values)
        )
        review_required = bool(
            actual
            and (
                actual.get("needs_review") is True
                or actual.get("verification_status") == "needs_review"
            )
        )
        exact_value += int(value_ok)
        exact_unit += int(unit_ok)
        exact_date += int(date_ok)
        exact_page += int(page_ok)
        exact_range += int(range_ok)
        exact_flag += int(flag_ok)
        incorrect_values += int(actual is not None and actual.get("value_numeric") is not None and not value_ok)
        field_mismatch = actual is not None and not all(
            (value_ok, unit_ok, date_ok, page_ok, range_ok, flag_ok)
        )
        incorrect_fields += int(field_mismatch)
        row_association_error = actual is not None and not (date_ok and page_ok)
        row_association_errors += int(row_association_error)
        substituted_ranges += int(range_substitution)
        if review_required:
            review_cases.append(
                {
                    "fixture": fixture.name,
                    "metric": expected.metric,
                    "page": actual.get("page_number"),
                    "review_status": actual.get("verification_status"),
                    "value_present": actual.get("value_numeric") is not None,
                }
            )
        if actual is not None and all((value_ok, unit_ok, date_ok, page_ok, range_ok, flag_ok)):
            complete += 1

        field_results.append(
            {
                "metric": expected.metric,
                "label": expected.label,
                "page_expected": expected.page,
                "date_expected": expected.report_date,
                "value_expected": expected.value,
                "unit_expected": expected.unit,
                "reference_range_expected": expected.reference_range,
                "flag_expected": expected.flag,
                "page_actual": actual.get("page_number") if actual else None,
                "date_actual": actual_date,
                "value_actual": actual.get("value_numeric") if actual else None,
                "unit_actual": actual.get("unit") if actual else None,
                "reference_range_actual": actual.get("reference_range") if actual else None,
                "flag_actual": actual.get("status_flag") if actual else None,
                "missing": actual is None or actual.get("value_numeric") is None,
                "incorrect_value": actual is not None and actual.get("value_numeric") is not None and not value_ok,
                "incorrect_field": field_mismatch,
                "row_association_error": row_association_error,
                "reference_range_substitution": range_substitution,
                "review_required": review_required,
                "value_correct": value_ok,
                "unit_correct": unit_ok,
                "date_correct": date_ok,
                "page_correct": page_ok,
                "reference_range_correct": range_ok,
                "flag_correct": flag_ok,
            }
        )

    unexpected = [row for idx, row in enumerate(observations) if idx not in used]
    denominator = len(fixture.expected_fields)
    metrics = {
        "expected_fields": denominator,
        "complete_fields": complete,
        "complete_field_accuracy": accuracy(complete, denominator),
        "exact_value_accuracy": accuracy(exact_value, denominator),
        "unit_accuracy": accuracy(exact_unit, denominator),
        "date_accuracy": accuracy(exact_date, denominator),
        "page_accuracy": accuracy(exact_page, denominator),
        "reference_range_accuracy": accuracy(exact_range, denominator),
        "flag_accuracy": accuracy(exact_flag, denominator),
        "missing_values": missing,
        "incorrect_values": incorrect_values,
        "incorrect_fields": incorrect_fields,
        "wrong_row_associations": row_association_errors,
        "reference_range_substitutions": substituted_ranges,
        "unexpected_observations": len(unexpected),
        "review_required_count": len(review_cases),
    }
    return {
        "source_bytes_match": source_matches,
        "expected_page_count": fixture.page_count,
        "actual_page_count": status.get("page_count"),
        "page_count_correct": status.get("page_count") == fixture.page_count,
        "metrics": metrics,
        "fields": field_results,
        "review_required_cases": review_cases,
        "unexpected_observation_metrics": [
            {
                "canonical_metric": row.get("canonical_metric"),
                "page": row.get("page_number"),
                "value": row.get("value_numeric"),
                "unit": row.get("unit"),
                "needs_review": bool(row.get("needs_review")),
            }
            for row in unexpected
        ],
    }


def _reader_summary(label: str, url: str | None, fixtures: dict[str, TableReadingFixture]) -> tuple[dict, list[dict]]:
    entries = []
    result_rows = []
    if not url:
        for key in fixtures:
            result_rows.append(
                {
                    "id": f"{label}_{key}",
                    "suite": "vision_table_reading",
                    "status": "NOT TESTED",
                    "duration_ms": 0.0,
                    "detail": f"No {label} reader URL configured",
                }
            )
        return {"configured": False, "fixtures": {}}, result_rows

    timings: list[tuple[str, float]] = []
    client = Client(url.rstrip("/"), timings)
    owned_documents: list[str] = []
    app_version = None
    extraction_versions: set[str] = set()
    overall_started = perf_counter()
    try:
        health = expect(client.api("/health"), 200).json()
        if health.get("status") != "ok" or health.get("database") != "connected":
            raise Blocked("Reader health or database is not ready")
        app_version = health.get("version")
        client.session()
    except (Blocked, AssertionError, ValueError) as exc:
        detail = str(exc) or "Reader health/session check failed"
        for key in fixtures:
            result_rows.append(
                {
                    "id": f"{label}_{key}",
                    "suite": "vision_table_reading",
                    "status": "BLOCKED",
                    "duration_ms": 0.0,
                    "detail": detail[:240],
                }
            )
        return {
            "configured": True,
            "application_version": app_version,
            "fixtures": {},
            "total_duration_ms": round((perf_counter() - overall_started) * 1000, 2),
        }, result_rows

    try:
        for key, fixture in fixtures.items():
            started = perf_counter()
            document_id = None
            try:
                upload_started = perf_counter()
                upload_reply = expect(client.api("/documents", "POST", upload=fixture), 200, 201)
                upload_duration_ms = round((perf_counter() - upload_started) * 1000, 2)
                upload_data = upload_reply.json()
                document_id = upload_data.get("document_id")
                if not document_id:
                    raise AssertionError("Upload succeeded without a document ID")
                owned_documents.append(document_id)

                processing_started = perf_counter()
                deadline = time.monotonic() + 70
                while True:
                    status = expect(client.api(f"/documents/{document_id}/status"), 200).json()
                    state = str(status.get("status") or "").casefold()
                    stage = str(status.get("processing_stage") or "").casefold()
                    if status.get("observations") is not None and state not in {"processing", "queued"}:
                        break
                    if state in {"failed", "error"} or stage in {"failed", "error"}:
                        raise AssertionError("Reader reported document processing failure")
                    if time.monotonic() >= deadline:
                        raise Blocked("Document processing did not reach a terminal state in 70 seconds")
                    time.sleep(0.5)
                processing_duration_ms = round((perf_counter() - processing_started) * 1000, 2)
                extraction_version = status.get("extraction_version")
                if extraction_version is not None:
                    extraction_versions.add(str(extraction_version))
                source_reply = expect(client.api(f"/documents/{document_id}/source"), 200)
                source_matches = sha256(source_reply.data).digest() == sha256(fixture.contents).digest()
                outcome = _evaluate_fixture(fixture, status, source_matches)
                outcome["timings_ms"] = {
                    "upload": upload_duration_ms,
                    "processing_and_status": processing_duration_ms,
                    "total": round((perf_counter() - started) * 1000, 2),
                }
                outcome["extraction_version"] = extraction_version
                entries.append(outcome)

                metrics = outcome["metrics"]
                failures = (
                    not source_matches
                    or not outcome["page_count_correct"]
                    or metrics["missing_values"] > 0
                    or metrics["incorrect_values"] > 0
                    or metrics["incorrect_fields"] > 0
                    or metrics["wrong_row_associations"] > 0
                    or metrics["reference_range_substitutions"] > 0
                    or metrics["unexpected_observations"] > 0
                    or metrics["complete_fields"] != metrics["expected_fields"]
                )
                result_rows.append(
                    {
                        "id": f"{label}_{key}",
                        "suite": "vision_table_reading",
                        "status": "FAIL" if failures else "PASS",
                        "duration_ms": outcome["timings_ms"]["total"],
                        "detail": (
                            f"complete={metrics['complete_fields']}/{metrics['expected_fields']}; "
                            f"missing={metrics['missing_values']}; wrong={metrics['incorrect_values']}; "
                            f"range_substitutions={metrics['reference_range_substitutions']}; "
                            f"review={metrics['review_required_count']}"
                        ),
                    }
                )
            except Blocked as exc:
                entries.append(
                    {"metrics": {}, "error": str(exc), "timings_ms": {"total": round((perf_counter() - started) * 1000, 2)}}
                )
                result_rows.append(
                    {
                        "id": f"{label}_{key}",
                        "suite": "vision_table_reading",
                        "status": "BLOCKED",
                        "duration_ms": round((perf_counter() - started) * 1000, 2),
                        "detail": str(exc)[:240],
                    }
                )
            except (AssertionError, ValueError, KeyError) as exc:
                entries.append(
                    {"metrics": {}, "error": str(exc), "timings_ms": {"total": round((perf_counter() - started) * 1000, 2)}}
                )
                result_rows.append(
                    {
                        "id": f"{label}_{key}",
                        "suite": "vision_table_reading",
                        "status": "FAIL",
                        "duration_ms": round((perf_counter() - started) * 1000, 2),
                        "detail": (str(exc) or type(exc).__name__)[:240],
                    }
                )
    finally:
        cleanup_errors = []
        for document_id in owned_documents:
            try:
                deleted = client.api(f"/documents/{document_id}", "DELETE")
                if deleted.status not in {200, 204, 404}:
                    cleanup_errors.append(deleted.status)
            except (Blocked, OSError):
                cleanup_errors.append("request_failed")
        if cleanup_errors:
            result_rows.append(
                {
                    "id": f"{label}_cleanup",
                    "suite": "vision_table_reading",
                    "status": "FAIL",
                    "duration_ms": 0.0,
                    "detail": f"Could not remove {len(cleanup_errors)} runner-owned synthetic upload(s)",
                }
            )

    expected_count = sum(len(f.expected_fields) for f in fixtures.values())
    metric_names = (
        "complete_fields",
        "exact_value_accuracy",
        "unit_accuracy",
        "date_accuracy",
        "page_accuracy",
        "reference_range_accuracy",
        "flag_accuracy",
    )
    totals = Counter()
    for entry in entries:
        metrics = entry.get("metrics", {})
        totals["missing_values"] += metrics.get("missing_values", 0)
        totals["incorrect_values"] += metrics.get("incorrect_values", 0)
        totals["incorrect_fields"] += metrics.get("incorrect_fields", 0)
        totals["wrong_row_associations"] += metrics.get("wrong_row_associations", 0)
        totals["reference_range_substitutions"] += metrics.get("reference_range_substitutions", 0)
        totals["unexpected_observations"] += metrics.get("unexpected_observations", 0)
        totals["review_required_count"] += metrics.get("review_required_count", 0)
        for name in metric_names:
            value = metrics.get(name)
            if name == "complete_fields":
                totals[name] += value or 0
            elif value:
                totals[name] += value["correct"]

    summary = {
        "configured": True,
        "application_version": app_version,
        "extraction_versions": sorted(extraction_versions),
        "expected_fields": expected_count,
        "complete_field_accuracy": accuracy(totals["complete_fields"], expected_count),
        "exact_value_accuracy": accuracy(totals["exact_value_accuracy"], expected_count),
        "unit_accuracy": accuracy(totals["unit_accuracy"], expected_count),
        "date_accuracy": accuracy(totals["date_accuracy"], expected_count),
        "page_accuracy": accuracy(totals["page_accuracy"], expected_count),
        "reference_range_accuracy": accuracy(totals["reference_range_accuracy"], expected_count),
        "flag_accuracy": accuracy(totals["flag_accuracy"], expected_count),
        "missing_values": totals["missing_values"],
        "incorrect_values": totals["incorrect_values"],
        "incorrect_fields": totals["incorrect_fields"],
        "wrong_row_associations": totals["wrong_row_associations"],
        "reference_range_substitutions": totals["reference_range_substitutions"],
        "unexpected_observations": totals["unexpected_observations"],
        "review_required_count": totals["review_required_count"],
        "review_required_cases": [
            case
            for entry in entries
            for case in entry.get("review_required_cases", [])
        ],
        "fixture_results": dict(zip(fixtures.keys(), entries)),
        "fixture_timings_ms": {
            key: value.get("timings_ms", {})
            for key, value in zip(fixtures.keys(), entries)
        },
        "total_duration_ms": round((perf_counter() - overall_started) * 1000, 2),
    }
    return summary, result_rows


def run_comparison(baseline_url: str | None, vision_url: str | None) -> tuple[dict, list[dict], int]:
    """Run identical generated bytes against both public API-compatible reader targets."""
    fixtures = table_reading_fixtures()
    baseline, baseline_rows = _reader_summary("baseline", baseline_url, fixtures)
    vision, vision_rows = _reader_summary("vision", vision_url, fixtures)
    report_metrics = {
        "fixture_corpus": {
            "fixture_count": len(fixtures),
            "expected_field_count": sum(len(item.expected_fields) for item in fixtures.values()),
            "fixture_sha256": {key: sha256(item.contents).hexdigest() for key, item in fixtures.items()},
            "coverage": [
                "multi-column and borderless layouts",
                "reordered headers and multiple tables per page",
                "Blood Urea and BUN in the same report",
                "historical repeats and page-specific dates",
                "multi-number reference intervals and range-substitution detection",
                "decimal and scientific notation",
                "low/high flags and multiline analyte labels",
                "native, scanned multipage PDF, and synthetic photo-style JPEG",
            ],
        },
        "baseline_reader": baseline,
        "medras_vision_reader": vision,
        "comparison": {
            "same_fixture_hashes_for_configured_readers": baseline.get("configured", False)
            and vision.get("configured", False),
            "comparison_ready": baseline.get("configured", False) and vision.get("configured", False),
            "release_gate": "Both readers need complete field-level results; HTTP status alone is not acceptance.",
        },
    }
    rows = baseline_rows + vision_rows
    incomplete = any(row["status"] in {"FAIL", "BLOCKED", "NOT TESTED"} for row in rows)
    return report_metrics, rows, int(incomplete)
