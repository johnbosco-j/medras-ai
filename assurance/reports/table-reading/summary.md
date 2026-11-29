# MEDRAS Assurance

Target black-box reader comparison · table-reading · 2026-11-29T17:18:09.570361+00:00

PASS 3 · FAIL 1 · BLOCKED 0 · SKIPPED 0 · NOT TESTED 4

| Check | Status | Duration (ms) | Evidence |
| --- | --- | ---: | --- |
| baseline_renal_history | NOT TESTED | 0.0 | No baseline reader URL configured |
| baseline_borderless_reordered | NOT TESTED | 0.0 | No baseline reader URL configured |
| baseline_scanned_multipage | NOT TESTED | 0.0 | No baseline reader URL configured |
| baseline_photographed_table | NOT TESTED | 0.0 | No baseline reader URL configured |
| vision_renal_history | PASS | 132.2 | complete=12/12; missing=0; wrong=0; range_substitutions=0; review=0 |
| vision_borderless_reordered | PASS | 47.4 | complete=4/4; missing=0; wrong=0; range_substitutions=0; review=0 |
| vision_scanned_multipage | FAIL | 3758.5 | complete=4/5; missing=1; wrong=0; range_substitutions=0; review=1 |
| vision_photographed_table | PASS | 1089.8 | complete=3/3; missing=0; wrong=0; range_substitutions=0; review=1 |

## Accuracy metrics

```json
{
  "baseline_reader": {
    "configured": false,
    "fixtures": {}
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
      "borderless_reordered": "a5536154b8cc23ca5616d803e6a6546f717dd720e1c099dd97376e15f63828e6",
      "photographed_table": "172f224d29682acbc106f70c3d3e8c777ddcbb6547178d5d32eae683a3cdd8da",
      "renal_history": "fdcd0646a91f2357f941c9ab850eed7f019d4b40c54a25f58dd4eb6a5d7d1ccd",
      "scanned_multipage": "4349a15746db7449fbb9874f0f48d6c268636e6f48185cfd5343c6655787efba"
    }
  },
  "medras_vision_reader": {
    "application_version": "0.2.0",
    "complete_field_accuracy": {
      "accuracy": 0.9583333333333334,
      "correct": 23,
      "expected": 24
    },
    "configured": true,
    "date_accuracy": {
      "accuracy": 1.0,
      "correct": 24,
      "expected": 24
    },
    "exact_value_accuracy": {
      "accuracy": 0.9583333333333334,
      "correct": 23,
      "expected": 24
    },
    "expected_fields": 24,
    "extraction_versions": [
      "3.0-vision"
    ],
    "fixture_results": {
      "borderless_reordered": {
        "actual_page_count": 1,
        "expected_page_count": 1,
        "extraction_version": "3.0-vision",
        "fields": [
          {
            "date_actual": "2026-11-18",
            "date_correct": true,
            "date_expected": "2026-11-18",
            "flag_actual": "normal",
            "flag_correct": true,
            "flag_expected": "NORMAL",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "Blood Urea",
            "metric": "blood_urea",
            "missing": false,
            "page_actual": 1,
            "page_correct": true,
            "page_expected": 1,
            "reference_range_actual": "15 - 40",
            "reference_range_correct": true,
            "reference_range_expected": "15 - 40",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": "mg/dL",
            "unit_correct": true,
            "unit_expected": "mg/dL",
            "value_actual": 37.4,
            "value_correct": true,
            "value_expected": 37.4
          },
          {
            "date_actual": "2026-11-18",
            "date_correct": true,
            "date_expected": "2026-11-18",
            "flag_actual": "normal",
            "flag_correct": true,
            "flag_expected": "NORMAL",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "BUN",
            "metric": "bun",
            "missing": false,
            "page_actual": 1,
            "page_correct": true,
            "page_expected": 1,
            "reference_range_actual": "7.0 - 20.0",
            "reference_range_correct": true,
            "reference_range_expected": "7.0 - 20.0",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": "mg/dL",
            "unit_correct": true,
            "unit_expected": "mg/dL",
            "value_actual": 17.9,
            "value_correct": true,
            "value_expected": 17.9
          },
          {
            "date_actual": "2026-11-18",
            "date_correct": true,
            "date_expected": "2026-11-18",
            "flag_actual": "normal",
            "flag_correct": true,
            "flag_expected": "NORMAL",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "Sodium",
            "metric": "sodium",
            "missing": false,
            "page_actual": 1,
            "page_correct": true,
            "page_expected": 1,
            "reference_range_actual": "135 - 145",
            "reference_range_correct": true,
            "reference_range_expected": "135 - 145",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": "mmol/L",
            "unit_correct": true,
            "unit_expected": "mmol/L",
            "value_actual": 139.0,
            "value_correct": true,
            "value_expected": 139.0
          },
          {
            "date_actual": "2026-11-18",
            "date_correct": true,
            "date_expected": "2026-11-18",
            "flag_actual": "low",
            "flag_correct": true,
            "flag_expected": "LOW",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "Glucose",
            "metric": "glucose",
            "missing": false,
            "page_actual": 1,
            "page_correct": true,
            "page_expected": 1,
            "reference_range_actual": "70 - 100",
            "reference_range_correct": true,
            "reference_range_expected": "70 - 100",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": "mg/dL",
            "unit_correct": true,
            "unit_expected": "mg/dL",
            "value_actual": 68.0,
            "value_correct": true,
            "value_expected": 68.0
          }
        ],
        "metrics": {
          "complete_field_accuracy": {
            "accuracy": 1.0,
            "correct": 4,
            "expected": 4
          },
          "complete_fields": 4,
          "date_accuracy": {
            "accuracy": 1.0,
            "correct": 4,
            "expected": 4
          },
          "exact_value_accuracy": {
            "accuracy": 1.0,
            "correct": 4,
            "expected": 4
          },
          "expected_fields": 4,
          "flag_accuracy": {
            "accuracy": 1.0,
            "correct": 4,
            "expected": 4
          },
          "incorrect_fields": 0,
          "incorrect_values": 0,
          "missing_values": 0,
          "page_accuracy": {
            "accuracy": 1.0,
            "correct": 4,
            "expected": 4
          },
          "reference_range_accuracy": {
            "accuracy": 1.0,
            "correct": 4,
            "expected": 4
          },
          "reference_range_substitutions": 0,
          "review_required_count": 0,
          "unexpected_observations": 0,
          "unit_accuracy": {
            "accuracy": 1.0,
            "correct": 4,
            "expected": 4
          },
          "wrong_row_associations": 0
        },
        "page_count_correct": true,
        "review_required_cases": [],
        "source_bytes_match": true,
        "timings_ms": {
          "processing_and_status": 4.38,
          "total": 47.38,
          "upload": 40.06
        },
        "unexpected_observation_metrics": []
      },
      "photographed_table": {
        "actual_page_count": 1,
        "expected_page_count": 1,
        "extraction_version": "3.0-vision",
        "fields": [
          {
            "date_actual": "2026-11-21",
            "date_correct": true,
            "date_expected": "2026-11-21",
            "flag_actual": "normal",
            "flag_correct": true,
            "flag_expected": "NORMAL",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "Creatinine",
            "metric": "creatinine",
            "missing": false,
            "page_actual": 1,
            "page_correct": true,
            "page_expected": 1,
            "reference_range_actual": "0.60 - 1.20",
            "reference_range_correct": true,
            "reference_range_expected": "0.60 - 1.20",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": "mg/dL",
            "unit_correct": true,
            "unit_expected": "mg/dL",
            "value_actual": 1.02,
            "value_correct": true,
            "value_expected": 1.02
          },
          {
            "date_actual": "2026-11-21",
            "date_correct": true,
            "date_expected": "2026-11-21",
            "flag_actual": "normal",
            "flag_correct": true,
            "flag_expected": "NORMAL",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "Blood Urea",
            "metric": "blood_urea",
            "missing": false,
            "page_actual": 1,
            "page_correct": true,
            "page_expected": 1,
            "reference_range_actual": "15 *= 40",
            "reference_range_correct": true,
            "reference_range_expected": "15 - 40",
            "reference_range_substitution": false,
            "review_required": true,
            "row_association_error": false,
            "unit_actual": "mg/dL",
            "unit_correct": true,
            "unit_expected": "mg/dL",
            "value_actual": 39.3,
            "value_correct": true,
            "value_expected": 39.3
          },
          {
            "date_actual": "2026-11-21",
            "date_correct": true,
            "date_expected": "2026-11-21",
            "flag_actual": "normal",
            "flag_correct": true,
            "flag_expected": "NORMAL",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "BUN",
            "metric": "bun",
            "missing": false,
            "page_actual": 1,
            "page_correct": true,
            "page_expected": 1,
            "reference_range_actual": "7.0 - 20.0",
            "reference_range_correct": true,
            "reference_range_expected": "7.0 - 20.0",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": "mg/dL",
            "unit_correct": true,
            "unit_expected": "mg/dL",
            "value_actual": 18.4,
            "value_correct": true,
            "value_expected": 18.4
          }
        ],
        "metrics": {
          "complete_field_accuracy": {
            "accuracy": 1.0,
            "correct": 3,
            "expected": 3
          },
          "complete_fields": 3,
          "date_accuracy": {
            "accuracy": 1.0,
            "correct": 3,
            "expected": 3
          },
          "exact_value_accuracy": {
            "accuracy": 1.0,
            "correct": 3,
            "expected": 3
          },
          "expected_fields": 3,
          "flag_accuracy": {
            "accuracy": 1.0,
            "correct": 3,
            "expected": 3
          },
          "incorrect_fields": 0,
          "incorrect_values": 0,
          "missing_values": 0,
          "page_accuracy": {
            "accuracy": 1.0,
            "correct": 3,
            "expected": 3
          },
          "reference_range_accuracy": {
            "accuracy": 1.0,
            "correct": 3,
            "expected": 3
          },
          "reference_range_substitutions": 0,
          "review_required_count": 1,
          "unexpected_observations": 0,
          "unit_accuracy": {
            "accuracy": 1.0,
            "correct": 3,
            "expected": 3
          },
          "wrong_row_associations": 0
        },
        "page_count_correct": true,
        "review_required_cases": [
          {
            "fixture": "vision-photo-style-table.jpg",
            "metric": "blood_urea",
            "page": 1,
            "review_status": "needs_review",
            "value_present": true
          }
        ],
        "source_bytes_match": true,
        "timings_ms": {
          "processing_and_status": 5.08,
          "total": 1089.83,
          "upload": 1081.0
        },
        "unexpected_observation_metrics": []
      },
      "renal_history": {
        "actual_page_count": 2,
        "expected_page_count": 2,
        "extraction_version": "3.0-vision",
        "fields": [
          {
            "date_actual": "2026-10-02",
            "date_correct": true,
            "date_expected": "2026-10-02",
            "flag_actual": "normal",
            "flag_correct": true,
            "flag_expected": "NORMAL",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "Blood Urea",
            "metric": "blood_urea",
            "missing": false,
            "page_actual": 1,
            "page_correct": true,
            "page_expected": 1,
            "reference_range_actual": "15 - 40",
            "reference_range_correct": true,
            "reference_range_expected": "15 - 40",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": "mg/dL",
            "unit_correct": true,
            "unit_expected": "mg/dL",
            "value_actual": 34.6,
            "value_correct": true,
            "value_expected": 34.6
          },
          {
            "date_actual": "2026-10-02",
            "date_correct": true,
            "date_expected": "2026-10-02",
            "flag_actual": "normal",
            "flag_correct": true,
            "flag_expected": "NORMAL",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "Blood Urea Nitrogen (BUN)",
            "metric": "bun",
            "missing": false,
            "page_actual": 1,
            "page_correct": true,
            "page_expected": 1,
            "reference_range_actual": "7.0 - 20.0",
            "reference_range_correct": true,
            "reference_range_expected": "7.0 - 20.0",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": "mg/dL",
            "unit_correct": true,
            "unit_expected": "mg/dL",
            "value_actual": 16.8,
            "value_correct": true,
            "value_expected": 16.8
          },
          {
            "date_actual": "2026-10-02",
            "date_correct": true,
            "date_expected": "2026-10-02",
            "flag_actual": "normal",
            "flag_correct": true,
            "flag_expected": "NORMAL",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "Creatinine",
            "metric": "creatinine",
            "missing": false,
            "page_actual": 1,
            "page_correct": true,
            "page_expected": 1,
            "reference_range_actual": "0.60 - 1.20",
            "reference_range_correct": true,
            "reference_range_expected": "0.60 - 1.20",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": "mg/dL",
            "unit_correct": true,
            "unit_expected": "mg/dL",
            "value_actual": 0.92,
            "value_correct": true,
            "value_expected": 0.92
          },
          {
            "date_actual": "2026-10-02",
            "date_correct": true,
            "date_expected": "2026-10-02",
            "flag_actual": "low",
            "flag_correct": true,
            "flag_expected": "LOW",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "Hemoglobin",
            "metric": "hemoglobin",
            "missing": false,
            "page_actual": 1,
            "page_correct": true,
            "page_expected": 1,
            "reference_range_actual": "12.0 - 15.5",
            "reference_range_correct": true,
            "reference_range_expected": "12.0 - 15.5",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": "g/dL",
            "unit_correct": true,
            "unit_expected": "g/dL",
            "value_actual": 11.8,
            "value_correct": true,
            "value_expected": 11.8
          },
          {
            "date_actual": "2026-10-02",
            "date_correct": true,
            "date_expected": "2026-10-02",
            "flag_actual": "high",
            "flag_correct": true,
            "flag_expected": "HIGH",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "Glycated Hemoglobin (HbA1c)",
            "metric": "hba1c",
            "missing": false,
            "page_actual": 1,
            "page_correct": true,
            "page_expected": 1,
            "reference_range_actual": "4.0 - 5.6",
            "reference_range_correct": true,
            "reference_range_expected": "4.0 - 5.6",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": "%",
            "unit_correct": true,
            "unit_expected": "%",
            "value_actual": 5.8,
            "value_correct": true,
            "value_expected": 5.8
          },
          {
            "date_actual": "2026-10-02",
            "date_correct": true,
            "date_expected": "2026-10-02",
            "flag_actual": "normal",
            "flag_correct": true,
            "flag_expected": "NORMAL",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "Platelet count",
            "metric": "platelets",
            "missing": false,
            "page_actual": 1,
            "page_correct": true,
            "page_expected": 1,
            "reference_range_actual": "150 - 450",
            "reference_range_correct": true,
            "reference_range_expected": "150 - 450",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": "/uL",
            "unit_correct": true,
            "unit_expected": "/uL",
            "value_actual": 245000.0,
            "value_correct": true,
            "value_expected": 245000.0
          },
          {
            "date_actual": "2026-11-09",
            "date_correct": true,
            "date_expected": "2026-11-09",
            "flag_actual": "high",
            "flag_correct": true,
            "flag_expected": "HIGH",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "Blood Urea",
            "metric": "blood_urea",
            "missing": false,
            "page_actual": 2,
            "page_correct": true,
            "page_expected": 2,
            "reference_range_actual": "15 - 40",
            "reference_range_correct": true,
            "reference_range_expected": "15 - 40",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": "mg/dL",
            "unit_correct": true,
            "unit_expected": "mg/dL",
            "value_actual": 42.1,
            "value_correct": true,
            "value_expected": 42.1
          },
          {
            "date_actual": "2026-11-09",
            "date_correct": true,
            "date_expected": "2026-11-09",
            "flag_actual": "normal",
            "flag_correct": true,
            "flag_expected": "NORMAL",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "Blood Urea Nitrogen (BUN)",
            "metric": "bun",
            "missing": false,
            "page_actual": 2,
            "page_correct": true,
            "page_expected": 2,
            "reference_range_actual": "7.0 - 20.0",
            "reference_range_correct": true,
            "reference_range_expected": "7.0 - 20.0",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": "mg/dL",
            "unit_correct": true,
            "unit_expected": "mg/dL",
            "value_actual": 19.5,
            "value_correct": true,
            "value_expected": 19.5
          },
          {
            "date_actual": "2026-11-09",
            "date_correct": true,
            "date_expected": "2026-11-09",
            "flag_actual": "normal",
            "flag_correct": true,
            "flag_expected": "NORMAL",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "Creatinine",
            "metric": "creatinine",
            "missing": false,
            "page_actual": 2,
            "page_correct": true,
            "page_expected": 2,
            "reference_range_actual": "0.60 - 1.20",
            "reference_range_correct": true,
            "reference_range_expected": "0.60 - 1.20",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": "mg/dL",
            "unit_correct": true,
            "unit_expected": "mg/dL",
            "value_actual": 1.07,
            "value_correct": true,
            "value_expected": 1.07
          },
          {
            "date_actual": "2026-11-09",
            "date_correct": true,
            "date_expected": "2026-11-09",
            "flag_actual": "normal",
            "flag_correct": true,
            "flag_expected": "NORMAL",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "Hemoglobin",
            "metric": "hemoglobin",
            "missing": false,
            "page_actual": 2,
            "page_correct": true,
            "page_expected": 2,
            "reference_range_actual": "12.0 - 15.5",
            "reference_range_correct": true,
            "reference_range_expected": "12.0 - 15.5",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": "g/dL",
            "unit_correct": true,
            "unit_expected": "g/dL",
            "value_actual": 13.2,
            "value_correct": true,
            "value_expected": 13.2
          },
          {
            "date_actual": "2026-11-09",
            "date_correct": true,
            "date_expected": "2026-11-09",
            "flag_actual": "normal",
            "flag_correct": true,
            "flag_expected": "NORMAL",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "Glycated Hemoglobin (HbA1c)",
            "metric": "hba1c",
            "missing": false,
            "page_actual": 2,
            "page_correct": true,
            "page_expected": 2,
            "reference_range_actual": "4.0 - 5.6",
            "reference_range_correct": true,
            "reference_range_expected": "4.0 - 5.6",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": "%",
            "unit_correct": true,
            "unit_expected": "%",
            "value_actual": 5.4,
            "value_correct": true,
            "value_expected": 5.4
          },
          {
            "date_actual": "2026-11-09",
            "date_correct": true,
            "date_expected": "2026-11-09",
            "flag_actual": "normal",
            "flag_correct": true,
            "flag_expected": "NORMAL",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "Platelet count",
            "metric": "platelets",
            "missing": false,
            "page_actual": 2,
            "page_correct": true,
            "page_expected": 2,
            "reference_range_actual": "150 - 450",
            "reference_range_correct": true,
            "reference_range_expected": "150 - 450",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": "/uL",
            "unit_correct": true,
            "unit_expected": "/uL",
            "value_actual": 261000.0,
            "value_correct": true,
            "value_expected": 261000.0
          }
        ],
        "metrics": {
          "complete_field_accuracy": {
            "accuracy": 1.0,
            "correct": 12,
            "expected": 12
          },
          "complete_fields": 12,
          "date_accuracy": {
            "accuracy": 1.0,
            "correct": 12,
            "expected": 12
          },
          "exact_value_accuracy": {
            "accuracy": 1.0,
            "correct": 12,
            "expected": 12
          },
          "expected_fields": 12,
          "flag_accuracy": {
            "accuracy": 1.0,
            "correct": 12,
            "expected": 12
          },
          "incorrect_fields": 0,
          "incorrect_values": 0,
          "missing_values": 0,
          "page_accuracy": {
            "accuracy": 1.0,
            "correct": 12,
            "expected": 12
          },
          "reference_range_accuracy": {
            "accuracy": 1.0,
            "correct": 12,
            "expected": 12
          },
          "reference_range_substitutions": 0,
          "review_required_count": 0,
          "unexpected_observations": 0,
          "unit_accuracy": {
            "accuracy": 1.0,
            "correct": 12,
            "expected": 12
          },
          "wrong_row_associations": 0
        },
        "page_count_correct": true,
        "review_required_cases": [],
        "source_bytes_match": true,
        "timings_ms": {
          "processing_and_status": 6.12,
          "total": 132.17,
          "upload": 120.22
        },
        "unexpected_observation_metrics": []
      },
      "scanned_multipage": {
        "actual_page_count": 2,
        "expected_page_count": 2,
        "extraction_version": "3.0-vision",
        "fields": [
          {
            "date_actual": "2026-09-04",
            "date_correct": true,
            "date_expected": "2026-09-04",
            "flag_actual": "normal",
            "flag_correct": true,
            "flag_expected": "NORMAL",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "Blood Urea",
            "metric": "blood_urea",
            "missing": false,
            "page_actual": 1,
            "page_correct": true,
            "page_expected": 1,
            "reference_range_actual": "15 - 40",
            "reference_range_correct": true,
            "reference_range_expected": "15 - 40",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": "mg/dL",
            "unit_correct": true,
            "unit_expected": "mg/dL",
            "value_actual": 35.8,
            "value_correct": true,
            "value_expected": 35.8
          },
          {
            "date_actual": "2026-09-04",
            "date_correct": true,
            "date_expected": "2026-09-04",
            "flag_actual": "normal",
            "flag_correct": true,
            "flag_expected": "NORMAL",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "BUN",
            "metric": "bun",
            "missing": false,
            "page_actual": 1,
            "page_correct": true,
            "page_expected": 1,
            "reference_range_actual": "7.0 - 20.0",
            "reference_range_correct": true,
            "reference_range_expected": "7.0 - 20.0",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": "mg/dL",
            "unit_correct": true,
            "unit_expected": "mg/dL",
            "value_actual": 16.9,
            "value_correct": true,
            "value_expected": 16.9
          },
          {
            "date_actual": "2026-11-12",
            "date_correct": true,
            "date_expected": "2026-11-12",
            "flag_actual": "high",
            "flag_correct": true,
            "flag_expected": "HIGH",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "Blood Urea",
            "metric": "blood_urea",
            "missing": false,
            "page_actual": 2,
            "page_correct": true,
            "page_expected": 2,
            "reference_range_actual": "15 - 40",
            "reference_range_correct": true,
            "reference_range_expected": "15 - 40",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": "mg/dL",
            "unit_correct": true,
            "unit_expected": "mg/dL",
            "value_actual": 40.7,
            "value_correct": true,
            "value_expected": 40.7
          },
          {
            "date_actual": "2026-11-12",
            "date_correct": true,
            "date_expected": "2026-11-12",
            "flag_actual": "normal",
            "flag_correct": true,
            "flag_expected": "NORMAL",
            "incorrect_field": false,
            "incorrect_value": false,
            "label": "BUN",
            "metric": "bun",
            "missing": false,
            "page_actual": 2,
            "page_correct": true,
            "page_expected": 2,
            "reference_range_actual": "7.0 - 20.0",
            "reference_range_correct": true,
            "reference_range_expected": "7.0 - 20.0",
            "reference_range_substitution": false,
            "review_required": false,
            "row_association_error": false,
            "unit_actual": "mg/dL",
            "unit_correct": true,
            "unit_expected": "mg/dL",
            "value_actual": 19.1,
            "value_correct": true,
            "value_expected": 19.1
          },
          {
            "date_actual": "2026-11-12",
            "date_correct": true,
            "date_expected": "2026-11-12",
            "flag_actual": "high",
            "flag_correct": true,
            "flag_expected": "HIGH",
            "incorrect_field": true,
            "incorrect_value": false,
            "label": "Glycated Hemoglobin (HbA1c)",
            "metric": "hba1c",
            "missing": true,
            "page_actual": 2,
            "page_correct": true,
            "page_expected": 2,
            "reference_range_actual": "4.0 - 5.6",
            "reference_range_correct": true,
            "reference_range_expected": "4.0 - 5.6",
            "reference_range_substitution": false,
            "review_required": true,
            "row_association_error": false,
            "unit_actual": "&",
            "unit_correct": false,
            "unit_expected": "%",
            "value_actual": null,
            "value_correct": false,
            "value_expected": 5.7
          }
        ],
        "metrics": {
          "complete_field_accuracy": {
            "accuracy": 0.8,
            "correct": 4,
            "expected": 5
          },
          "complete_fields": 4,
          "date_accuracy": {
            "accuracy": 1.0,
            "correct": 5,
            "expected": 5
          },
          "exact_value_accuracy": {
            "accuracy": 0.8,
            "correct": 4,
            "expected": 5
          },
          "expected_fields": 5,
          "flag_accuracy": {
            "accuracy": 1.0,
            "correct": 5,
            "expected": 5
          },
          "incorrect_fields": 1,
          "incorrect_values": 0,
          "missing_values": 1,
          "page_accuracy": {
            "accuracy": 1.0,
            "correct": 5,
            "expected": 5
          },
          "reference_range_accuracy": {
            "accuracy": 1.0,
            "correct": 5,
            "expected": 5
          },
          "reference_range_substitutions": 0,
          "review_required_count": 1,
          "unexpected_observations": 0,
          "unit_accuracy": {
            "accuracy": 0.8,
            "correct": 4,
            "expected": 5
          },
          "wrong_row_associations": 0
        },
        "page_count_correct": true,
        "review_required_cases": [
          {
            "fixture": "vision-scanned-multipage.pdf",
            "metric": "hba1c",
            "page": 2,
            "review_status": "needs_review",
            "value_present": false
          }
        ],
        "source_bytes_match": true,
        "timings_ms": {
          "processing_and_status": 5.39,
          "total": 3758.53,
          "upload": 3748.65
        },
        "unexpected_observation_metrics": []
      }
    },
    "fixture_timings_ms": {
      "borderless_reordered": {
        "processing_and_status": 4.38,
        "total": 47.38,
        "upload": 40.06
      },
      "photographed_table": {
        "processing_and_status": 5.08,
        "total": 1089.83,
        "upload": 1081.0
      },
      "renal_history": {
        "processing_and_status": 6.12,
        "total": 132.17,
        "upload": 120.22
      },
      "scanned_multipage": {
        "processing_and_status": 5.39,
        "total": 3758.53,
        "upload": 3748.65
      }
    },
    "flag_accuracy": {
      "accuracy": 1.0,
      "correct": 24,
      "expected": 24
    },
    "incorrect_fields": 1,
    "incorrect_values": 0,
    "missing_values": 1,
    "page_accuracy": {
      "accuracy": 1.0,
      "correct": 24,
      "expected": 24
    },
    "reference_range_accuracy": {
      "accuracy": 1.0,
      "correct": 24,
      "expected": 24
    },
    "reference_range_substitutions": 0,
    "review_required_cases": [
      {
        "fixture": "vision-scanned-multipage.pdf",
        "metric": "hba1c",
        "page": 2,
        "review_status": "needs_review",
        "value_present": false
      },
      {
        "fixture": "vision-photo-style-table.jpg",
        "metric": "blood_urea",
        "page": 1,
        "review_status": "needs_review",
        "value_present": true
      }
    ],
    "review_required_count": 2,
    "total_duration_ms": 5088.12,
    "unexpected_observations": 0,
    "unit_accuracy": {
      "accuracy": 0.9583333333333334,
      "correct": 23,
      "expected": 24
    },
    "wrong_row_associations": 0
  }
}
```

Reproduce with `python -m assurance compare-tables --vision-url http://localhost:3000 --output .release-work/final/table-final`.

Timings are round trips from the runner. Audio naturalness and microphone quality require human review.
