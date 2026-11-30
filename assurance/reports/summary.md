# MEDRAS Assurance

Target docker · release · 2026-11-30T03:31:55.007251+00:00

PASS 29 · FAIL 0 · BLOCKED 1 · SKIPPED 2 · NOT TESTED 3

| Check | Status | Duration (ms) | Evidence |
| --- | --- | ---: | --- |
| health | PASS | 32.9 | FastAPI 0.2.0; database connected through the same-origin proxy |
| landing | PASS | 7.0 | Landing and application shell returned HTTP 200 |
| auth_required | PASS | 40.2 | Protected responses require a server-validated session |
| isolation | PASS | 2152.2 | Cross-session and sibling-profile resource access was denied; cross-session task confirmation was rejected |
| no_store | PASS | 42.8 | Six sensitive routes return Cache-Control no-store through the proxy |
| csrf | PASS | 2.4 | Foreign-origin mutation was rejected |
| provider_fallback | SKIPPED | 31.4 | Target has a live provider; no credits charged for this check |
| text_pdf | PASS | 15.5 | Two extracted laboratory values matched the two-page PDF ground truth |
| duplicate | PASS | 6.3 | Same bytes in the same account returned the original document |
| invalid_files | PASS | 21.1 | False PDF magic and unsupported extension were rejected |
| oversized | PASS | 53.6 | 12 MiB request exceeded the release upload limit |
| ocr_png | PASS | 2430.8 | OCR extracted 12.8 from page 1 |
| ocr_jpeg | PASS | 2776.7 | OCR extracted 12.8 from page 1 |
| ocr_scanned_pdf | PASS | 5311.6 | OCR extracted 12.8 from page 1 |
| ocr_rotated | PASS | 2616.8 | OCR extracted 12.8 from page 1 |
| degraded_and_unknown | PASS | 2587.9 | Unknown and missing fields preserved; blur flagged for review |
| bill_review | PASS | 135.4 | Audit linked the synthetic bill and its stated total |
| grounded_and_spoken | PASS | 69.9 | Tanglish query returned 12.8 with page 2 citation and separate speech text |
| comparisons | PASS | 130.6 | Compatible delta matched; incompatible units were surfaced |
| independent_blood_urea | PASS | 24828.6 | Five unseen synthetic formats uploaded; source bytes persisted; OCR and structured values/units/dates matched ground truth; latest blood-urea answer cited the correct report |
| independent_observation_queries | PASS | 469.9 | 28/28 direct observation answers and 28/28 citations verified |
| independent_history_and_followup | PASS | 35.4 | Four dated blood-urea readings were compared; the contextual follow-up returned a cited earlier value |
| refresh_persistence | PASS | 490.3 | All uploaded reports and extracted observations remained accessible using the same authorized session cookie |
| safe_restart_persistence | BLOCKED | 0.0 | Not run: application restart requires release-engineer coordination; no containers or volumes were touched |
| absent_observation_and_isolation | PASS | 4829.4 | Missing blood urea was not inferred; the isolated session received no other session's values or citations |
| independent_document_deletion | PASS | 175.5 | Deleted source, preview, status, derived references, and index result were removed; older synthetic report remained |
| unsupported_and_injection | PASS | 132.4 | Diagnosis abstained; suspicious source did not influence the released answer |
| paid_audio | SKIPPED | 0.0 | Live-provider calls require explicit opt-in and a nonzero budget |
| audio_recognition | NOT TESTED | 0.0 | No authorised human speech reference clips supplied for live STT scoring |
| human_voice | NOT TESTED | 0.0 | Physical microphone and Tamil/English listening require the release reviewer |
| action_workflow | PASS | 242.3 | One explicit confirmation saved and replayed idempotently; ICS carried the expected date |
| teachback | PASS | 18.6 | Confirmed transcript with reversed timing produced a sourced mismatch |
| calendar_external | NOT TESTED | 0.0 | Google Calendar sync needs separate account authorization |
| deletion | PASS | 75.1 | Original and preview unavailable; derived API data cleared; unrelated source retained |
| browser | PASS | 1819.4 | Desktop, tablet and mobile hydrated; navigation, viewport and legacy storage checks passed |

## Accuracy metrics

```json
{
  "blood_urea_query": {
    "answer_accuracy": {
      "accuracy": 1.0,
      "correct": 1,
      "expected": 1
    },
    "citation_accuracy": {
      "accuracy": 1.0,
      "correct": 1,
      "expected": 1
    },
    "latest_blood_urea": {
      "answer_unit_correct": true,
      "answer_value_correct": true,
      "citation_source_and_page_verified": true,
      "expected_report_date": "2026-11-08",
      "expected_unit": "mg/dL",
      "expected_value": 33.0,
      "source_date_verified": true
    }
  },
  "direct_observation_queries": {
    "citation_accuracy": {
      "accuracy": 1.0,
      "correct": 28,
      "expected": 28
    },
    "failed_assertions": 0,
    "query_answer_accuracy": {
      "accuracy": 1.0,
      "correct": 28,
      "expected": 28
    }
  },
  "document_intelligence": {
    "date_accuracy": {
      "accuracy": 1.0,
      "correct": 30,
      "expected": 30
    },
    "documents": {
      "independent_absent_urea": {
        "actual_pages": 1,
        "document_date_match": true,
        "expected_pages": 1,
        "file_bytes_match": true,
        "observation_count": 2
      },
      "independent_jpeg": {
        "actual_pages": 1,
        "document_date_match": true,
        "expected_pages": 1,
        "file_bytes_match": true,
        "observation_count": 7
      },
      "independent_native": {
        "actual_pages": 2,
        "document_date_match": true,
        "expected_pages": 2,
        "file_bytes_match": true,
        "observation_count": 7
      },
      "independent_png": {
        "actual_pages": 1,
        "document_date_match": true,
        "expected_pages": 1,
        "file_bytes_match": true,
        "observation_count": 7
      },
      "independent_scanned": {
        "actual_pages": 1,
        "document_date_match": true,
        "expected_pages": 1,
        "file_bytes_match": true,
        "observation_count": 7
      }
    },
    "exact_value_accuracy": {
      "accuracy": 1.0,
      "correct": 30,
      "expected": 30
    },
    "failed_assertions": 0,
    "field_extraction": {
      "f1": 1.0,
      "false_negatives": 0,
      "false_positives": 0,
      "precision": 1.0,
      "recall": 1.0,
      "true_positives": 30
    },
    "ocr": {
      "cer": 0.06713164777680906,
      "character_errors": 77,
      "reference_characters": 1147,
      "reference_words": 223,
      "wer": 0.3452914798206278,
      "word_errors": 77
    },
    "unit_accuracy": {
      "accuracy": 1.0,
      "correct": 30,
      "expected": 30
    }
  },
  "historical_and_followup": {
    "followup_accuracy": {
      "accuracy": 1.0,
      "correct": 1,
      "expected": 1
    },
    "historical_comparison_accuracy": {
      "accuracy": 1.0,
      "correct": 1,
      "expected": 1
    }
  },
  "missing_observation": {
    "abstention_accuracy": {
      "accuracy": 1.0,
      "correct": 1,
      "expected": 1
    },
    "session_isolation_accuracy": {
      "accuracy": 1.0,
      "correct": 1,
      "expected": 1
    }
  },
  "same_session_refresh_persistence": {
    "documents_expected": 4,
    "documents_persisted": 4,
    "observations_accessible": true
  }
}
```

Reproduce with `python -m assurance run --target docker --profile release --url http://localhost:13100 --browser`.

Timings are round trips from the runner. Audio naturalness and microphone quality require human review.
