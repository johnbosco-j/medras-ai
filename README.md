# MEDRAS AI

**Your Health. Your Language. Your Voice.** MEDRAS (Medical Evidence-driven Document Retrieval and Action Support) is a voice-first healthcare-document prototype by Riven. It helps people review synthetic health records, retrieve source-backed facts, and confirm local follow-up tasks.

MEDRAS is an experimental hackathon prototype, not a medical device, clinical decision system, or substitute for a qualified professional. Use synthetic data only.

## What is implemented

- PDF and image upload with local extraction/OCR, reviewable source pages, and structured observations.
- Tamil/English-oriented query handling with local retrieval, citations, uncertainty, compatible-unit comparisons, and explicit abstention when evidence is insufficient.
- Optional server-side Sarvam speech integration and a clearly identified browser-speech fallback in keyless mode.
- Follow-up tasks saved locally only after explicit user confirmation, with ICS export.
- Teach-back comparison that surfaces mismatches for professional review; it does not prove comprehension or adherence.

The running stack and test report determine what is available. The live microphone-to-grounded-answer-to-human-heard-speech journey has not been validated by a human. Hindi is advertised by the provider status endpoint but has not been end-to-end verified.

## Architecture

```text
Browser :3000 -- same-origin API proxy --> FastAPI :8000
                                             |
                               SQLite + local files
```

Docker Compose starts a Next.js frontend and FastAPI backend. SQLite and uploaded documents use a named local volume. No cloud API key, external database, or AI model download is needed for startup. The default speech and LLM providers are `none`.

## Start without keys

From this directory, with Docker Engine/Desktop and Compose installed:

```sh
docker compose up
```

No `.env` file is required. Open <http://localhost:3000> or <http://localhost:3000/app>; backend health is <http://localhost:8000/health> and OpenAPI docs are <http://localhost:8000/docs>. Stop with `Ctrl-C`. Use `docker compose up -d` to run detached.

The `medras_data` volume persists the local database and documents between restarts. Do not run `docker compose down -v` if data must be retained. Do not place real patient records in this prototype.

## Optional providers

Copy `.env.example` to `.env` only when intentionally configuring an optional integration. Never commit `.env` or send real medical records to providers.

| Provider | Configuration | Current behavior |
|---|---|---|
| Speech | `SPEECH_PROVIDER=sarvam`, `SARVAM_API_KEY` | The default remains keyless. A private local runtime returned real Sarvam Bulbul v4 Flash audio through the app proxy; keyless mode reports unavailable and uses browser speech where supported. No live human microphone evaluation is claimed. |
| LLM | `LLM_PROVIDER=none` by default; optional provider keys in `.env.example` | Current default retrieval is local and evidence-based. No cloud LLM response is claimed as part of the verified flow. |
| Google Calendar | OAuth variables in `.env.example` | External OAuth sync is not configured. Local confirmed tasks and ICS export are the available flow. |
| Database | `DATABASE_URL` | Compose uses persistent SQLite. A different durable database must be separately deployed and tested. |
| Local models | Explicit opt-in only | Model weights are not downloaded during ordinary startup. No offline model availability is claimed. |

Provider costs, licensing, availability, and fallback limits are described in [Third-party dependencies](docs/THIRD_PARTY_DEPENDENCIES.md).

## Languages and known limitations

Tamil and Indian English are the primary product languages. The active Sarvam status reports `ta-IN`, `en-IN`, and `hi-IN`; previous bounded tests included Tamil/code-mix STT and Tamil/English TTS. Provider availability does not establish accuracy, naturalness, pronunciation quality, or end-to-end support. No human microphone/listening test has been done.

The release runs the local MEDRAS Vision table reader with PDFium, pdfplumber and Tesseract. Its integrated synthetic benchmark returned 23/24 complete fields. One scanned value was withheld for review. There were zero incorrect measured values or reference-range substitutions on that corpus. Google Calendar OAuth, public hosting and human voice evaluation remain pending. [Release verification](docs/TEST_REPORT.md)

The keyless mode is not evidence that the service is private or suitable for real records. Local storage persists, and optional providers can process data under their own terms. Do not expose this prototype publicly or enter patient information.

## Synthetic demonstration

Use only clearly synthetic records. Upload a test PDF/image, verify extracted values and citations against its source page, and test a missing/uncertain answer. Confirm every task date/time before creating a local action. Do not treat generated sample data or test accuracy as clinical evidence.

## Tests

```sh
# Frontend
cd frontend
npx tsc --noEmit
npm test -- --reporter=dot
npm run lint
npm run build

# Backend, Vision and Intelligence SDK
cd ..
python3.11 -m venv .venv
.venv/bin/python -m pip install ./intelligence ./vision_engine './backend[dev]'
PYTHONPATH=backend .venv/bin/python -m pytest -q backend/tests vision_engine/tests intelligence/tests

# Full synthetic browser/API assurance against a running stack
.venv/bin/python -m assurance run \
  --target docker --profile full --url http://localhost:13000 --browser

# Keyless smoke test with isolated sessions and confirmed calendar action
python3 tools/verify_release_runtime.py http://localhost:13000

# Verify a published GitHub revision with an anonymous clone and fresh Compose stack
tools/verify_clean_clone.sh https://github.com/OWNER/REPO.git EXPECTED_COMMIT

# Independent, identical synthetic table corpus against two distinct reader targets
.venv/bin/python -m assurance compare-tables \
  --baseline-url http://localhost:3000 \
  --vision-url http://localhost:3100 \
  --output assurance/reports/table-reading
```

Automated browser tests and injected transcripts are not physical microphone tests. Table-reader comparison exits nonzero when either target is missing or any expected field is missing/incorrect. See [assurance/README.md](assurance/README.md) and [docs/TEST_REPORT.md](docs/TEST_REPORT.md) for report details and current blockers.

## Safety and privacy

The app must not independently diagnose, prescribe, change treatment, or claim to dispatch emergency help. Verify critical values and instructions against the source document; uncertainty, disagreement, or teach-back mismatch requires professional review. In emergencies, contact local emergency services or a qualified clinician; do not rely on this prototype.

See [SECURITY.md](SECURITY.md) for data-handling constraints and current review scope. Release licensing and attribution are recorded in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
