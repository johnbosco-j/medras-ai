# MEDRAS AI — API Reference

See [contracts/API_CONTRACT.md](../contracts/API_CONTRACT.md) for the authoritative contract. All patient-scoped endpoints accept `X-Profile-ID` (defaults to `DEMO-001` only when `DEMO_MODE=true`) and enforce `authorize_patient_access()`.

## Implemented FastAPI Endpoints (`backend/app/api/routes/core.py`)

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | Service & SQLite DB health (`Asia/Kolkata` timestamp) |
| `GET` | `/providers/status` | Truthful availability of OCR, retrieval, speech, LLM, and calendar providers |
| `GET` | `/profiles` | List synthetic/authorized profiles |
| `POST` | `/profiles/{profile_id}/voice-consent` | Persist explicit language & voice microphone consent |
| `POST` | `/profiles/{profile_id}/consent` | Grant or revoke Care Circle caregiver `read_docs` consent |
| `GET` | `/profiles/{profile_id}/consent` | List Care Circle consent grants |
| `POST` | `/documents` | Multipart PDF/PNG/JPEG upload, magic-byte check, SHA-256 dedup, OCR/extraction |
| `GET` | `/documents` | List documents scoped to active profile |
| `GET` | `/documents/{document_id}/status` | Document metadata, per-page OCR text, observations, meds, tasks, injection flags |
| `GET` | `/documents/{document_id}/source` | Download original uploaded file |
| `GET` | `/documents/{document_id}/pages/{page_number}/preview` | Rendered PNG preview of page |
| `DELETE` | `/documents/{document_id}` | Delete document, spans, previews, and derived records |
| `GET` | `/observations` | Patient observations, medications (with conflict IDs), and compatible-unit comparisons |
| `GET` | `/timeline` | Chronological patient events |
| `GET` | `/graph` | Personal Health Knowledge Graph (`nodes`, `edges`) |
| `POST` | `/query` | Evidence-grounded Tamil/Tanglish/English Q&A, comparisons, or action proposals |
| `GET` | `/care-tasks` | List proposed, confirmed, synced, and cancelled care tasks |
| `POST` | `/care-tasks` | Create a proposed care task |
| `POST` | `/actions/{action_id}/confirm` | Explicit confirmation/cancellation with idempotency key + optional Google sync |
| `GET` | `/care-tasks/{task_id}/ics` | Download RFC 5545 `.ics` calendar file (`Asia/Kolkata`, generic title default) |
| `POST` | `/teachback` | Evaluate spoken medication restatement against documented instruction |
| `POST` | `/voice/transcribe` | Optional Sarvam STT (returns `provider_unavailable` when unconfigured) |
| `POST` | `/voice/synthesize` | Optional Sarvam TTS (returns `provider_unavailable` when unconfigured) |
| `POST` | `/shield/screen` | Screen suspicious healthcare SMS/WhatsApp text without opening URLs |
| `GET` | `/bills/audit` | Deterministic line-item arithmetic & duplicate-entry screening |
| `GET` | `/passport` | Emergency Health Passport from confirmed/recorded profile data |
| `GET` | `/reach/facilities` | Nearest facilities via SAFER KDTree over sample accessibility directory |
| `GET` | `/audit-log` | Zero-PHI redacted audit events |
| `POST` | `/demo/load-fixtures` | Generate & ingest synthetic demo PDFs through the real pipeline (`DEMO_MODE=true`) |
