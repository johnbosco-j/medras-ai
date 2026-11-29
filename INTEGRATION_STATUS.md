# MEDRAS AI integration status

Historical integration notes. See [current release status](docs/STATUS.md) for the published build.

Updated: **2026-11-29**

| Area | Status |
|---|---|
| Compose / keyless startup | Implemented and verified; clean no-`.env` stack is healthy. |
| Backend | FastAPI routes, local persistence, OCR, retrieval, calendar/ICS, teach-back, and speech adapters integrated; 35 tests pass. |
| Frontend | Next.js app and same-origin API proxy integrated; TypeScript, production build and 36 tests pass; ESLint has a pre-existing hook-rule failure. |
| MEDRAS Intelligence SDK | Installed and used by the backend integration; 47 SDK tests pass. |
| Security | Dynamic demo sibling-profile consent bypass removed; regression tests pass. Focused review is not a penetration test. |
| Sarvam | Optional private local runtime reports Bulbul v4 Flash and Saaras v4 available; keyless configuration remains `none`. One synthetic TTS request through the app proxy succeeded. |
| Assurance | Prior full synthetic report: 23 PASS, 0 FAIL, 1 BLOCKED, 1 SKIPPED, 3 NOT TESTED. Independent table suite: 9 unit tests pass; current extraction v2.0 baseline returns 7/24 complete fields (FAIL). No separate Vision target exists. |
| Pitch deck | Regenerated and checked at 18 pages, 1,239,986 bytes, selectable text on every page; test evidence and claims updated. |
| Public GitHub | Not created; PyMuPDF/internal-code reuse permissions remain unresolved, and the table-reading acceptance baseline fails. |
| Human voice / video | Microphone and listening NOT TESTED; no genuine demo video found. |
| Cloud deployment | Not configured; Vercel CLI absent and durable storage/FastAPI hosting not selected. |

See `HANDOVER.md`, `docs/TEST_REPORT.md`, and `RELEASE_CHECKLIST.md` for evidence and remaining work.
