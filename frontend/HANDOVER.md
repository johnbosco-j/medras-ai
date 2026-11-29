# MEDRAS AI — Frontend & Product Experience Handover

**Workspace Scope:** `medras-app/frontend/` and `medras-app/deliverables/`  
**App Route Base:** `/` (Editorial landing), `/app` (Authenticated patient workspace), `/api/proxy/[...path]` (`GET`, `POST`, `PUT`, `PATCH`, `DELETE`), `/api/assurance` (`GET`)  
**Default Voice Profile:** Tamil (`ta`), Sarvam Bulbul `gokul_ta_narration`, `1.0x`

## Architecture & Implemented Capabilities

1. **Voice Desk & Intelligence Orb ([src/app/app/page.tsx](src/app/app/page.tsx), [src/components/VoiceOrb3D.tsx](src/components/VoiceOrb3D.tsx), [src/components/VoiceStudio.tsx](src/components/VoiceStudio.tsx))**
   - Supports Tamil + English code-switching, Indian English, and Hindi (Beta).
   - Plays live backend neural TTS audio via `/api/proxy/voice/synthesize` (`sarvam`, `bulbul:v4-flash`, `gokul_ta_narration` at `1.0x` default) with explicit Web Speech API fallback disclosure when neural audio is unavailable.
   - Prevents echo/self-hearing by suspending speech capture while speaking, supports barge-in/interrupt/repeat controls, and preserves sticky active document context (`focusedDocumentId` in `sessionStorage`) across follow-up questions.
   - Sanitizes spoken scripts in [src/lib/speechFormatter.ts](src/lib/speechFormatter.ts) so raw JSON, fractional ISO timestamps, `HTTP` codes, and internal tokens such as `unclear_query` or `missing_evidence` are not read aloud.

2. **Health Vault & Document Intelligence ([src/components/VaultAndTimeline.tsx](src/components/VaultAndTimeline.tsx), [src/components/SourceViewerModal.tsx](src/components/SourceViewerModal.tsx))**
   - Displays `original_filename`, origin classification (`Uploaded Record` vs `Synthetic Demo`), document type, upload time, report date, page count, OCR confidence, extracted field counts, processing progress, errors, and `Search Ready` indexing status.
   - Avoids forcing the synthetic demo loader button over profiles that already have uploaded files; provides Retry / Refresh reprocess actions (`POST /documents/{id}/reprocess`) and failed upload retry queueing.
   - Embedded `DocumentSplitPanel` and full `SourceViewerModal` render the original PDF/image preview (zoom `75%–200%`, page navigation, source-snippet & `bbox` highlighting) alongside separated `Extracted Fields` and `Original OCR Text` tabs plus inline authorized observation verification/correction (`POST /observations/{id}/verify`).

3. **Medical Q&A Resolver ([src/lib/medicalQa.ts](src/lib/medicalQa.ts))**
   - Structured Clinical Evidence card displays requested measurement, value, unit, localized date, reference range, source document, source page, verification status, historical comparisons, and data-driven follow-up suggestions (`buildDynamicFollowUps`).
   - Resolves answers from extracted SQL observations or unverified OCR mentions when needed, and distinguishes absent measurements (`Not Found in Your...`) from incomplete processing, ambiguous terms, and system errors rather than emitting generic `unclear_query` prompts.

4. **Profile Isolation & Session Persistence ([src/lib/api.ts](src/lib/api.ts), [src/components/CareCircleAndSafety.tsx](src/components/CareCircleAndSafety.tsx))**
   - Displays friendly labels via `getFriendlyProfileLabel()` (`Demo Patient (Synthetic Demo)`, `Demo Family Caregiver (Synthetic Demo)`, `Demo Patient Two (Synthetic Demo)`) instead of raw UUID identifiers in primary controls.
   - Sends explicit `?profile=` scoping on patient-owned API fetches (`/documents`, `/observations`, `/timeline`, `/graph`, `/care-tasks`, `/bills/audit`, `/passport`), enforces `403` isolation feedback across profiles, and restores selected profile state across browser reloads.

5. **Release Assurance Dashboard ([src/components/AssuranceDashboard.tsx](src/components/AssuranceDashboard.tsx), [src/app/api/assurance/route.ts](src/app/api/assurance/route.ts))**
   - Read-only telemetry view powered by `medras-app/assurance/reports/{latest,provider}.json` (with verified snapshot copies in `src/data/assurance/` when running inside standalone frontend container).
   - Displays OCR accuracy/failure tests, medical retrieval/citation/action/teach-back checks, persistence/auth isolation/security checks, speech test status, `provider.json` adapter auditions, and 21-route median latencies without triggering paid runners from the UI.

## Visual & API Notes

- Light and dark themes use the project token palette (`--bg-ivory`, `--ink`, `--ink-muted`, `--surface`, `--border-ink`, `--teal-accent`) defined in `src/app/globals.css`.
- Optional backend enhancements are documented in [API_REQUIREMENTS.md](API_REQUIREMENTS.md) (`bbox` coordinates on extracted observations/queries, `document_id` focus filter on `POST /query`, and live `/assurance/report` endpoint).
