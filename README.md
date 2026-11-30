# MEDRAS AI

MEDRAS is a voice-first health-record prototype from Riven, built for Scaler × Wispr Flow Build for Bharat. It helps people find a result in a report, check the value against its source page, and save a local follow-up after confirmation. Use synthetic records when trying the app.

![MEDRAS Voice Desk with a synthetic Tamil health-record conversation](deliverables/screenshots/02_voice_desk_tamil.png)

## Run locally without API keys

Install Docker Engine or Docker Desktop with Compose v2, then run:

```sh
git clone https://github.com/johnbosco-j/medras-ai.git
cd medras-ai
docker compose up
```

Open [the app](http://localhost:3000/app). The first build pulls container images and dependencies. Compose needs no `.env` file, API key, external database or downloaded model weights. The default services bind to localhost. The [backend health endpoint](http://localhost:8000/health) reports database connectivity.

1. Select **Load Synthetic Demo Pack**, or upload a synthetic PDF or photo in **Health Vault**.
2. Ask for a result or ask for a comparison across reports. Open the citation and compare the result with its source page.
3. Ask for the next follow-up, then confirm the proposed date and time to save it to the local calendar. You can export the confirmed event as an ICS file.

Docker stores records and uploads in a named volume. Use `docker compose down` to stop the stack and keep its data. Adding `-v` removes the volume.

## How it works

| Component | Role |
| --- | --- |
| Next.js workspace | Voice controls, document viewer, source citations, health timeline and local calendar. The same-origin proxy forwards API requests to FastAPI. |
| FastAPI and SQLite | Session-scoped record access, upload validation, document storage, follow-up confirmation and deletion of derived evidence. |
| MEDRAS Vision | PDFium and pdfplumber recover page geometry. Tesseract reads scans and images. The spatial table reader tracks results, units, ranges and page provenance. |
| MEDRAS Intelligence SDK | Local retrieval and multilingual intent handling, evidence checks, display and speech text, and medicine teach-back. |

[Source viewer screenshot](deliverables/screenshots/03_source_viewer_modal.png) · [Dependency and configuration details](docs/THIRD_PARTY_DEPENDENCIES.md) · [Third-party notices](THIRD_PARTY_NOTICES.md)

## Optional Sarvam speech

Set `SPEECH_PROVIDER=sarvam` and `SARVAM_API_KEY` in a local, ignored `.env` file. Use [`.env.example`](.env.example) as a template. Restart Compose after changing the settings. The backend uses Saaras for transcription and Bulbul for synthesis. Tamil defaults to `gokul_ta_narration` at 1.0×. Only send synthetic material to optional speech providers.

Without keys, you can type queries and read the sourced answers. Browser speech is labelled separately and depends on browser and operating system support. The confirmed local calendar and ICS export work without external calendar credentials.

## Verification

The integrated reader recovered 24/24 complete fields across four synthetic layouts with no incorrect measured values. The release Assurance run also verified 28/28 direct answers against the expected results and source pages. These figures describe the tested fixtures. Unclear values and scans can still require review.

```sh
# Frontend, with Node 22
npm --prefix frontend ci
npm --prefix frontend run typecheck
npm --prefix frontend run lint
npm --prefix frontend test
npm --prefix frontend run build

# Backend, Vision, Intelligence SDK and assurance, with Python 3.11
python3.11 -m venv .venv
.venv/bin/python -m pip install ./intelligence ./vision_engine './backend[dev]'
.venv/bin/python -m pytest -q -o asyncio_mode=auto \
  backend/tests vision_engine/tests intelligence/tests
npm --prefix assurance ci
npm --prefix assurance exec playwright install chromium
.venv/bin/python -m assurance run --target docker --profile release \
  --url http://localhost:3000 --browser

# Anonymous clone, keyless startup, session isolation and backend restart
tools/verify_clean_clone.sh https://github.com/johnbosco-j/medras-ai.git
```

[GitHub Actions](https://github.com/johnbosco-j/medras-ai/actions) · [Test report](docs/TEST_REPORT.md) · [Assurance commands and reports](assurance/README.md)

## Known limits

MEDRAS is a synthetic-data hackathon prototype. Check values and instructions against the original document and seek professional review when information conflicts or is unclear. The app does not provide diagnoses or treatment changes. Physical-microphone testing and human evaluation of Tamil pronunciation remain pending. Google Calendar OAuth and a hosted environment with durable private storage are outside the verified release.

[Security and data handling](SECURITY.md) · [Submission artifacts](deliverables/SUBMISSION_READY.md)
