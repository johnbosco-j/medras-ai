# MEDRAS Assurance

Target docker · quick · 2026-11-29T08:39:51.691780+00:00

PASS 6 · FAIL 0 · BLOCKED 0 · SKIPPED 22 · NOT TESTED 0

| Check | Status | Duration (ms) | Evidence |
| --- | --- | ---: | --- |
| health | PASS | 8.9 | FastAPI 0.2.0; database connected through the same-origin proxy |
| landing | PASS | 13.4 | Landing and application shell returned HTTP 200 |
| auth_required | PASS | 26.8 | Protected responses require a server-validated session |
| isolation | PASS | 350.2 | X-Profile-ID did not change identity; cross-session document, query, graph, passport, and calendar access was rejected |
| no_store | PASS | 29.7 | Six sensitive routes return Cache-Control no-store through the proxy |
| csrf | PASS | 2.2 | Foreign-origin mutation was rejected |
| provider_fallback | SKIPPED | 2.8 | Target has a live provider; no credits charged for this check |
| text_pdf | SKIPPED | 0.0 | Outside this profile |
| duplicate | SKIPPED | 0.0 | Outside this profile |
| invalid_files | SKIPPED | 0.0 | Outside this profile |
| oversized | SKIPPED | 0.0 | Outside this profile |
| ocr_png | SKIPPED | 0.0 | Outside this profile |
| ocr_jpeg | SKIPPED | 0.0 | Outside this profile |
| ocr_scanned_pdf | SKIPPED | 0.0 | Outside this profile |
| ocr_rotated | SKIPPED | 0.0 | Outside this profile |
| degraded_and_unknown | SKIPPED | 0.0 | Outside this profile |
| bill_review | SKIPPED | 0.0 | Outside this profile |
| grounded_and_spoken | SKIPPED | 0.0 | Outside this profile |
| comparisons | SKIPPED | 0.0 | Outside this profile |
| unsupported_and_injection | SKIPPED | 0.0 | Outside this profile |
| paid_audio | SKIPPED | 0.0 | Outside this profile |
| audio_recognition | SKIPPED | 0.0 | Outside this profile |
| human_voice | SKIPPED | 0.0 | Outside this profile |
| action_workflow | SKIPPED | 0.0 | Outside this profile |
| teachback | SKIPPED | 0.0 | Outside this profile |
| calendar_external | SKIPPED | 0.0 | Outside this profile |
| deletion | SKIPPED | 0.0 | Outside this profile |
| browser | SKIPPED | 0.0 | Outside this profile |

Reproduce with `python -m assurance run --target docker --profile quick --url http://localhost:3000 --browser`.

Timings are round trips from the runner. Audio naturalness and microphone quality require human review.
