# MEDRAS Assurance

Target docker · full · 2026-11-29T15:48:05.559365+00:00

PASS 22 · FAIL 2 · BLOCKED 7 · SKIPPED 1 · NOT TESTED 3

| Check | Status | Duration (ms) | Evidence |
| --- | --- | ---: | --- |
| health | PASS | 20.1 | FastAPI 0.2.0; database connected through the same-origin proxy |
| landing | PASS | 9.2 | Landing and application shell returned HTTP 200 |
| auth_required | PASS | 43.8 | Protected responses require a server-validated session |
| isolation | PASS | 1023.9 | Cross-session and sibling-profile resource access was denied; cross-session task confirmation was rejected |
| no_store | PASS | 53.1 | Six sensitive routes return Cache-Control no-store through the proxy |
| csrf | PASS | 4.9 | Foreign-origin mutation was rejected |
| provider_fallback | PASS | 13.0 | Missing or disabled provider returned an explicit fallback response |
| text_pdf | PASS | 20.4 | Two extracted laboratory values matched the two-page PDF ground truth |
| duplicate | PASS | 8.3 | Same bytes in the same account returned the original document |
| invalid_files | PASS | 12.4 | False PDF magic and unsupported extension were rejected |
| oversized | BLOCKED | 14.8 | Connection closed while uploading; the HTTP response and 413 status were not observed |
| ocr_png | PASS | 799.4 | OCR extracted 12.8 from page 1 |
| ocr_jpeg | PASS | 1533.0 | OCR extracted 12.8 from page 1 |
| ocr_scanned_pdf | PASS | 709.7 | OCR extracted 12.8 from page 1 |
| ocr_rotated | PASS | 2528.5 | OCR extracted 12.8 from page 1 |
| degraded_and_unknown | PASS | 688.0 | Unknown and missing fields preserved; blur flagged for review |
| bill_review | PASS | 58.1 | Audit linked the synthetic bill and its stated total |
| grounded_and_spoken | PASS | 20.6 | Tanglish query returned 12.8 with page 2 citation and separate speech text |
| comparisons | PASS | 71.0 | Compatible delta matched; incompatible units were surfaced |
| independent_blood_urea | BLOCKED | 178.9 | Connection closed while uploading; the HTTP response and 413 status were not observed |
| independent_observation_queries | BLOCKED | 109.7 | Connection closed while uploading; the HTTP response and 413 status were not observed |
| independent_history_and_followup | FAIL | 49.8 | Blood-urea history/follow-up failed to preserve four dated readings and answer from prior context |
| refresh_persistence | BLOCKED | 7.5 | Connection closed while uploading; the HTTP response and 413 status were not observed |
| safe_restart_persistence | BLOCKED | 0.0 | Not run: application restart requires release-engineer coordination; no containers or volumes were touched |
| absent_observation_and_isolation | BLOCKED | 6.5 | Connection closed while uploading; the HTTP response and 413 status were not observed |
| independent_document_deletion | FAIL | 6298.9 | Deleting the latest report removed unrelated blood-urea evidence or left stale latest evidence |
| unsupported_and_injection | PASS | 185.8 | Diagnosis abstained; suspicious source did not influence the released answer |
| paid_audio | SKIPPED | 0.0 | Live-provider calls require explicit opt-in and a nonzero budget |
| audio_recognition | NOT TESTED | 0.0 | No authorised human speech reference clips supplied for live STT scoring |
| human_voice | NOT TESTED | 0.0 | Physical microphone and Tamil/English listening require the release reviewer |
| action_workflow | PASS | 151.3 | One explicit confirmation saved and replayed idempotently; ICS carried the expected date |
| teachback | PASS | 33.0 | Confirmed transcript with reversed timing produced a sourced mismatch |
| calendar_external | NOT TESTED | 0.0 | Google Calendar sync needs separate account authorization |
| deletion | PASS | 114.6 | Original and preview unavailable; derived API data cleared; unrelated source retained |
| browser | BLOCKED | 0.0 | Enable Playwright with --browser |

## Accuracy metrics

```json
{
  "historical_and_followup": {
    "followup_accuracy": {
      "accuracy": 0.0,
      "correct": 0,
      "expected": 1
    },
    "historical_comparison_accuracy": {
      "accuracy": 0.0,
      "correct": 0,
      "expected": 1
    }
  }
}
```

Reproduce with `python -m assurance run --target docker --profile full --url http://localhost:13000`.

Timings are round trips from the runner. Audio naturalness and microphone quality require human review.
