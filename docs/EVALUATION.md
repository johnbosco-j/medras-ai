# MEDRAS AI evaluation evidence

Last verified: **2026-11-29**. All automated functional cases use synthetic data.

## Executed software checks

- Backend: 35 tests passed in the isolated test database.
- MEDRAS Intelligence SDK: 47 tests passed.
- Frontend: 36 Vitest tests passed; TypeScript and production build passed. ESLint reports a pre-existing `react-hooks/set-state-in-effect` error and an unused-test-variable warning.
- Compose: no-`.env` configuration validated; isolated clean stack started with both services healthy.
- Full Assurance: 23 PASS, 0 FAIL, 1 BLOCKED, 1 SKIPPED, 3 NOT TESTED. See `assurance/reports/latest.json`.
- Independent fixture/report tests: 9 passed. The current running extraction v2.0 API was tested against four independent table layouts (24 expected fields): 7/24 complete fields (29.2%), 9 missing values, 0 incorrect values, 0 range substitutions, 3 unexpected observations, and 3 review-required fields. This is a failing baseline, not clinical validation; MEDRAS Vision is NOT TESTED because no Vision target is available.

The prior Assurance suite tested synthetic PDF/image OCR, document source retrieval, citations, compatible lab comparison, multilingual query handling, teach-back mismatch, local task confirmation/ICS, session isolation, document deletion, provider fallback, and responsive browser layout. The separate table-reading acceptance exposes gaps not represented by those checks; do not treat the prior suite as release approval.

### Live voice evidence

The private local runtime reported Sarvam Bulbul v4 Flash and Saaras v4 available. One synthetic TTS call through the application proxy returned a valid WAV. Earlier sample playback exercised UI audio controls with a genuine saved sample, but used a test interception. No human microphone, Tamil pronunciation, or listening-quality evaluation was performed.

### Blocked and untested items

- The 12 MiB upload test connection closed before an HTTP status was observed; `413` is unverified.
- Paid audio is skipped by default in Assurance.
- Physical microphone, human voice quality, and live STT accuracy scoring are not tested.
- Google Calendar OAuth is not configured; local tasks and ICS are the tested path.
- Synthetic accuracy is not clinical validation. No clinical efficacy target is reported as an observed result.

Reproduction and exact environment details are in `TEST_REPORT.md`.
