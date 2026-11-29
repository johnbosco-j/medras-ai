# MEDRAS release test report

Verified on 29 November 2026 against the rebuilt local Docker application.

| Suite | Result |
| --- | --- |
| Backend, SDK, Vision and fixture suites | 105 passed |
| Separate independent tests, including running-stack acceptance | 19 passed, with fixture-test overlap |
| Anonymous GitHub clone | Keyless startup, cited retrieval, confirmed local calendar, session isolation and authenticated document persistence passed. |
| Frontend | 44 tests passed, typecheck and ESLint clean, production build successful |
| SDK dialogue | 57/57 synthetic checks, including 21/21 altered-output rejections |
| Release Assurance | 29 pass, 0 fail, 1 blocked by the runner's restart policy, 2 skipped, 3 not tested |
| Direct record questions | 28/28 exact value and unit answers, 28/28 exact document and page citations |
| Integrated Vision table corpus | 23/24 complete fields across four layouts, 0 wrong measured values, 0 reference-range substitutions. One scanned value withheld. |
| Additional unseen report | 4/4 fields with exact units, different column order, separate Blood Urea and BUN, scientific notation, preserved source bytes and values after reprocessing |
| Live synthetic voice | Saaras v4 transcription, exact cited 13.9 g/dL result, decodable Bulbul v4 Flash Tamil audio at the requested voice and 1.0× pace, plus explicit local calendar confirmation |

The history, deletion, missing-analyte and 413 regressions passed. The reader benchmark records its one incomplete case as a failure. No real patient data or clinical evaluation was used. The live provider was tested separately from the release runner. Human listening, physical microphone capture and external calendar synchronisation remain untested.

[Assurance report](../assurance/reports/summary.md) · [Table benchmark](../assurance/reports/table-reading/summary.md) · [Unseen-layout results](../assurance/reports/unseen-layout.json)

## Historical results


**Last verified:** 2026-11-29. Test data and speech input were synthetic. No real patient records were used.

## Results

| Area | Result | Evidence |
|---|---|---|
| Frontend typecheck, tests, production build | PASS | `npx tsc --noEmit`, `npm run build`; Vitest 36/36. jsdom reports expected missing canvas/WebGL context warnings; these are not browser rendering tests. |
| Frontend lint | FAIL (pre-existing) | `npm run lint` reports `react-hooks/set-state-in-effect` in the journey-progress loading effect at `frontend/src/app/app/page.tsx:286` and an unused test variable warning. The modified `VoiceOrb3D.tsx` passes standalone ESLint. |
| Backend | PASS | `backend/.venv/bin/pytest -q backend/tests`: 35 passed. |
| MEDRAS Intelligence SDK | PASS | `backend/.venv/bin/pytest -q intelligence`: 47 passed. |
| Live acceptance contract | PASS | `MEDRAS_BACKEND_URL=http://localhost:18000 MEDRAS_FRONTEND_URL=http://localhost:13000 backend/.venv/bin/pytest -q tests/test_acceptance.py`: 9 passed. |
| Compose configuration | PASS | `docker compose --env-file /dev/null config --quiet` completed without a local `.env`. |
| Isolated keyless Compose | PASS | Built and started without `.env`, provider credentials, or external database. Services healthy on ports 13000/18000; same-origin session creation returned HTTP 200; provider status explicitly reported `none` / `key_not_set`. |
| Full Assurance profile | 22 PASS, 2 FAIL, 7 BLOCKED, 1 SKIPPED, 3 NOT TESTED | Latest: `assurance/reports/final-release-audit/latest.json`. History/follow-up and independent deletion failed; upload-related checks were blocked because connections closed without observed HTTP responses. |
| Main Compose stack | PASS | Rebuilt with the private local optional-provider configuration; frontend/backend healthy on ports 3000/8000; `/health` returned connected SQLite. Do not copy its `.env` into a public release. |
| Sarvam runtime | PASS (bounded) | `/providers/status` reported Sarvam `bulbul:v4-flash` and `saaras:v4` available. One synthetic English TTS request through the frontend same-origin proxy returned HTTP 200, provider `sarvam`, a 77,048-byte mono WAV at 22,050 Hz, duration 1.75 s. No key or patient data was logged. |
| Recorded browser audio → Sarvam STT | PASS (one bounded live request) | The frontend consent flow recorded the existing synthetic speech sample using browser `MediaRecorder`; the same-origin proxy returned HTTP 200 from Saaras v4 with transcript “This is a synthetic voice test. Please show my latest report.” Input was synthetic WebAudio, not a physical microphone or human speech test. |
| Permission-pending UX | PASS | With `getUserMedia()` deliberately left pending in headless Chromium, consent was saved, the accessible waiting status and requesting state appeared, duplicate start was disabled, and no transcription request was sent. |
| Synthetic demo initialization | PASS | A new isolated profile started with zero records. The explicit demo action loaded four reports through PDF/OCR, five lab series, one draft care task, and the document-upload milestone. Other profiles remained isolated. |
| Frontend neural-audio handling | PASS (sample playback only) | A previously generated genuine Sarvam WAV was supplied through the UI audio path; Play, Stop, and replay were exercised. The response was intercepted, so this is not evidence that the one live proxy request was heard through speakers. Pace behavior has software-test coverage, not a human listening evaluation. |
| Physical microphone / human listening | NOT TESTED | No human performed physical mic capture, Tamil pronunciation, or listening-quality checks. |
| Public artifacts | PASS (deck only) | Regenerated pitch PDF: 18 pages, 1,239,986 bytes, selectable text on all pages. Test, voice/offline, and pricing claims were corrected. No genuine video or YouTube URL was found. |
| Cross-profile security regression | PASS | Authenticated dynamic demo sessions now receive 403 when requesting sibling-profile documents, observations, graph, passport, care tasks, or retrieval without consent. Backend regression and black-box Assurance checks pass. |

### Assurance results that are not passes

- **BLOCKED — oversized upload:** the 12 MiB request connection closed while the client was sending data. The runner did not observe an HTTP response, so a `413` was not verified. See `assurance/reports/final-release-audit/latest.json`.
- **SKIPPED — full-profile paid audio:** the Assurance full profile does not make billable provider calls unless explicitly opted in with a budget. A separate bounded synthetic STT request was run and recorded above.
- **NOT TESTED — STT scoring and human voice:** there is no authorized human speech reference set or physical microphone session; the single synthetic transcript is not an accuracy benchmark.
- **NOT TESTED — external Google Calendar:** OAuth/account authorization is not configured; local confirmed tasks and ICS export are available.

The Assurance suite uses synthetic fixtures. It is software evidence, not clinical validation, real-world OCR accuracy, or physical-microphone testing. The recorded-audio probe uses synthetic WebAudio input but the browser's real `MediaRecorder`, frontend upload path, and one live Sarvam STT request; it does not claim that a physical microphone or human speech was tested.

## Reproduction

```sh
cd medras-app/frontend
npx tsc --noEmit
npm test -- --reporter=dot
npm run build
npm run lint # currently reports the pre-existing journey-progress effect issue noted above

cd ..
backend/.venv/bin/pytest -q backend/tests
backend/.venv/bin/pytest -q intelligence
docker compose --env-file /dev/null config --quiet
backend/.venv/bin/python -m assurance run \
  --target docker --profile full --url http://localhost:13000 --browser \
  --output assurance/reports/final-release-audit
```

The isolated keyless service was launched without reading or changing the owner's `.env`:

```sh
env MEDRAS_FRONTEND_PORT=13000 MEDRAS_BACKEND_PORT=18000 \
  MEDRAS_PUBLIC_ORIGIN=http://localhost:13000 \
  TRUSTED_WEB_ORIGINS=http://localhost:13000,http://127.0.0.1:13000 \
  SPEECH_PROVIDER=none SARVAM_API_KEY= \
  docker compose --env-file /dev/null -p medras-keyless-verification \
  up -d --build --wait
```

The bounded recorded-audio/STT probe can be repeated against a local Sarvam-enabled stack. It refuses to run without the explicit opt-in and a synthetic WAV named with `synthetic`; it sends at most one STT request:

```sh
cd medras-app
MEDRAS_ENABLE_LIVE_STT=1 \
MEDRAS_SYNTHETIC_AUDIO_FILE=/path/to/medras-synthetic-mic-input.wav \
node assurance/recorded_speech_probe.mjs
```

In the headless automation environment, native `getUserMedia()` remained pending despite a granted browser permission. The opt-in probe supplies the synthetic WAV through WebAudio to the browser recorder to test the capture/upload/transcription path. This is intentionally not reported as physical microphone evidence.

The primary local stack is at `http://localhost:3000` and `http://localhost:8000`; the isolated keyless stack is at `http://localhost:13000` and `http://localhost:18000`. Both use separate Compose project volumes. Do not remove either volume as test cleanup.

## Security and release limits

A read-only security review found one MEDIUM sibling-profile consent bypass in `backend/app/core/security.py`; the bypass was removed and regression-tested. This was not a penetration test. The complete Git history has not been scanned because there is no commit history yet. Public release remains blocked pending third-party/internal-code license disposition; see `docs/THIRD_PARTY_DEPENDENCIES.md`.

No physical microphone/human voice-quality result, STT accuracy benchmark, clinical efficacy, privacy-law compliance, external calendar success, or public deployment is claimed.

## Final independent OCR, persistence, and retrieval audit

The field-level comparator now reports incorrect present fields and wrong page/date associations separately from wholly missing values. Focused regression tests pass: `PYTHONPATH=. backend/.venv/bin/pytest -q tests/test_assurance_vision.py` — **4 passed**. Coverage includes range-endpoint substitution, wrong page/date association, missing values, review cases, native/scanned PDFs, and photo-style input.

The original measured table baseline remains preserved at `assurance/reports/table-reading/latest.json`: **7/24 complete fields (29.2%)**. The latest run against the only available integrated API is in `assurance/reports/final-release-audit/table-reading/latest.json`, `.html`, and `summary.md`. It scored **0/24 complete fields**: exact values 0/24, units 0/24, dates 6/24, pages 9/24, reference ranges 0/24, flags 0/24; 24 missing values, 9 incorrect present fields, 3 wrong date associations, 0 reference-range substitutions, 3 unexpected null-valued observations, and 9 review-required fields. No incorrect measured values were returned because no numeric values were returned. All four source uploads matched their submitted bytes and page counts. Measured local upload/processing round trips were 169 ms, 73 ms, 1,435 ms, and 801 ms.

Three regenerated PDF hashes differ from the preserved baseline hashes; the expected field definitions are unchanged, but this was not a bit-identical rerun. The fresh result is not described as a controlled same-byte regression. The current API identifies as version `0.2.0` and did not return an extraction version. No distinct old-reader or Vision target was available.

A fresh synthetic borderless report upload reached `needs_review` with one page and null-valued review observations. The blood-urea question abstained and returned no citation. Same-session refresh persistence, cross-session denial, and deletion of that runner-owned document were observed; safe restart persistence was not tested. The separate full-Assurance history/follow-up and independent deletion checks failed. The generic deletion check passed, but does not negate the independent deletion failure.

The latest full Assurance counts are **22 PASS, 2 FAIL, 7 BLOCKED, 1 SKIPPED, 3 NOT TESTED**. Blocked upload checks observed connection closures rather than HTTP error responses; a `413` was not verified. See `docs/FINAL_RELEASE_AUDIT.md` for evidence, licensing blockers, release status, and required actions. No running containers or volumes were restarted or removed.
