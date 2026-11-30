# MEDRAS AI release verification

Verification used synthetic records in a separate Docker Compose project, with private Sarvam configuration used only for the bounded live speech test. The production frontend image was built from the reviewed source, including the voice fallback change.

| Suite | Result |
| --- | --- |
| Python | 112 tests and 134 subtests passed across backend, Vision, Intelligence SDK and independent fixture coverage. |
| Frontend | 45 tests passed in nine files, TypeScript and ESLint passed, and the Docker production build succeeded. |
| Release Assurance | 29 passed, zero failed, one blocked, two skipped and three not tested. |
| Direct record queries | 28/28 matching answers and 28/28 matching document and page citations. |
| Integrated Vision | 24/24 complete fields across four layouts, including 5/5 on the multipage scan. Zero wrong values or reference-range substitutions. One matching photographed field still had a review flag. |
| Additional independent layouts | 7/7 exact readings, units, names, ranges, flags, dates, and provenance. All seven date-specific questions cited the correct source page. |
| Dependency checks | npm production audit reported zero known vulnerabilities. pip-audit reported zero known vulnerabilities across audited packages. The three local MEDRAS packages have no PyPI audit identifiers and were checked with their test suites. |

## Browser, speech and manual gates

The Chromium test opened the workspace, uploaded a fresh synthetic PDF, checked its transcribed cells and exercised microphone consent. After consent, a bounded live test used one Saaras request and one Bulbul playback request with Gokul Tamil at 1.0×. The answer matched the uploaded reading of 13.9 g/dL and pointed to page 1. The media clock advanced, and the app saved a follow-up only after explicit confirmation. Historical comparison, teach-back mismatch, and mobile navigation also passed. The test reported zero uncaught page errors and zero horizontal overflow on the 375 px Care view.

The generic Assurance runner blocks restart on a running stack. The separate anonymous clone verifier performs the restart with a disposable Compose project. It also exercises keyless provider fallback. The live-provider suite skipped paid audio because its request budget was zero. The browser speech run used a separate one-call budget per direction. Physical microphone checks, human Tamil and English listening, and external Google Calendar sync remain outstanding.

[Browser speech evidence](../assurance/reports/remediation-browser-live.json)

## Reproduce

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install ./intelligence ./vision_engine './backend[dev]'
PYTHONPATH=vision_engine:backend:intelligence .venv/bin/python -m pytest -q -o asyncio_mode=auto \
  backend/tests intelligence/tests vision_engine/tests tests/test_assurance_independent_documents.py tests/test_assurance_vision.py

npm --prefix frontend ci
npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run typecheck
npm --prefix frontend run build
npm --prefix assurance ci
npm --prefix assurance exec playwright install chromium

docker compose up -d --build --wait
.venv/bin/python -m assurance run --target docker --profile release \
  --url http://localhost:3000 --browser
.venv/bin/python -m assurance compare-tables --vision-url http://localhost:3000 \
  --output assurance/reports/table-reading
.venv/bin/python -m assurance.extra_layouts --url http://localhost:3000
tools/verify_clean_clone.sh https://github.com/johnbosco-j/medras-ai.git
```

The release profile returns nonzero for blocked and untested gates. The Vision-only comparison also returns nonzero because the historical reader was omitted. The raw reports preserve those statuses. Type or upload synthetic examples to replicate the local release flow.

[Assurance report](../assurance/reports/summary.md) · [Table report](../assurance/reports/table-reading/summary.md) · [Independent release audit](FINAL_RELEASE_AUDIT.md)
