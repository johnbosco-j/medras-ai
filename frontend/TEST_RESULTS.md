# Frontend Test & Verification Results

**Verified:** 2026-11-29  
**Target Environment:** Local workspace & live Docker Compose stack (`http://localhost:3000` frontend + `http://localhost:8000` backend)

| Check | Result | Scope & Observed Details |
|---|---|---|
| `npx tsc --noEmit` | PASS | Exited 0; zero TypeScript errors across frontend source and tests. |
| `npm run lint` | PASS | `eslint .` exited 0 with zero errors and zero warnings. |
| `npm test -- --reporter=dot` | PASS (44/44) | 9 Vitest suites passed in `jsdom` (note: jsdom emits expected `HTMLCanvasElement.getContext` and `THREE.WebGLRenderer` context warnings for WebGL components; real browser rendering tested separately in Chromium below). |
| `npm audit --omit=dev` | PASS | Found 0 production dependency vulnerabilities. |
| `npm run build` | PASS | `next build` (Next.js 16.4.6 Turbopack) compiled `/`, `/_not-found`, `/api/assurance`, `/api/proxy/[...path]`, and `/app`. |
| Docker rebuild (`docker compose up -d --build --wait frontend`) | PASS | `medras-app-frontend-1` rebuilt cleanly and reported `Healthy`. |
| Live E2E Playwright Audit (`verify_vault_e2e.mjs` vs `http://localhost:3000`) | PASS | Zero console errors, zero page errors (`consoleErrors: []`, `pageErrors: []`). Verified friendly profile labels, live Sarvam `gokul_ta_narration` TTS (`HTTP 200`, `provider: 'sarvam'`, `hasAudio: true`, `audioLen: 117588`), synthetic PDF upload (`renal_blood_urea_test.pdf`) with `Uploaded Record` + `Search Ready`, Split Viewer highlight & OCR tab & `125%` zoom, `POST /observations/{id}/verify` saving & reload persistence, `"What is my blood urea level?"` returning `34 mg/dL` with page 1 citation, `"What is my vitamin D level?"` returning `Not Found in Your...`, cross-profile `403` isolation on switch to Patient Two, Voice Studio contrast, Assurance Dashboard (`ocr_png` & metrics), dark mode, and `0px` horizontal overflow across `768×1024`, `390×844`, and `360×800` viewports. |
| Secret & PII Hygiene Scan | PASS | `grep` across `frontend/src` and `deliverables/` confirmed no API keys, tokens, or `NEXT_PUBLIC_*KEY` secrets embedded in client code. |
| Physical Microphone & Human Listening | NOT TESTED | Automated headless browser runs do not evaluate physical hardware microphones or subjective Tamil/English human listening quality. |

## Known System Assurance Telemetry Gaps (From `assurance/reports/latest.json`)

- Latest verified Docker target (`localhost:13000`, `full` profile, `v0.2.0`): `PASS 23`, `FAIL 0`, `BLOCKED 1`, `SKIPPED 1`, `NOT TESTED 3`.
- **BLOCKED:** `oversized` upload check (connection closed while uploading; HTTP response and 413 status were not observed).
- **SKIPPED:** `paid_audio` (live paid provider calls require explicit opt-in and nonzero budget; separate `provider.json` auditions passed for `ta-IN / gokul_ta_narration` and `en-IN / simran_en_customer`).
- **NOT TESTED:** `calendar_external`, `audio_recognition` (no authorized human speech reference clips), and `human_voice`.

## Updated Deliverables

- Updated Health Vault screenshot and new overhaul screenshots saved in `medras-app/deliverables/screenshots/` (`04_health_vault.png`, `11_voice_studio.png`, `12_voice_desk_blood_urea_qa.png`, `13_assurance_dashboard.png`, `14_voice_desk_dark.png`, `15_mobile_voice_390.png`) without breaking existing pitch-deck asset filenames.
