# Backend Test Results & Extraction Benchmark

Last verified: 2026-11-29 15:36 IST

## 1. Unit, Security, Voice & Overhaul Pytest Suites (Host `.venv`)
- `cd medras-app/backend && .venv/bin/pytest -q`: **39 passed** in 9.71s (`test_backend.py`, `test_neural_voice_and_hardening.py`, `test_speech_service_contract.py`, `test_document_intelligence_overhaul.py`).
  - Note: System `tesseract` binary is not installed on host macOS, so `test_overhaul_benchmark_metrics` on host validates all digital PDF fixtures (`digital_recall: 1.0`, `17/17` digital/Digital-side evaluated assertions passing) while Tesseract OCR fixtures are evaluated inside the `medras-app-backend` container image below.
- `cd medras-app/intelligence && ../backend/.venv/bin/pytest -q`: **47 passed** in 0.30s.

## 2. Containerized Document Intelligence 2.0 & OCR Benchmark (Docker `python:3.11-slim` + `tesseract-ocr` `eng+tam`)
Command: `docker run --rm --entrypoint python -v ".../backend/tests:/app/backend/tests:ro" -w /app/backend medras-app-backend -c "..."`
Measured honestly across all 9 independent synthetic fixtures (never dropping hard/degraded samples):
- **Entity Precision:** `0.9259` (`25 / 27` extracted across GT docs)
- **Entity Recall:** `0.9259` (`25 / 27` expected observations)
- **Digital PDF Recall:** `1.0000`
- **Exact Numeric / Qualitative Accuracy:** `0.9259`
- **Unit Accuracy:** `0.9259`
- **Date Accuracy:** `0.9259`
- **Source Page Accuracy:** `0.9259`
- **OCR Character Error Rate (CER) / Word Error Rate (WER):**
  - Clean PNG scan (`clean_scan_png`): **CER `0.0066`**, **WER `0.0370`**, `3/3` observations matched
  - 90° rotated + 2° skewed PNG (`rotated_skewed_png`): **CER `0.0076`**, **WER `0.0435`**, `2/2` observations matched
  - Severely degraded low-contrast blurry scan (`low_contrast_blur_png`): **CER `0.8879`**, **WER `1.0000`**, `0/2` matched — cleanly flagged `status="needs_review"`, `processing_stage="REVIEW_REQUIRED"`, zero hallucinated numbers
  - Mixed 3-page PDF (`multipage_mixed_pdf`, Page 2 embedded scanned image): `6/6` observations matched (`Blood Urea: 46 mg/dL` on Page 2), document `status="needs_review"` due to Page 3 pending analyte
  - Renal panel PDF (`renal_urea_and_bun_pdf`): `9/9` observations matched (keeps `blood_urea` and `bun` strictly separate)
  - Reordered-column PDF (`reordered_columns_pdf`): `4/4` observations matched including unseen analyte `Vitamin D: 24.5 ng/mL`
  - Unsupported scribble/handwriting PNG (`unsupported_handwriting_png`): `0` observations extracted, `status="needs_review"`, `processing_stage="REVIEW_REQUIRED"`

## 3. Running Docker Stack & Persistence Verification (`http://localhost:8000`)
- `cd medras-app && backend/.venv/bin/pytest -v tests/test_acceptance.py`: **9 / 9 PASSED**.
- Migrated existing Docker volume DB preserved all existing records (`docs: 19, obs: 66` at startup check, `medical_terminology: 48` rows populated, zero errors).
- Live HTTP E2E against `medras-app-backend-1`: uploaded multi-page mixed `needs_review` PDF + reordered-column PDF → `"What is my blood urea level?"` returned grounded `46 mg/dL` (Page 2 + `bbox`), `"What is my BUN level?"` cleanly returned `test_absent` (never conflated with Blood Urea), `"What is my Vitamin D level?"` returned grounded `24.5 ng/mL`, `POST /observations/{id}/verify` corrected value to `47`, survived `docker compose -f compose.yaml restart backend` inside `/app/medras_data/medras.db`, and test artifacts were deleted cleanly.
