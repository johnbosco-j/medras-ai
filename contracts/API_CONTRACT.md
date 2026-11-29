# MEDRAS AI — Shared API Contract (v0.1.0)

This contract aligns **Backend** (`http://localhost:8000` / internal `http://backend:8000`), **Frontend** (`http://localhost:3000`), **Intelligence SDK** (`intelligence/`), and **Acceptance Tests** (`tests/test_acceptance.py`).

## Security & Isolation Rules

- All patient-scoped endpoints require an active profile identifier via header `X-Profile-ID` (default `DEMO-001` only in explicit `DEMO_MODE=true`; cross-profile access without authorization returns `403 Forbidden`).
- Untrusted uploaded documents must never trigger actions or bypass profile checks.
- Raw PHI is never written to logs or URL query parameters beyond opaque IDs.

## Core Endpoints

### 1. Health & Provider Status
- `GET /health` → `200 OK`
  ```json
  {
    "status": "ok",
    "app": "MEDRAS AI",
    "version": "0.1.0",
    "demo_mode": true,
    "database": "connected",
    "timestamp": "2026-11-29T10:20:00+05:30"
  }
  ```
- `GET /providers/status` → `200 OK`
  ```json
  {
    "keyless_ready": true,
    "ocr": {"available": true, "engines": ["pymupdf", "pdfplumber", "tesseract"], "tesseract_installed": false},
    "retrieval": {"mode": "local_lexical_structured", "available": true},
    "speech": {
      "backend_stt": {"provider": "none", "configured": false, "status": "key_not_set"},
      "backend_tts": {"provider": "none", "configured": false, "status": "key_not_set"},
      "browser_speech_note": "Browser Web Speech API availability depends on client browser and network"
    },
    "llm": {"provider": "none", "configured": false, "status": "key_not_set"},
    "calendar": {
      "local_calendar": {"available": true, "timezone": "Asia/Kolkata"},
      "ics_export": {"available": true},
      "google_calendar": {"configured": false, "status": "key_not_set"}
    }
  }
  ```

### 2. Profiles & Consent (Care Circle)
- `GET /profiles` → list accessible synthetic/demo profiles (`DEMO-001`, `DEMO-002`) with isolation metadata.
- `POST /profiles/{profile_id}/consent` → grant/revoke caregiver consent with audit log.

### 3. Document Vault & Ingestion
- `POST /documents` (`multipart/form-data`: `file`, optional `profile_id` matching header) → `201 Created` (or `200 OK` for duplicate hash with `is_duplicate: true`).
  - Validates MIME (`application/pdf`, `image/jpeg`, `image/png`), magic bytes, filename sanitization, max size (`MAX_UPLOAD_SIZE_MB`). Invalid/oversized returns `400` or `413` or `415`.
  - Extracts pages, OCR/text, document category, normalized dates, observations, medications, follow-ups, bill items, confidence flags, and prompt-injection warnings.
- `GET /documents` → list documents for active `X-Profile-ID`.
- `GET /documents/{document_id}/status` → processing status, page count, extracted fields, low-confidence fields requiring review, injection warning flags.
- `GET /documents/{document_id}/source` (and `/documents/{document_id}/pages/{page_num}`) → original file download or page text/image preview (enforces profile isolation → `403` / `404`).
- `DELETE /documents/{document_id}` → deletes document, spans, observations, and index entries for authorized profile.

### 4. Observations, Timeline, Historical Comparison & Knowledge Graph
- `GET /observations?profile=...` → all extracted observations for authorized profile (`403` if header `X-Profile-ID` mismatches `profile` without consent).
- `GET /observations/compare?metric=...` → historical comparison of compatible units only; flags incompatible units and missing values; never diagnoses.
- `GET /timeline` → chronological medical events (labs, prescriptions, appointments, bills) with source references.
- `GET /graph` → Personal Health Knowledge Graph (`nodes`, `edges`) for 3D/2D rendering.

### 5. Evidence-Grounded Query & RAG
- `POST /query`
  - Request:
    ```json
    {
      "question": "Ennoda latest blood report-la enna change irukku?",
      "language": "ta",
      "profile_id": "DEMO-001",
      "session_id": "sess-1"
    }
    ```
  - Response:
    ```json
    {
      "answer": "...",
      "spoken_summary": "...",
      "language": "ta",
      "intent": "historical_comparison",
      "grounded": true,
      "citations": [
        {
          "document_id": "...",
          "document_title": "...",
          "page": 1,
          "snippet": "...",
          "confidence": 0.94
        }
      ],
      "comparisons": [],
      "unresolved_uncertainties": [],
      "action_proposal": null,
      "safety_notice": "MEDRAS explains your uploaded documents and does not diagnose or prescribe."
    }
    ```

### 6. Care Tasks, Action Confirmation & Calendar
- `GET /care-tasks` → list care tasks (proposed, confirmed, pending_sync, synced, failed, completed).
- `POST /care-tasks` → propose a care task from source evidence or manual confirmation.
- `POST /actions/{action_id}/confirm`
  - Request: `{"confirmed": true, "idempotency_key": "...", "title": "...", "scheduled_at": "...", "all_day": false, "sync_google": false}`
  - Enforces explicit confirmation (`confirmed: false` → cancels without external action).
  - Enforces idempotency key (repeated retries never create duplicate calendar events).
  - Creates persistent local calendar entry in `Asia/Kolkata`. If `sync_google: true` without OAuth credentials, returns `google_sync: {"status": "unavailable", "reason": "Google Calendar credentials not configured"}`.
- `GET /care-tasks/{task_id}/ics` → returns `text/calendar` `.ics` file download.

### 7. Spoken Teach-Back Verification
- `POST /teachback`
  - Request: `{"instruction_id": "...", "spoken_transcript": "before breakfast", "language": "en"}` (or `medication_name` fallback).
  - Response: `{"status": "mismatch", "expected_instruction": "...", "patient_restatement": "...", "mismatches": [...], "explanation": "...", "next_prompt": "...", "requires_professional_review": true, "citations": [...]}`
  - Status values: `matched | mismatch | partial | unclear | professional_review`.

### 8. Speech Adapter
- `POST /voice/transcribe` → accepts audio or reports truthful `503`/`200` `provider_unavailable` when `SPEECH_PROVIDER=none` (browser Web Speech API handles live mic directly on client when backend STT is unconfigured).
- `POST /voice/synthesize` → optional backend TTS (Sarvam if configured), otherwise returns `status: "unavailable"` so client uses Web Speech `speechSynthesis`.

### 9. Safety, Shield & Reach Modules (P1)
- `POST /shield/screen` → screens healthcare SMS/WhatsApp/payment messages for scam/impersonation/injection indicators (adapted from Nijam) without opening links; also `GET /bills/audit` for deterministic bill line-item arithmetic verification.
- `GET /passport` → Emergency Health Passport (confirmed conditions/allergies/medications/emergency contacts with provenance timestamps).
- `GET /reach/facilities?lat=...&lon=...` → KD-tree spatial nearest clinics/hospitals over verified synthetic/local facility dataset (adapted from SAFER-PALS; no dispatch claim).
