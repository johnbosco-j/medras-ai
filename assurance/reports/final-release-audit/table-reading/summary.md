# MEDRAS Assurance

Target black-box reader comparison · table-reading · 2026-11-29T15:50:37.890412+00:00

PASS 0 · FAIL 4 · BLOCKED 0 · SKIPPED 0 · NOT TESTED 4

| Check | Status | Duration (ms) | Evidence |
| --- | --- | ---: | --- |
| baseline_renal_history | FAIL | 168.7 | complete=0/12; missing=12; wrong=0; range_substitutions=0; review=6 |
| baseline_borderless_reordered | FAIL | 73.4 | complete=0/4; missing=4; wrong=0; range_substitutions=0; review=2 |
| baseline_scanned_multipage | FAIL | 1434.6 | complete=0/5; missing=5; wrong=0; range_substitutions=0; review=0 |
| baseline_photographed_table | FAIL | 800.7 | complete=0/3; missing=3; wrong=0; range_substitutions=0; review=1 |
| vision_renal_history | NOT TESTED | 0.0 | No vision reader URL configured |
| vision_borderless_reordered | NOT TESTED | 0.0 | No vision reader URL configured |
| vision_scanned_multipage | NOT TESTED | 0.0 | No vision reader URL configured |
| vision_photographed_table | NOT TESTED | 0.0 | No vision reader URL configured |

## Accuracy metrics

```json
{
  "baseline_reader": {
    "application_version": "0.2.0",
    "complete_field_accuracy": {
      "accuracy": 0.0,
      "correct": 0,
      "expected": 24
    },
    "configured": true,
    "date_accuracy": {
      "accuracy": 0.25,
      "correct": 6,
      "expected": 24
    },
    "exact_value_accuracy": {
      "accuracy": 0.0,
      "correct": 0,
      "expected": 24
    },
    "expected_fields": 24,
    "extraction_versions": [],
    "fixture_results": {
      "borderless_reordered": {
        "actual_page_count": 1,
        "expected_page_count": 1,
        "extraction_version": null,
        "fields": [
          {
            "date_actual": null,
            "date_correct": false,
            "date_expected": "2026-11-18",
            "flag_actual": null,
            "flag_correct": false,
            "flag_expected": "NORMAL",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "Blood Urea",
            "metric": "blood_urea",
            "missing": true,
            "page_actual": null,
            "page_correct": false,
            "page_expected": 1,
            "reference_range_actual": null,
            "reference_range_correct": false,
            "reference_range_expected": "15 - 40",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": null,
            "unit_correct": false,
            "unit_expected": "mg/dL",
            "value_actual": null,
            "value_correct": false,
            "value_expected": 37.4
          },
          {
            "date_actual": null,
            "date_correct": false,
            "date_expected": "2026-11-18",
            "flag_actual": null,
            "flag_correct": false,
            "flag_expected": "NORMAL",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "BUN",
            "metric": "bun",
            "missing": true,
            "page_actual": null,
            "page_correct": false,
            "page_expected": 1,
            "reference_range_actual": null,
            "reference_range_correct": false,
            "reference_range_expected": "7.0 - 20.0",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": null,
            "unit_correct": false,
            "unit_expected": "mg/dL",
            "value_actual": null,
            "value_correct": false,
            "value_expected": 17.9
          },
          {
            "date_actual": "2026-11-18",
            "date_correct": true,
            "date_expected": "2026-11-18",
            "flag_actual": "unknown",
            "flag_correct": false,
            "flag_expected": "NORMAL",
            "incorrect_field": true,
            "incorrect_value": false,
            "label": "Sodium",
            "metric": "sodium",
            "missing": true,
            "page_actual": 1,
            "page_correct": true,
            "page_expected": 1,
            "reference_range_actual": null,
            "reference_range_correct": false,
            "reference_range_expected": "135 - 145",
            "reference_range_substitution": false,
            "review_required": true,
            "row_association_error": false,
            "unit_actual": null,
            "unit_correct": false,
            "unit_expected": "mmol/L",
            "value_actual": null,
            "value_correct": false,
            "value_expected": 139.0
          },
          {
            "date_actual": "2026-11-18",
            "date_correct": true,
            "date_expected": "2026-11-18",
            "flag_actual": "unknown",
            "flag_correct": false,
            "flag_expected": "LOW",
            "incorrect_field": true,
            "incorrect_value": false,
            "label": "Glucose",
            "metric": "glucose",
            "missing": true,
            "page_actual": 1,
            "page_correct": true,
            "page_expected": 1,
            "reference_range_actual": null,
            "reference_range_correct": false,
            "reference_range_expected": "70 - 100",
            "reference_range_substitution": false,
            "review_required": true,
            "row_association_error": false,
            "unit_actual": null,
            "unit_correct": false,
            "unit_expected": "mg/dL",
            "value_actual": null,
            "value_correct": false,
            "value_expected": 68.0
          }
        ],
        "metrics": {
          "complete_field_accuracy": {
            "accuracy": 0.0,
            "correct": 0,
            "expected": 4
          },
          "complete_fields": 0,
          "date_accuracy": {
            "accuracy": 0.5,
            "correct": 2,
            "expected": 4
          },
          "exact_value_accuracy": {
            "accuracy": 0.0,
            "correct": 0,
            "expected": 4
          },
          "expected_fields": 4,
          "flag_accuracy": {
            "accuracy": 0.0,
            "correct": 0,
            "expected": 4
          },
          "incorrect_fields": 2,
          "incorrect_values": 0,
          "missing_values": 4,
          "page_accuracy": {
            "accuracy": 0.5,
            "correct": 2,
            "expected": 4
          },
          "reference_range_accuracy": {
            "accuracy": 0.0,
            "correct": 0,
            "expected": 4
          },
          "reference_range_substitutions": 0,
          "review_required_count": 2,
          "unexpected_observations": 0,
          "unit_accuracy": {
            "accuracy": 0.0,
            "correct": 0,
            "expected": 4
          },
          "wrong_row_associations": 0
        },
        "page_count_correct": true,
        "review_required_cases": [
          {
            "fixture": "vision-borderless-reordered.pdf",
            "metric": "sodium",
            "page": 1,
            "review_status": null,
            "value_present": false
          },
          {
            "fixture": "vision-borderless-reordered.pdf",
            "metric": "glucose",
            "page": 1,
            "review_status": null,
            "value_present": false
          }
        ],
        "source_bytes_match": true,
        "timings_ms": {
          "processing_and_status": 10.76,
          "total": 73.38,
          "upload": 54.93
        },
        "unexpected_observation_metrics": []
      },
      "photographed_table": {
        "actual_page_count": 1,
        "expected_page_count": 1,
        "extraction_version": null,
        "fields": [
          {
            "date_actual": "2026-11-21",
            "date_correct": true,
            "date_expected": "2026-11-21",
            "flag_actual": "unknown",
            "flag_correct": false,
            "flag_expected": "NORMAL",
            "incorrect_field": true,
            "incorrect_value": false,
            "label": "Creatinine",
            "metric": "creatinine",
            "missing": true,
            "page_actual": 1,
            "page_correct": true,
            "page_expected": 1,
            "reference_range_actual": null,
            "reference_range_correct": false,
            "reference_range_expected": "0.60 - 1.20",
            "reference_range_substitution": false,
            "review_required": true,
            "row_association_error": false,
            "unit_actual": null,
            "unit_correct": false,
            "unit_expected": "mg/dL",
            "value_actual": null,
            "value_correct": false,
            "value_expected": 1.02
          },
          {
            "date_actual": null,
            "date_correct": false,
            "date_expected": "2026-11-21",
            "flag_actual": null,
            "flag_correct": false,
            "flag_expected": "NORMAL",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "Blood Urea",
            "metric": "blood_urea",
            "missing": true,
            "page_actual": null,
            "page_correct": false,
            "page_expected": 1,
            "reference_range_actual": null,
            "reference_range_correct": false,
            "reference_range_expected": "15 - 40",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": null,
            "unit_correct": false,
            "unit_expected": "mg/dL",
            "value_actual": null,
            "value_correct": false,
            "value_expected": 39.3
          },
          {
            "date_actual": null,
            "date_correct": false,
            "date_expected": "2026-11-21",
            "flag_actual": null,
            "flag_correct": false,
            "flag_expected": "NORMAL",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "BUN",
            "metric": "bun",
            "missing": true,
            "page_actual": null,
            "page_correct": false,
            "page_expected": 1,
            "reference_range_actual": null,
            "reference_range_correct": false,
            "reference_range_expected": "7.0 - 20.0",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": null,
            "unit_correct": false,
            "unit_expected": "mg/dL",
            "value_actual": null,
            "value_correct": false,
            "value_expected": 18.4
          }
        ],
        "metrics": {
          "complete_field_accuracy": {
            "accuracy": 0.0,
            "correct": 0,
            "expected": 3
          },
          "complete_fields": 0,
          "date_accuracy": {
            "accuracy": 0.3333333333333333,
            "correct": 1,
            "expected": 3
          },
          "exact_value_accuracy": {
            "accuracy": 0.0,
            "correct": 0,
            "expected": 3
          },
          "expected_fields": 3,
          "flag_accuracy": {
            "accuracy": 0.0,
            "correct": 0,
            "expected": 3
          },
          "incorrect_fields": 1,
          "incorrect_values": 0,
          "missing_values": 3,
          "page_accuracy": {
            "accuracy": 0.3333333333333333,
            "correct": 1,
            "expected": 3
          },
          "reference_range_accuracy": {
            "accuracy": 0.0,
            "correct": 0,
            "expected": 3
          },
          "reference_range_substitutions": 0,
          "review_required_count": 1,
          "unexpected_observations": 0,
          "unit_accuracy": {
            "accuracy": 0.0,
            "correct": 0,
            "expected": 3
          },
          "wrong_row_associations": 0
        },
        "page_count_correct": true,
        "review_required_cases": [
          {
            "fixture": "vision-photo-style-table.jpg",
            "metric": "creatinine",
            "page": 1,
            "review_status": null,
            "value_present": false
          }
        ],
        "source_bytes_match": true,
        "timings_ms": {
          "processing_and_status": 7.55,
          "total": 800.7,
          "upload": 787.26
        },
        "unexpected_observation_metrics": []
      },
      "renal_history": {
        "actual_page_count": 2,
        "expected_page_count": 2,
        "extraction_version": null,
        "fields": [
          {
            "date_actual": null,
            "date_correct": false,
            "date_expected": "2026-10-02",
            "flag_actual": null,
            "flag_correct": false,
            "flag_expected": "NORMAL",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "Blood Urea",
            "metric": "blood_urea",
            "missing": true,
            "page_actual": null,
            "page_correct": false,
            "page_expected": 1,
            "reference_range_actual": null,
            "reference_range_correct": false,
            "reference_range_expected": "15 - 40",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": null,
            "unit_correct": false,
            "unit_expected": "mg/dL",
            "value_actual": null,
            "value_correct": false,
            "value_expected": 34.6
          },
          {
            "date_actual": null,
            "date_correct": false,
            "date_expected": "2026-10-02",
            "flag_actual": null,
            "flag_correct": false,
            "flag_expected": "NORMAL",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "Blood Urea Nitrogen (BUN)",
            "metric": "bun",
            "missing": true,
            "page_actual": null,
            "page_correct": false,
            "page_expected": 1,
            "reference_range_actual": null,
            "reference_range_correct": false,
            "reference_range_expected": "7.0 - 20.0",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": null,
            "unit_correct": false,
            "unit_expected": "mg/dL",
            "value_actual": null,
            "value_correct": false,
            "value_expected": 16.8
          },
          {
            "date_actual": "2026-10-02",
            "date_correct": true,
            "date_expected": "2026-10-02",
            "flag_actual": "unknown",
            "flag_correct": false,
            "flag_expected": "NORMAL",
            "incorrect_field": true,
            "incorrect_value": false,
            "label": "Creatinine",
            "metric": "creatinine",
            "missing": true,
            "page_actual": 1,
            "page_correct": true,
            "page_expected": 1,
            "reference_range_actual": null,
            "reference_range_correct": false,
            "reference_range_expected": "0.60 - 1.20",
            "reference_range_substitution": false,
            "review_required": true,
            "row_association_error": false,
            "unit_actual": null,
            "unit_correct": false,
            "unit_expected": "mg/dL",
            "value_actual": null,
            "value_correct": false,
            "value_expected": 0.92
          },
          {
            "date_actual": "2026-10-02",
            "date_correct": true,
            "date_expected": "2026-10-02",
            "flag_actual": "unknown",
            "flag_correct": false,
            "flag_expected": "LOW",
            "incorrect_field": true,
            "incorrect_value": false,
            "label": "Hemoglobin",
            "metric": "hemoglobin",
            "missing": true,
            "page_actual": 1,
            "page_correct": true,
            "page_expected": 1,
            "reference_range_actual": null,
            "reference_range_correct": false,
            "reference_range_expected": "12.0 - 15.5",
            "reference_range_substitution": false,
            "review_required": true,
            "row_association_error": false,
            "unit_actual": null,
            "unit_correct": false,
            "unit_expected": "g/dL",
            "value_actual": null,
            "value_correct": false,
            "value_expected": 11.8
          },
          {
            "date_actual": null,
            "date_correct": false,
            "date_expected": "2026-10-02",
            "flag_actual": null,
            "flag_correct": false,
            "flag_expected": "HIGH",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "Glycated Hemoglobin (HbA1c)",
            "metric": "hba1c",
            "missing": true,
            "page_actual": null,
            "page_correct": false,
            "page_expected": 1,
            "reference_range_actual": null,
            "reference_range_correct": false,
            "reference_range_expected": "4.0 - 5.6",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": null,
            "unit_correct": false,
            "unit_expected": "%",
            "value_actual": null,
            "value_correct": false,
            "value_expected": 5.8
          },
          {
            "date_actual": "2026-10-02",
            "date_correct": true,
            "date_expected": "2026-10-02",
            "flag_actual": "unknown",
            "flag_correct": false,
            "flag_expected": "NORMAL",
            "incorrect_field": true,
            "incorrect_value": false,
            "label": "Platelet count",
            "metric": "platelets",
            "missing": true,
            "page_actual": 1,
            "page_correct": true,
            "page_expected": 1,
            "reference_range_actual": null,
            "reference_range_correct": false,
            "reference_range_expected": "150 - 450",
            "reference_range_substitution": false,
            "review_required": true,
            "row_association_error": false,
            "unit_actual": null,
            "unit_correct": false,
            "unit_expected": "/uL",
            "value_actual": null,
            "value_correct": false,
            "value_expected": 245000.0
          },
          {
            "date_actual": null,
            "date_correct": false,
            "date_expected": "2026-11-09",
            "flag_actual": null,
            "flag_correct": false,
            "flag_expected": "HIGH",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "Blood Urea",
            "metric": "blood_urea",
            "missing": true,
            "page_actual": null,
            "page_correct": false,
            "page_expected": 2,
            "reference_range_actual": null,
            "reference_range_correct": false,
            "reference_range_expected": "15 - 40",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": null,
            "unit_correct": false,
            "unit_expected": "mg/dL",
            "value_actual": null,
            "value_correct": false,
            "value_expected": 42.1
          },
          {
            "date_actual": null,
            "date_correct": false,
            "date_expected": "2026-11-09",
            "flag_actual": null,
            "flag_correct": false,
            "flag_expected": "NORMAL",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "Blood Urea Nitrogen (BUN)",
            "metric": "bun",
            "missing": true,
            "page_actual": null,
            "page_correct": false,
            "page_expected": 2,
            "reference_range_actual": null,
            "reference_range_correct": false,
            "reference_range_expected": "7.0 - 20.0",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": null,
            "unit_correct": false,
            "unit_expected": "mg/dL",
            "value_actual": null,
            "value_correct": false,
            "value_expected": 19.5
          },
          {
            "date_actual": "2026-10-02",
            "date_correct": false,
            "date_expected": "2026-11-09",
            "flag_actual": "unknown",
            "flag_correct": false,
            "flag_expected": "NORMAL",
            "incorrect_field": true,
            "incorrect_value": false,
            "label": "Creatinine",
            "metric": "creatinine",
            "missing": true,
            "page_actual": 2,
            "page_correct": true,
            "page_expected": 2,
            "reference_range_actual": null,
            "reference_range_correct": false,
            "reference_range_expected": "0.60 - 1.20",
            "reference_range_substitution": false,
            "review_required": true,
            "row_association_error": true,
            "unit_actual": null,
            "unit_correct": false,
            "unit_expected": "mg/dL",
            "value_actual": null,
            "value_correct": false,
            "value_expected": 1.07
          },
          {
            "date_actual": "2026-10-02",
            "date_correct": false,
            "date_expected": "2026-11-09",
            "flag_actual": "unknown",
            "flag_correct": false,
            "flag_expected": "NORMAL",
            "incorrect_field": true,
            "incorrect_value": false,
            "label": "Hemoglobin",
            "metric": "hemoglobin",
            "missing": true,
            "page_actual": 2,
            "page_correct": true,
            "page_expected": 2,
            "reference_range_actual": null,
            "reference_range_correct": false,
            "reference_range_expected": "12.0 - 15.5",
            "reference_range_substitution": false,
            "review_required": true,
            "row_association_error": true,
            "unit_actual": null,
            "unit_correct": false,
            "unit_expected": "g/dL",
            "value_actual": null,
            "value_correct": false,
            "value_expected": 13.2
          },
          {
            "date_actual": null,
            "date_correct": false,
            "date_expected": "2026-11-09",
            "flag_actual": null,
            "flag_correct": false,
            "flag_expected": "NORMAL",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "Glycated Hemoglobin (HbA1c)",
            "metric": "hba1c",
            "missing": true,
            "page_actual": null,
            "page_correct": false,
            "page_expected": 2,
            "reference_range_actual": null,
            "reference_range_correct": false,
            "reference_range_expected": "4.0 - 5.6",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": null,
            "unit_correct": false,
            "unit_expected": "%",
            "value_actual": null,
            "value_correct": false,
            "value_expected": 5.4
          },
          {
            "date_actual": "2026-10-02",
            "date_correct": false,
            "date_expected": "2026-11-09",
            "flag_actual": "unknown",
            "flag_correct": false,
            "flag_expected": "NORMAL",
            "incorrect_field": true,
            "incorrect_value": false,
            "label": "Platelet count",
            "metric": "platelets",
            "missing": true,
            "page_actual": 2,
            "page_correct": true,
            "page_expected": 2,
            "reference_range_actual": null,
            "reference_range_correct": false,
            "reference_range_expected": "150 - 450",
            "reference_range_substitution": false,
            "review_required": true,
            "row_association_error": true,
            "unit_actual": null,
            "unit_correct": false,
            "unit_expected": "/uL",
            "value_actual": null,
            "value_correct": false,
            "value_expected": 261000.0
          }
        ],
        "metrics": {
          "complete_field_accuracy": {
            "accuracy": 0.0,
            "correct": 0,
            "expected": 12
          },
          "complete_fields": 0,
          "date_accuracy": {
            "accuracy": 0.25,
            "correct": 3,
            "expected": 12
          },
          "exact_value_accuracy": {
            "accuracy": 0.0,
            "correct": 0,
            "expected": 12
          },
          "expected_fields": 12,
          "flag_accuracy": {
            "accuracy": 0.0,
            "correct": 0,
            "expected": 12
          },
          "incorrect_fields": 6,
          "incorrect_values": 0,
          "missing_values": 12,
          "page_accuracy": {
            "accuracy": 0.5,
            "correct": 6,
            "expected": 12
          },
          "reference_range_accuracy": {
            "accuracy": 0.0,
            "correct": 0,
            "expected": 12
          },
          "reference_range_substitutions": 0,
          "review_required_count": 6,
          "unexpected_observations": 2,
          "unit_accuracy": {
            "accuracy": 0.0,
            "correct": 0,
            "expected": 12
          },
          "wrong_row_associations": 3
        },
        "page_count_correct": true,
        "review_required_cases": [
          {
            "fixture": "vision-renal-history.pdf",
            "metric": "creatinine",
            "page": 1,
            "review_status": null,
            "value_present": false
          },
          {
            "fixture": "vision-renal-history.pdf",
            "metric": "hemoglobin",
            "page": 1,
            "review_status": null,
            "value_present": false
          },
          {
            "fixture": "vision-renal-history.pdf",
            "metric": "platelets",
            "page": 1,
            "review_status": null,
            "value_present": false
          },
          {
            "fixture": "vision-renal-history.pdf",
            "metric": "creatinine",
            "page": 2,
            "review_status": null,
            "value_present": false
          },
          {
            "fixture": "vision-renal-history.pdf",
            "metric": "hemoglobin",
            "page": 2,
            "review_status": null,
            "value_present": false
          },
          {
            "fixture": "vision-renal-history.pdf",
            "metric": "platelets",
            "page": 2,
            "review_status": null,
            "value_present": false
          }
        ],
        "source_bytes_match": true,
        "timings_ms": {
          "processing_and_status": 16.27,
          "total": 168.7,
          "upload": 128.94
        },
        "unexpected_observation_metrics": [
          {
            "canonical_metric": "hemoglobin",
            "needs_review": true,
            "page": 1,
            "unit": null,
            "value": null
          },
          {
            "canonical_metric": "hemoglobin",
            "needs_review": true,
            "page": 2,
            "unit": null,
            "value": null
          }
        ]
      },
      "scanned_multipage": {
        "actual_page_count": 2,
        "expected_page_count": 2,
        "extraction_version": null,
        "fields": [
          {
            "date_actual": null,
            "date_correct": false,
            "date_expected": "2026-09-04",
            "flag_actual": null,
            "flag_correct": false,
            "flag_expected": "NORMAL",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "Blood Urea",
            "metric": "blood_urea",
            "missing": true,
            "page_actual": null,
            "page_correct": false,
            "page_expected": 1,
            "reference_range_actual": null,
            "reference_range_correct": false,
            "reference_range_expected": "15 - 40",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": null,
            "unit_correct": false,
            "unit_expected": "mg/dL",
            "value_actual": null,
            "value_correct": false,
            "value_expected": 35.8
          },
          {
            "date_actual": null,
            "date_correct": false,
            "date_expected": "2026-09-04",
            "flag_actual": null,
            "flag_correct": false,
            "flag_expected": "NORMAL",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "BUN",
            "metric": "bun",
            "missing": true,
            "page_actual": null,
            "page_correct": false,
            "page_expected": 1,
            "reference_range_actual": null,
            "reference_range_correct": false,
            "reference_range_expected": "7.0 - 20.0",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": null,
            "unit_correct": false,
            "unit_expected": "mg/dL",
            "value_actual": null,
            "value_correct": false,
            "value_expected": 16.9
          },
          {
            "date_actual": null,
            "date_correct": false,
            "date_expected": "2026-11-12",
            "flag_actual": null,
            "flag_correct": false,
            "flag_expected": "HIGH",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "Blood Urea",
            "metric": "blood_urea",
            "missing": true,
            "page_actual": null,
            "page_correct": false,
            "page_expected": 2,
            "reference_range_actual": null,
            "reference_range_correct": false,
            "reference_range_expected": "15 - 40",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": null,
            "unit_correct": false,
            "unit_expected": "mg/dL",
            "value_actual": null,
            "value_correct": false,
            "value_expected": 40.7
          },
          {
            "date_actual": null,
            "date_correct": false,
            "date_expected": "2026-11-12",
            "flag_actual": null,
            "flag_correct": false,
            "flag_expected": "NORMAL",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "BUN",
            "metric": "bun",
            "missing": true,
            "page_actual": null,
            "page_correct": false,
            "page_expected": 2,
            "reference_range_actual": null,
            "reference_range_correct": false,
            "reference_range_expected": "7.0 - 20.0",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": null,
            "unit_correct": false,
            "unit_expected": "mg/dL",
            "value_actual": null,
            "value_correct": false,
            "value_expected": 19.1
          },
          {
            "date_actual": null,
            "date_correct": false,
            "date_expected": "2026-11-12",
            "flag_actual": null,
            "flag_correct": false,
            "flag_expected": "HIGH",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "Glycated Hemoglobin (HbA1c)",
            "metric": "hba1c",
            "missing": true,
            "page_actual": null,
            "page_correct": false,
            "page_expected": 2,
            "reference_range_actual": null,
            "reference_range_correct": false,
            "reference_range_expected": "4.0 - 5.6",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": null,
            "unit_correct": false,
            "unit_expected": "%",
            "value_actual": null,
            "value_correct": false,
            "value_expected": 5.7
          }
        ],
        "metrics": {
          "complete_field_accuracy": {
            "accuracy": 0.0,
            "correct": 0,
            "expected": 5
          },
          "complete_fields": 0,
          "date_accuracy": {
            "accuracy": 0.0,
            "correct": 0,
            "expected": 5
          },
          "exact_value_accuracy": {
            "accuracy": 0.0,
            "correct": 0,
            "expected": 5
          },
          "expected_fields": 5,
          "flag_accuracy": {
            "accuracy": 0.0,
            "correct": 0,
            "expected": 5
          },
          "incorrect_fields": 0,
          "incorrect_values": 0,
          "missing_values": 5,
          "page_accuracy": {
            "accuracy": 0.0,
            "correct": 0,
            "expected": 5
          },
          "reference_range_accuracy": {
            "accuracy": 0.0,
            "correct": 0,
            "expected": 5
          },
          "reference_range_substitutions": 0,
          "review_required_count": 0,
          "unexpected_observations": 1,
          "unit_accuracy": {
            "accuracy": 0.0,
            "correct": 0,
            "expected": 5
          },
          "wrong_row_associations": 0
        },
        "page_count_correct": true,
        "review_required_cases": [],
        "source_bytes_match": true,
        "timings_ms": {
          "processing_and_status": 8.53,
          "total": 1434.57,
          "upload": 1417.83
        },
        "unexpected_observation_metrics": [
          {
            "canonical_metric": "hemoglobin",
            "needs_review": true,
            "page": 2,
            "unit": null,
            "value": null
          }
        ]
      }
    },
    "fixture_timings_ms": {
      "borderless_reordered": {
        "processing_and_status": 10.76,
        "total": 73.38,
        "upload": 54.93
      },
      "photographed_table": {
        "processing_and_status": 7.55,
        "total": 800.7,
        "upload": 787.26
      },
      "renal_history": {
        "processing_and_status": 16.27,
        "total": 168.7,
        "upload": 128.94
      },
      "scanned_multipage": {
        "processing_and_status": 8.53,
        "total": 1434.57,
        "upload": 1417.83
      }
    },
    "flag_accuracy": {
      "accuracy": 0.0,
      "correct": 0,
      "expected": 24
    },
    "incorrect_fields": 9,
    "incorrect_values": 0,
    "missing_values": 24,
    "page_accuracy": {
      "accuracy": 0.375,
      "correct": 9,
      "expected": 24
    },
    "reference_range_accuracy": {
      "accuracy": 0.0,
      "correct": 0,
      "expected": 24
    },
    "reference_range_substitutions": 0,
    "review_required_cases": [
      {
        "fixture": "vision-renal-history.pdf",
        "metric": "creatinine",
        "page": 1,
        "review_status": null,
        "value_present": false
      },
      {
        "fixture": "vision-renal-history.pdf",
        "metric": "hemoglobin",
        "page": 1,
        "review_status": null,
        "value_present": false
      },
      {
        "fixture": "vision-renal-history.pdf",
        "metric": "platelets",
        "page": 1,
        "review_status": null,
        "value_present": false
      },
      {
        "fixture": "vision-renal-history.pdf",
        "metric": "creatinine",
        "page": 2,
        "review_status": null,
        "value_present": false
      },
      {
        "fixture": "vision-renal-history.pdf",
        "metric": "hemoglobin",
        "page": 2,
        "review_status": null,
        "value_present": false
      },
      {
        "fixture": "vision-renal-history.pdf",
        "metric": "platelets",
        "page": 2,
        "review_status": null,
        "value_present": false
      },
      {
        "fixture": "vision-borderless-reordered.pdf",
        "metric": "sodium",
        "page": 1,
        "review_status": null,
        "value_present": false
      },
      {
        "fixture": "vision-borderless-reordered.pdf",
        "metric": "glucose",
        "page": 1,
        "review_status": null,
        "value_present": false
      },
      {
        "fixture": "vision-photo-style-table.jpg",
        "metric": "creatinine",
        "page": 1,
        "review_status": null,
        "value_present": false
      }
    ],
    "review_required_count": 9,
    "total_duration_ms": 2627.17,
    "unexpected_observations": 3,
    "unit_accuracy": {
      "accuracy": 0.0,
      "correct": 0,
      "expected": 24
    },
    "wrong_row_associations": 3
  },
  "comparison": {
    "comparison_ready": false,
    "release_gate": "Both readers need complete field-level results; HTTP status alone is not acceptance.",
    "same_fixture_hashes_for_configured_readers": false
  },
  "fixture_corpus": {
    "coverage": [
      "multi-column and borderless layouts",
      "reordered headers and multiple tables per page",
      "Blood Urea and BUN in the same report",
      "historical repeats and page-specific dates",
      "multi-number reference intervals and range-substitution detection",
      "decimal and scientific notation",
      "low/high flags and multiline analyte labels",
      "native, scanned multipage PDF, and synthetic photo-style JPEG"
    ],
    "expected_field_count": 24,
    "fixture_count": 4,
    "fixture_sha256": {
      "borderless_reordered": "2953b61810fe440ae258569a5512fc168fa310e05e13d3cc24cb5659200e4c53",
      "photographed_table": "f38bbf514ad5f0c5bbeb7d0f41dedb4b692e568438b69fc8bf88f16166b22349",
      "renal_history": "6a7a5f7f7acdb9ea38b393f6dba239cad3661804a5ebf58a30ccaeb02b3070c3",
      "scanned_multipage": "6643a42d02b687b0be51219a92c70b2b4a412a978d605a28aa010dcdcf45b7ce"
    }
  },
  "medras_vision_reader": {
    "configured": false,
    "fixtures": {}
  }
}
```

Reproduce with `python -m assurance compare-tables --baseline-url http://localhost:13000 --output assurance/reports/final-release-audit/table-reading`.

Timings are round trips from the runner. Audio naturalness and microphone quality require human review.
