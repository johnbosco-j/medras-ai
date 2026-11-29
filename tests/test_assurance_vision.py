from backend.app.services.document import fixture_pdf

from assurance.vision_compare import _evaluate_fixture
from assurance.vision_fixtures import table_reading_fixtures


def test_unseen_fixture_corpus_covers_table_reading_risks():
    fixtures = table_reading_fixtures()
    assert set(fixtures) == {
        "renal_history",
        "borderless_reordered",
        "scanned_multipage",
        "photographed_table",
    }

    history = fixtures["renal_history"]
    with fixture_pdf.InspectedDocument(history.contents) as document:
        history_pages = [page.get_text() for page in document]
    assert len(history_pages) == 2
    text = "\n".join(history_pages)
    assert "Blood Urea" in text and "Blood Urea Nitrogen (BUN)" in text
    assert "2.45E5" in text and "2.61E5" in text
    assert "Glycated" in text and "Hemoglobin (HbA1c)" in text
    assert sum("Test / investigation" in page for page in history_pages) == 1
    assert sum("Test name" in page for page in history_pages) == 2

    borderless = fixtures["borderless_reordered"]
    with fixture_pdf.InspectedDocument(borderless.contents) as document:
        borderless_text = document[0].get_text()
    assert "Reference range" in borderless_text
    assert "Examination" in borderless_text
    assert "1.39e2" in borderless_text and "6.8e1" in borderless_text

    scanned = fixtures["scanned_multipage"]
    with fixture_pdf.InspectedDocument(scanned.contents) as document:
        assert len(document) == 2
        assert all(not page.get_text().strip() for page in document)
    photo = fixtures["photographed_table"]
    assert photo.contents.startswith(b"\xff\xd8\xff")
    assert {item.media_type for item in fixtures.values()} == {
        "application/pdf",
        "image/jpeg",
    }

    urea_bun_same_report = {
        (item.metric, item.report_date)
        for item in history.expected_fields
        if item.metric in {"blood_urea", "bun"}
    }
    assert ("blood_urea", "2026-10-02") in urea_bun_same_report
    assert ("bun", "2026-10-02") in urea_bun_same_report
    assert any(item.flag == "HIGH" for item in history.expected_fields)
    assert any(item.flag == "LOW" for item in history.expected_fields)
    assert all(len(item.reference_range.split("-")) == 2 for fixture in fixtures.values()
               for item in fixture.expected_fields)


def _actual_rows(fixture):
    return [
        {
            "canonical_metric": item.metric,
            "metric_name": item.label,
            "value_numeric": item.value,
            "unit": item.unit,
            "observed_date": item.report_date,
            "page_number": item.page,
            "reference_range": item.reference_range,
            "status_flag": item.flag.lower(),
            "needs_review": False,
            "verification_status": "unverified",
        }
        for item in fixture.expected_fields
    ]


def test_comparison_metrics_detect_reference_endpoint_as_measured_value():
    fixture = table_reading_fixtures()["borderless_reordered"]
    observations = _actual_rows(fixture)
    observations[0]["value_numeric"] = 15.0
    outcome = _evaluate_fixture(
        fixture,
        {"page_count": fixture.page_count, "observations": observations},
        source_matches=True,
    )
    assert outcome["metrics"]["expected_fields"] == 4
    assert outcome["metrics"]["incorrect_values"] == 1
    assert outcome["metrics"]["reference_range_substitutions"] == 1
    assert outcome["metrics"]["complete_fields"] == 3
    assert outcome["metrics"]["incorrect_fields"] == 1
    assert outcome["fields"][0]["reference_range_substitution"] is True


def test_comparison_metrics_detect_wrong_page_or_date_association():
    fixture = table_reading_fixtures()["renal_history"]
    observations = _actual_rows(fixture)
    observations[0]["page_number"] = 2
    observations[0]["observed_date"] = "2026-11-09"
    outcome = _evaluate_fixture(
        fixture,
        {"page_count": fixture.page_count, "observations": observations},
        source_matches=True,
    )
    assert outcome["metrics"]["wrong_row_associations"] == 1
    assert outcome["metrics"]["incorrect_fields"] == 1
    assert outcome["fields"][0]["row_association_error"] is True


def test_comparison_metrics_count_missing_fields_and_review_cases():
    fixture = table_reading_fixtures()["photographed_table"]
    observations = _actual_rows(fixture)
    observations[0]["needs_review"] = True
    observations.pop()
    outcome = _evaluate_fixture(
        fixture,
        {"page_count": fixture.page_count, "observations": observations},
        source_matches=True,
    )
    assert outcome["metrics"]["missing_values"] == 1
    assert outcome["metrics"]["review_required_count"] == 1
    assert outcome["review_required_cases"][0]["metric"] == "creatinine"

