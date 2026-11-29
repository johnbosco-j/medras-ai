import json

from backend.app.services.document import fixture_pdf
import pytest

from assurance.__main__ import Result, report
from assurance.checks import Blocked, Checks, Reply, _same_date
from assurance.fixtures import independent_lab_documents
from assurance.metrics import ocr_error_counts, precision_recall


def test_independent_laboratory_fixtures_cover_unseen_formats_and_ground_truth():
    fixtures = independent_lab_documents()

    assert {
        fixture.media_type for fixture in fixtures.values()
    } == {"application/pdf", "image/jpeg", "image/png"}
    assert len(fixtures) == 5

    native = fixtures["independent_native"]
    with fixture_pdf.InspectedDocument(native.contents) as document:
        assert len(document) == 2
        assert "Blood Urea: 31 mg/dL" not in document[0].get_text()
        assert "Blood Urea: 31 mg/dL" in document[1].get_text()
    scanned = fixtures["independent_scanned"]
    with fixture_pdf.InspectedDocument(scanned.contents) as document:
        assert len(document) == 1
        assert not document[0].get_text().strip()

    assert fixtures["independent_jpeg"].contents.startswith(b"\xff\xd8\xff")
    assert fixtures["independent_png"].contents.startswith(b"\x89PNG\r\n\x1a\n")
    assert len(fixtures["independent_native"].expected_observations) == 7
    assert len(fixtures["independent_absent_urea"].expected_observations) == 2
    assert all(
        row.canonical_metric != "blood_urea"
        for row in fixtures["independent_absent_urea"].expected_observations
    )


def test_ground_truth_values_dates_and_units_are_distinct():
    fixtures = independent_lab_documents()
    urea = {
        row.observed_date: (row.value, row.unit)
        for fixture in fixtures.values()
        for row in fixture.expected_observations
        if row.canonical_metric == "blood_urea"
    }

    assert urea == {
        "2026-07-14": (31.0, "mg/dL"),
        "2026-09-11": (37.0, "mg/dL"),
        "2026-10-22": (39.0, "mg/dL"),
        "2026-11-08": (33.0, "mg/dL"),
    }
    bun_units = {
        row.unit
        for fixture in fixtures.values()
        for row in fixture.expected_observations
        if row.canonical_metric == "bun"
    }
    assert bun_units == {"mg/dL"}


def test_accuracy_metric_helpers_count_errors_without_hiding_missing_fields():
    assert ocr_error_counts("Blood Urea 33 mg/dL", "Blood Urea 33 mg/dL") == {
        "character_errors": 0,
        "reference_characters": 19,
        "cer": 0.0,
        "word_errors": 0,
        "reference_words": 5,
        "wer": 0.0,
    }
    assert ocr_error_counts("blood urea", "blood area")["cer"] > 0
    scores = precision_recall(tp=3, fp=1, fn=2)
    assert scores["true_positives"] == 3
    assert scores["false_positives"] == 1
    assert scores["false_negatives"] == 2
    assert scores["precision"] == pytest.approx(0.75)
    assert scores["recall"] == pytest.approx(0.6)
    assert scores["f1"] == pytest.approx(2 * 0.75 * 0.6 / 1.35)


def test_date_comparison_accepts_iso_and_source_report_dates():
    assert _same_date("2026-11-08", "2026-11-08")
    assert _same_date("08 Nov 2026", "2026-11-08")
    assert not _same_date("08 Nov 2025", "2026-11-08")
    assert not _same_date(None, "2026-11-08")


def test_report_outputs_include_schema_and_metrics_without_session_data(tmp_path):
    report(
        tmp_path,
        {
            "target": "docker",
            "profile": "full",
            "timestamp": "2026-11-29T00:00:00+00:00",
            "reproduce": "python -m assurance run --profile full",
            "accuracy_metrics": {"field_extraction": {"precision": 0.9, "recall": 0.8}},
        },
        [Result("independent_blood_urea", "retrieval", "NOT TESTED", 0.0, "Waiting for release")],
    )

    payload = json.loads((tmp_path / "latest.json").read_text())
    assert payload["schema_version"] == 2
    assert payload["accuracy_metrics"]["field_extraction"]["recall"] == 0.8
    assert payload["results"][0]["status"] == "NOT TESTED"
    assert "field_extraction" in (tmp_path / "latest.html").read_text()
    assert "field_extraction" in (tmp_path / "summary.md").read_text()


def test_configured_llm_requires_opt_in_and_query_budget_is_enforced(tmp_path):
    protected = Checks("http://127.0.0.1:3000", "full", False, 0, tmp_path)
    calls = []

    def protected_api(path, *args, **kwargs):
        calls.append(path)
        return Reply(200, {}, b'{"llm":{"provider":"remote","configured":true}}')

    protected.first.api = protected_api
    with pytest.raises(Blocked, match="opt in"):
        protected._ask("synthetic question")
    assert calls == ["/providers/status"]
    assert protected.query_count == 0

    authorized = Checks(
        "http://127.0.0.1:3000",
        "full",
        False,
        0,
        tmp_path,
        query_budget=1,
        allow_live_queries=True,
    )
    authorized_calls = []

    def authorized_api(path, *args, **kwargs):
        authorized_calls.append(path)
        if path == "/providers/status":
            return Reply(200, {}, b'{"llm":{"provider":"remote","configured":true}}')
        return Reply(200, {}, b'{"answer":"Synthetic result."}')

    authorized.first.api = authorized_api
    authorized.first.session = lambda: "synthetic-profile"
    assert authorized._ask("synthetic question")["answer"] == "Synthetic result."
    with pytest.raises(Blocked, match="budget exhausted"):
        authorized._ask("another synthetic question")
    assert authorized.query_count == 1
    assert authorized_calls == ["/providers/status", "/query"]
