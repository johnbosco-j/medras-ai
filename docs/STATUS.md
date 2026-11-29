# MEDRAS AI current status

**Last verified:** 2026-11-29. **Submission readiness: NOT READY.**

| Area | Status | Current evidence |
|---|---|---|
| Keyless Compose | PASS | Keyless config validated; frontend/backend healthy without `.env`, provider credentials, paid services, or external database. |
| Frontend | PASS with lint failure | TypeScript, 36/36 Vitest tests, and production build passed. ESLint still reports the journey-progress hook-rule failure and an unused-test-variable warning. |
| Backend and SDK | PASS | Latest recorded: 35 backend tests and 47 Intelligence SDK tests passed. |
| Full synthetic Assurance | FAIL | Latest report: 22 PASS, 2 FAIL, 7 BLOCKED, 1 SKIPPED, 3 NOT TESTED. History/follow-up and independent deletion failed; upload-related checks were blocked. |
| Current table reader | FAIL | Latest integrated API scored 0/24 complete fields; 24 missing, 3 wrong date associations, 3 unexpected observations, 9 review-required. The measured 7/24 baseline is preserved separately. |
| Blood-urea question and citation | FAIL | Fresh synthetic upload entered `needs_review`; the exact question abstained with no citation. |
| MEDRAS Vision / historical old-reader comparison | NOT TESTED | No distinct reader endpoints available. |
| Same-session persistence across refresh | PASS | Synthetic document remained accessible after refresh. Safe application restart remains NOT TESTED. |
| Session/profile security | PASS for tested paths | Authentication, cross-session/profile isolation, cache controls, and CSRF checks passed. Not a penetration test. |
| Sarvam speech | PASS (bounded) | Synthetic TTS and one recorded synthetic-audio STT request passed. Physical microphone and human listening remain NOT TESTED. |
| Pitch deck | PASS | 18 pages, 1,239,986 bytes, selectable text on all pages. |
| PyMuPDF and internal-code publication rights | BLOCKED | No documented compatible PyMuPDF licensing route or internal-source redistribution permissions. |
| Public GitHub publication | BLOCKED | No verified public URL, local commit, or remote. |
| YouTube demo | BLOCKED | No genuine video or URL found. |
| Live deployment | NOT TESTED | No verified URL; deployment environment unavailable. |

Use synthetic records only. The prototype is not clinically validated. Full evidence and remediation gates: `FINAL_RELEASE_AUDIT.md`; execution details: `TEST_REPORT.md`; release decisions: `../RELEASE_CHECKLIST.md`.
