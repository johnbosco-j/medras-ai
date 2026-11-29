# Frontend ↔ Backend API Integration & Coordination Status

This document summarizes how the Frontend integrates with **Hydrogen High**'s backend OCR, database, verification, and retrieval endpoints, plus remaining optional coordination items.

## 1. Integrated Endpoints Already Live in Backend (`backend/app/api/routes/core.py`)

- `POST /documents`, `GET /documents?profile=...`, `GET /documents/{id}/status`, `GET /documents/{id}/source`, `GET /documents/{id}/pages/{n}/preview`, `DELETE /documents/{id}`
- `POST /documents/{document_id}/reprocess` — wired directly from Health Vault **Retry / Refresh** and Document Intelligence Viewer **Reprocess OCR**.
- `POST /observations/{observation_id}/verify` — wired directly from Split Document Viewer **Edit / Verify -> Save Verified Field** using `{ action: "verified" | "corrected", verified_value_text, verified_unit, verified_reference_range, note }`, preserving `source_snippet` intact on server.
- `GET /search/status?profile=...` & `GET /observations?profile=...` — scoped strictly via `?profile=` so switching between demo patient/caregiver profiles enforces server-side isolation (`403` without consent).
- `POST /voice/synthesize` — preserves Sarvam Bulbul v4 Flash with frontend default Tamil speaker `gokul_ta_narration` at `1.0x` pace.

## 2. Remaining Optional Backend Coordination Items For Hydrogen High

1. **`GET /documents` summary fields:** Optionally include `extracted_field_count` and `error_message` on list rows (frontend already hydrates real counts via `GET /documents/{id}/status`).
2. **Observation `bbox` normalization & `document_id` scoping on `POST /query`:**
   - Frontend passes optional `document_id` in `POST /query` so backend RAG can narrow retrieval to the focused document across follow-up questions.
   - Split Document Viewer supports drawing `{ x, y, width, height }` bounding-box overlays on scanned images whenever OCR populates `ObservationOut.bbox`.
3. **Assurance Report Endpoint (Optional):** Backend currently does not mount `/assurance/report`; Frontend Next.js server exposes read-only `GET /api/assurance` reading live `../assurance/reports/*.json` or verified bundled snapshots without exposing credentials or paid test triggers.
