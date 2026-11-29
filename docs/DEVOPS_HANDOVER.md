# DevOps, QA, security, and release handover

Historical snapshot. See [current release verification](TEST_REPORT.md) for the shipped reader and results.

**Updated:** 2026-11-29. No files were staged, committed, or published. No containers or volumes were restarted or deleted.

## Infrastructure and startup

- Exact launch command: `cd medras-app && docker compose up`.
- `docker compose --env-file /dev/null config --quiet` passes.
- A separate keyless Compose project was previously built and started without `.env`, credentials, paid services, or an external database; its frontend/backend became healthy on ports 13000/18000.
- Current local services are healthy on ports 3000/8000. Backend `/health` reports a connected database; frontend `/app` returns HTTP 200.
- The owner's `.env` was not read or printed. Local files, databases, logs, and volumes were not cleaned or removed.

## Validation and release evidence

| Check | Result |
|---|---|
| Frontend typecheck / production build | PASS |
| Frontend Vitest | 36/36 PASS |
| Frontend ESLint | FAIL (existing) — journey-progress `react-hooks/set-state-in-effect` in `frontend/src/app/app/page.tsx:286`; one unused-test-variable warning |
| Backend tests | 35 PASS |
| MEDRAS Intelligence SDK tests | 47 PASS |
| Full Assurance, latest | 22 PASS, 2 FAIL, 7 BLOCKED, 1 SKIPPED, 3 NOT TESTED; `assurance/reports/final-release-audit/latest.json` |
| Table-reader baseline, preserved | 7/24 complete fields (29.2%), `assurance/reports/table-reading/latest.json` |
| Latest table-reader rerun | 0/24 complete fields; 24 missing values, 3 wrong date associations, 3 unexpected null observations, 9 review-required; `assurance/reports/final-release-audit/table-reading/` |
| Table comparator regression tests | 4 PASS; `PYTHONPATH=. backend/.venv/bin/pytest -q tests/test_assurance_vision.py` |
| Blood-urea question and citation | FAIL — synthetic upload entered `needs_review`; question abstained with no citation |
| Session refresh persistence / cross-session isolation | PASS for the synthetic probe |
| Safe restart persistence | NOT TESTED; no restart performed |
| Independent deletion | FAIL in full Assurance; a separate generic deletion and the runner-owned probe passed |
| Keyless Compose configuration and service health | PASS |
| Pitch deck | PASS — 18 pages, 1,239,986 bytes, selectable text on every page |
| GitHub/video/live deployment | BLOCKED / NOT TESTED — no verified public repo, video URL, or live URL |

The 0/24 latest run is an observed current-reader failure, not a medical-quality success. Three regenerated PDF hashes differ from the preserved baseline hashes, so this is not a bit-identical rerun; the expected field definitions are unchanged. Neither a distinct old-reader endpoint nor a MEDRAS Vision endpoint was available. See `docs/FINAL_RELEASE_AUDIT.md` for detailed field metrics, row associations, processing timings, and the precise blood-urea probe result.

The Assurance upload-size checks were **BLOCKED** because the connection closed while uploading; no HTTP response or verified `413` was observed. Do not claim that result as a pass.

## Security review and publication blockers

- Authentication, tested patient/profile isolation, six sensitive-route `no-store` headers, CSRF rejection, and unavailable-provider fallback passed the latest full Assurance checks. A previously identified MEDIUM sibling-profile consent bypass was removed and regression-tested. This is not a penetration test.
- Working-tree credential-pattern scanning found no matches outside ignored local/dependency/build paths. The local `.env` was not read. There is no commit history to scan.
- Public release is blocked by the unresolved PyMuPDF 1.26.5 dual license (GNU AGPL 3.0 or Artifex Commercial License) and missing written redistribution permissions for described internal-source adaptations. See `docs/FINAL_RELEASE_AUDIT.md`, `docs/THIRD_PARTY_DEPENDENCIES.md`, and `docs/REUSE_AUDIT.md`.
- The local app Git repository has no commits or remote; files remain unstaged. GitHub search did not return an accessible public `johnbosco-j/medras-ai` repository.
- No genuine YouTube video/URL was found. Vercel CLI is unavailable and no public deployment was tested.
- Do not publish, create a public repository, incur paid services, or submit the competition entry until the rights and acceptance blockers are resolved.

## Reproduction

```sh
cd medras-app
docker compose up
# Frontend http://localhost:3000; API docs http://localhost:8000/docs

docker compose --env-file /dev/null config --quiet

cd frontend
npx tsc --noEmit && npm test -- --reporter=dot && npm run build
# npm run lint currently reports the existing issue listed above.

cd ..
backend/.venv/bin/pytest -q backend/tests
backend/.venv/bin/pytest -q intelligence
PYTHONPATH=. backend/.venv/bin/pytest -q tests/test_assurance_vision.py
PYTHONPATH=. backend/.venv/bin/python -m assurance compare-tables \
  --baseline-url http://localhost:13000 \
  --output assurance/reports/final-release-audit/table-reading
PYTHONPATH=. backend/.venv/bin/python -m assurance run \
  --target docker --profile full --url http://localhost:13000 --browser \
  --output assurance/reports/final-release-audit
```

Only synthetic fixtures are permitted in these checks. Keep release-engineer coordination for any restart or persistent-volume operation.
