# MEDRAS AI — final independent release audit

Historical snapshot. See [current release verification](TEST_REPORT.md) for the shipped reader and results.

**Audit date:** 2026-11-29  
**Decision:** **NOT READY FOR SUBMISSION.** Medical-table retrieval currently fails, public redistribution rights remain unresolved, and the public repository, video, and deployment could not be verified. No files were staged, committed, pushed, or submitted.

## Release status

| Area | Status | Evidence |
|---|---|---|
| Current integrated table reader | FAIL | Latest black-box corpus run scored 0/24 complete fields; all 4 fixture checks failed. |
| Historical old-reader vs. MEDRAS Vision | NOT TESTED | Neither a distinct old-reader endpoint nor a Vision endpoint was available. |
| Blood-urea upload → question → citation | FAIL | Synthetic document status was `needs_review`; the answer abstained and returned no citation. |
| Authentication, patient isolation, cache protection, CSRF | PASS | These tested checks passed in the latest full Assurance run; this is not a penetration test. |
| Safe restart persistence | NOT TESTED | Not attempted; no running containers or volumes were restarted or removed. |
| Public redistribution/licensing | BLOCKED | PyMuPDF and internal-code permissions need rights-holder/legal resolution. |
| Public GitHub repository | BLOCKED | No public repository URL was verified; local app repository has no commits or remote. |
| Pitch deck | PASS | 18 pages, 1,239,986 bytes, selectable text on all pages. |
| YouTube video | BLOCKED | No genuine video or URL available to verify. |
| Public live deployment | NOT TESTED | No URL available; deployment tooling/environment is unavailable. |

## Independent medical-table benchmark

The original measured baseline is preserved at `assurance/reports/table-reading/latest.json`: **7/24 complete fields (29.2%)**, exact values 15/24, units 8/24, dates 18/24, pages 18/24, ranges 18/24, flags 14/24, 9 missing values, 0 incorrect measured values, 0 range substitutions, 3 unexpected observations, and 3 review-required fields.

The latest rerun is recorded at `assurance/reports/final-release-audit/table-reading/latest.json`, with generated Markdown and HTML alongside it. Against the only available integrated API (`0.2.0`), the same 24 expected field definitions produced:

| Metric | Latest result |
|---|---:|
| Complete fields | **0/24 (0%)** |
| Exact values | 0/24 |
| Units | 0/24 |
| Dates | 6/24 |
| Pages | 9/24 |
| Reference ranges | 0/24 |
| Flags | 0/24 |
| Missing values | 24 |
| Incorrect measured values | 0 — no numeric values were returned; this is not an accuracy pass |
| Incorrect present fields | 9 |
| Wrong row/date associations | 3 |
| Reference-range substitutions | 0 |
| Unexpected observations | 3 |
| Review-required fields | 9 |

All four uploads returned the original source bytes and the expected page count. However, the reader returned no numeric value for any expected field. Three candidate rows on the historical report's second page were associated with the previous report date. Three unexpected null-valued hemoglobin observations were also returned. The absence of range substitutions does not offset the complete extraction failure.

Processing/upload round-trip times from the latest run were: renal history **169 ms**, borderless reordered **73 ms**, scanned multipage **1,435 ms**, and photographed table **801 ms**. These are local runner timings, not provider or clinical performance guarantees.

The PDF bytes for three of the four regenerated fixtures differ from the preserved baseline hashes; the photographed JPEG hash matches. The expected field definitions are unchanged, but bit-identical PDFs were not preserved for this rerun. Do not present the 0/24 vs. 7/24 result as a controlled same-byte regression. The current artifact is the latest observed result, and release remains blocked regardless. The baseline report itself was not modified.

The comparison command had only the current integrated reader URL configured. The old reader and MEDRAS Vision were unavailable, so no old-vs-new reader comparison is claimed.

## Blood-urea retrieval and persistence probe

A fresh synthetic borderless report upload retained its bytes, reported one page, and entered `needs_review`. Its returned observations were null-valued and marked for review; there was no blood-urea value. Asking **“What is my blood urea level on 18 Nov 2026?”** returned an explicit “could not select one clear, verified source” abstention and an empty citation list. Exact retrieval and source citation therefore **FAIL**.

The earlier small-probe status assertion incorrectly accepted only `ready`/`completed`; direct inspection showed `needs_review`. That is a legitimate terminal review state, not evidence that extraction succeeded. The probe also verified same-session availability across refresh, cross-session denial, and deletion of that runner-owned document. Do not turn this into an aggregate pass score: the exact medical answer and citation failed, safe restart persistence was not tested, and the separate full-Assurance independent deletion check failed.

The latest full synthetic Assurance report (`assurance/reports/final-release-audit/latest.json`) recorded **22 PASS, 2 FAIL, 7 BLOCKED, 1 SKIPPED, 3 NOT TESTED**. The failures were historical/follow-up answer continuity and independent document deletion. The blocked uploads were connection closures without observed HTTP responses; do not claim a verified `413`. The generic isolated-document deletion check passed, but it does not negate the independent deletion failure.

## Security, isolation, and startup

- **PASS, tested paths:** server-validated authentication, cross-session and sibling-profile isolation, six sensitive routes returning `Cache-Control: no-store`, CSRF rejection, and provider-unavailable fallback.
- **PASS, working-tree scan:** no credential-pattern matches outside ignored local, dependency, and build paths. The local `.env` was not read. No Git history exists to scan.
- **LIMITATION:** these checks are not a penetration test or a complete secret-history scan. No public snapshot exists.
- **PASS:** `docker compose --env-file /dev/null config --quiet`; the independently started keyless Compose project had healthy frontend/backend services without `.env`, provider keys, paid services, or an external database. The current local frontend/backend are healthy on ports 3000/8000; `/health` reports a connected database and `/app` returns HTTP 200. No container or volume was restarted or deleted during this audit.

## PyMuPDF licensing and internal-code redistribution blockers

### PyMuPDF

The installed PyMuPDF is **1.26.5**. Its package metadata states **“Dual Licensed - GNU AGPL 3.0 or Artifex Commercial License.”** `backend/pyproject.toml` permits `pymupdf>=1.24.0`; the app-root `LICENSE` is MIT. No Artifex commercial-license evidence or authorized overall licensing decision was found. The MIT root license alone does not resolve this dependency.

Known PyMuPDF-dependent paths include:

- Runtime/build: `backend/app/services/document/ingestor.py`, `backend/app/api/routes/core.py`, `backend/pyproject.toml`, `backend/Dockerfile`.
- Test/assurance/deck tooling: `backend/tests/fixtures/`, `assurance/fixtures.py`, `assurance/vision_fixtures.py`, `tests/test_assurance_independent_documents.py`, `tests/test_assurance_vision.py`, and `deliverables/generate_pitch_deck.py`.

Practical options for the authorized owner/legal reviewer:

1. Obtain and document an Artifex commercial license covering this distribution, retaining the applicable terms and notices.
2. Obtain legal approval for an AGPL-compliant distribution, including source/notice and compatibility obligations for the combined application and all adapted code.
3. Replace PyMuPDF with a separately license-reviewed PDF extraction/rendering stack, update notices, and rerun OCR, table-reading, upload, and retrieval acceptance tests.

No option was selected here; this is a rights-holder/legal decision.

### Internal source adaptations

`docs/REUSE_AUDIT.md` identifies adaptations in:

- `backend/app/services/safety/nijam_shield.py`
- `backend/app/core/security.py`
- `backend/app/services/health_graph/safer_reach.py`
- `backend/app/services/retrieval/rag.py`
- `backend/app/services/document/ingestor.py`
- `backend/app/models/patient.py`
- `backend/app/models/audit.py`
- `frontend/`

The described sources include Nijam.AI, safer-pals, nndl-hub, Clareo, licetcseerp, and rivendevs-site; no repository-wide redistribution grant or written permission for these internal-source adaptations was found. `Sous-main` is identified as MIT licensed; retain its copyright and permission notice wherever its code is distributed.

Compliant paths are to obtain written rights-holder permission/license for each affected adaptation and document scope/notices, or remove/reimplement the adaptations independently and review the resulting code lineage. Do not infer publication permission from company authorship. No source project was copied into this application during the audit.

## Submission artifact checks

- **Pitch deck — PASS:** `deliverables/MEDRAS_AI_Pitch_Deck.pdf`, 18 pages, 1,239,986 bytes, selectable text on all 18 pages. This is within 30 pages and 10 MB.
- **YouTube video — BLOCKED:** no genuine video file or YouTube URL was found; duration and public/unlisted visibility are not verified.
- **GitHub — BLOCKED:** GitHub search did not return an accessible `johnbosco-j/medras-ai` repository. The local app has no commit and no remote; all files remain unstaged. Do not invent a URL.
- **Live deployment — NOT TESTED:** no working URL is available, and Vercel CLI/deployment is unavailable.
- **Submission — NOT TESTED:** no final competition form was submitted.

## Required release actions

1. Resolve PyMuPDF licensing and internal-source redistribution rights with authorized rights holders/legal review; record the selected route and notices.
2. Have the document-reader owner investigate the current null-only extraction and three stale-date row associations. Re-run the same corpus after the fix; require exact value, unit, date, page, range, flag, and citation checks to pass. Keep the 7/24 baseline.
3. Provide distinct old-reader and MEDRAS Vision targets for a same-byte comparison, or clearly state why a reader comparison cannot be run.
4. Fix and rerun the independent history/follow-up and deletion failures; test restart persistence only with release-engineer coordination and synthetic data.
5. Only after the above gates pass, publish the reviewed app snapshot and independently verify the public repository URL, actual video duration/visibility, and any live URL.
6. Do not perform the final hackathon submission until all required links and artifacts are verified.
