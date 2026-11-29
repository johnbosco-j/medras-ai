# Backend Handover & Status

Historical snapshot. See [current release verification](../docs/TEST_REPORT.md) for the shipped reader and results.

**Updated:** 2026-11-29 (P0 Document Intelligence 2.0, OCR, Schema Migration & Hybrid Retrieval Overhaul)  
**Primary Workspace:** `medras-app/backend/`

## P0 Root Causes Identified & Resolved
1. **Valid medical queries rejected as `unclear_query`:** `medras_intelligence` `normalize_conversation_query` + limited `ANALYTE_TERMS` / `CANONICAL_METRICS` lacked `blood urea`, `urea`, `bun`, thyroid, liver, lipid, and unseen analytes. Resolved via `app/services/retrieval/terminology.py` (`resolve_query_entities`) + hybrid SQL-first observation retrieval in `app/services/retrieval/rag.py`.
2. **Whole-document `needs_review` blocked valid observations & `record_qa` skipped SQL `Observation`:** Any low-confidence field on a multi-page PDF marked `doc.status == "needs_review"` and caused chunk filtering to reject every page. Fixed by querying structured patient-scoped `Observation` rows first and gating fallback spans at span-level confidence (`span.confidence < 0.55`).
3. **Hardcoded 16-metric extractor:** `app/services/document/ingestor.py` now parses structured `pdfplumber` tables in arbitrary column order, `PyMuPDF` word/line spatial blocks, pipe-delimited OCR rows, operators (`<`, `>`, `<=`, `>=`), qualitative findings, and general unknown lab analytes while keeping clinically distinct tests separate (`blood_urea` ≠ `bun`).
4. **OCR preprocessing & mixed PDF pages:** `app/services/document/preprocessing.py` implements 300 DPI rendering for scanned/mixed PDF pages, EXIF + Tesseract OSD orientation correction, dark border trim, deskew, median denoise, adaptive contrast/binarization, multi-pass fallback (`--psm 6` / `--psm 4` / binary), and bounding boxes (`bbox_json`).

## New & Upgraded Backend Modules
- `app/services/retrieval/terminology.py`: 48-concept medical terminology registry + bilingual English/Tamil/Tanglish resolution + `medical_terminology` table sync.
- `app/services/document/preprocessing.py`: High-DPI mixed PDF inspection, image preprocessing, multi-pass Tesseract OCR with normalized bounding boxes, and truthful `ocr_engine_capabilities()`.
- `app/services/document/pipeline.py`: Lifecycle persistence (`UPLOADED` → `PROCESSING` → `EXTRACTED` → `INDEXING` → `READY | PARTIAL | REVIEW_REQUIRED | FAILED`), `ExtractionRun` tracking, and verification-preserving `reprocess_existing_document`.
- `app/models/extraction.py`, `app/models/document.py`, `app/models/observation.py`, `app/db/database.py`: Added `ExtractionRun`, `VerificationRecord`, `MedicalTerminology`, provenance/bbox columns, and idempotent SQLite/PostgreSQL `_apply_column_migrations()` inside `init_db()` so existing Docker volumes migrate cleanly without data loss.
- `app/services/document/deletion.py`: Cleans up `ExtractionRun` and `VerificationRecord` on document deletion alongside `DocumentSpan`, `DocumentPage`, `Observation`, `MedicationInstruction`, `BillLineItem`, and unconfirmed `CareTask`s.

## Startup & Rebuild Commands
```sh
cd medras-app
docker compose -f compose.yaml up -d --build --wait
```
Note: Never pass `-v` to `docker compose down` when preserving existing SQLite data in `/app/medras_data/medras.db`. Note also that ephemeral runtime signing keys regenerate on container restart if `SECRET_KEY` remains at the development default; set an explicit `SECRET_KEY` in production/persistent env if browser sessions should survive restarts.
