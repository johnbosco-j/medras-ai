# MEDRAS AI Backend — API Status

All endpoints defined in `medras-app/contracts/API_CONTRACT.md` plus Extraction Review & Verification endpoints are implemented and verified.

| Endpoint | Method | Status | Notes |
|---|---|---|---|
| `/health` | GET | Implemented & Tested | Checks SQLite/DB connectivity & timezone |
| `/providers/status` | GET | Implemented & Tested | Truthful keyless, OCR engine capability (`pymupdf`, `pdfplumber`, `tesseract`, honest `paddleocr_pp_structure`), retrieval, speech, LLM & calendar status |
| `/auth/session` | POST | Implemented & Tested | Issues isolated `demo-*` session cookie & token |
| `/profiles` | GET | Implemented & Tested | Isolated patient & caregiver profiles |
| `/profiles/{id}/voice-consent` | POST | Implemented & Tested | Persists language preference & voice consent |
| `/profiles/{id}/consent` | GET/POST | Implemented & Tested | Granular Care Circle consent grant & revocation |
| `/documents` | GET/POST | Implemented & Tested | Hybrid PDF/JPEG/PNG ingestion 2.0, lifecycle stages, SHA-256 dedup, injection quarantine |
| `/documents/{id}/status` | GET | Implemented & Tested | Pages (`is_mixed_page`, OCR details), spans, observations (`bbox`, `verification_status`), `extraction_runs`, quality flags |
| `/documents/{id}/observations` | GET | Implemented & Tested | Patient-scoped extracted observations with bounding boxes & verification history |
| `/documents/{id}/text` | GET | Implemented & Tested | Full extracted & OCR per-page text and engine details |
| `/documents/{id}/reprocess` | POST | Implemented & Tested | Re-runs Document Intelligence 2.0 preserving prior `VerificationRecord` overrides |
| `/observations/{id}/verify` | POST | Implemented & Tested | Owner verification/correction storing `VerificationRecord` + audit log while preserving `source_snippet` |
| `/search/status` | GET | Implemented & Tested | Patient-scoped search index count, span count, observation review summary |
| `/documents/{id}/source` | GET | Implemented | Original file download with profile isolation |
| `/documents/{id}/pages/{n}/preview` | GET | Implemented | Rendered PNG preview per page |
| `/documents/{id}` | DELETE | Implemented & Tested | Removes file, previews, spans, pages, observations, runs, verification records, unconfirmed tasks |
| `/observations` | GET | Implemented & Tested | Extracted labs, medications, compatible-unit comparisons |
| `/observations/compare` | GET | Implemented & Tested | Compatible-unit longitudinal comparison |
| `/timeline` | GET | Implemented | Chronological medical events |
| `/graph` | GET | Implemented & Tested | Knowledge graph nodes & edges |
| `/query` | POST | Implemented & Tested | Hybrid terminology + SQL observation retrieval + BM25/SDK span fallback, explicit diagnostics (`test_absent`, `processing_incomplete`, `observation_unverified`, `conflict_review`) |
| `/care-tasks` | GET/POST | Implemented & Tested | Proposed & confirmed care tasks |
| `/actions/{id}/confirm` | POST | Implemented & Tested | Explicit confirm/cancel, idempotency key, truthful Google Calendar status |
| `/care-tasks/{id}/ics` | GET | Implemented & Tested | RFC 5545 ICS download (`Asia/Kolkata`) |
| `/teachback` | POST | Implemented & Tested | Deterministic timing/quantity verification & clinician review escalation |
| `/voice/transcribe` | POST | Implemented & Tested | Sarvam Saaras v4 / local fallback (`provider_unavailable` when unconfigured) |
| `/voice/synthesize` | POST | Implemented & Tested | Sarvam Bulbul v4 Flash/v3 / streaming fallback (`provider_unavailable` when unconfigured) |
| `/shield/screen` | POST | Implemented & Tested | Healthcare scam/injection screening (`links_opened=false`) |
| `/bills/audit` | GET | Implemented & Tested | Deterministic arithmetic & duplicate line-item check (incl. taxes & discounts) |
| `/passport` | GET | Implemented & Tested | Emergency Health Passport |
| `/reach/facilities` | GET | Implemented | SAFER KDTree nearest sample clinics |
| `/audit-log` | GET | Implemented | Redacted zero-PHI access audit log |
| `/demo/load-fixtures` | POST | Implemented & Tested | Demo-only synthetic PDF loader (`DEMO_MODE=true`) |
