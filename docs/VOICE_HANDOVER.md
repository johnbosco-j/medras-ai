# Voice engineering handover

**Updated:** 2026-11-29. Voice samples are synthetic. No physical-microphone or human listening test has been performed.

## Current runtime

- The primary local Compose runtime uses optional Sarvam credentials from the ignored local environment. `/providers/status` reports TTS `bulbul:v4-flash` and STT `saaras:v4` available. No key value was printed or committed.
- The default and isolated competition configuration remains keyless: `SPEECH_PROVIDER=none`. It reports provider-unavailable rather than fabricated audio and retains browser Web Speech fallback where the browser supports it.
- The inline microphone-consent prompt explains capture duration, the active provider and external processing, and raw-audio retention. Consent is saved against the server-validated session profile; Cancel does not save it or start capture. The existing session/profile bootstrap preserves the consent lookup across refreshes without copying it between profiles.
- The app now displays an accessible “waiting for browser microphone permission” state while `getUserMedia()` is pending and disables duplicate start/retry clicks. Permission denial remains an explicit error. A browser permission prompt that never resolves cannot be cancelled by web APIs; the app waits visibly rather than claiming that recording has started.
- One bounded request through the frontend same-origin proxy synthesized `"Synthetic MEDRAS voice check."` in English using Bulbul v4 Flash / `ishita_en_medical`. HTTP 200 returned a 77,048-byte mono WAV at 22,050 Hz, duration 1.75 seconds. This is a real provider response, not a human listening evaluation.
- Earlier bounded work generated eight genuine Sarvam Bulbul v4 Flash samples and one Saaras v4 synthetic Tamil/code-mix transcription. The STT sample recognized “MEDRAS” as “Madras”; contextual brand correction must remain narrow and must not globally replace the geographic name.
- UI playback controls (play, stop, repeat) were exercised with a previously generated genuine Sarvam WAV returned through a test interception. Pace behavior is covered in software tests. This verifies frontend audio handling, not a new live provider call through the UI or human-heard quality.

## Voice implementation and validation

- Backend supports Sarvam Bulbul v4 Flash/v3 TTS and Saaras v4 STT; missing credentials produce an explicit unavailable status.
- Frontend preferences persist non-sensitive voice choices; neural response audio uses a media element, supports cancellation/stop/repeat, and avoids overlapping playback. Browser speech is a fallback, not a successful provider call.
- STT transcript normalization converts “Madras” to “MEDRAS” only in clear app-address or “Madras app/AI/assistant” contexts. Ordinary geographic references and a bare “Madras” remain unchanged; a frontend regression test covers both.
- Speech output uses checked speakable response content and preserves critical numbers/negation through existing formatters and tests. Do not infer clinical fidelity from these software tests.
- Frontend TypeScript and production build pass; Vitest: 36 passed. The full ESLint command currently reports the existing `react-hooks/set-state-in-effect` issue in the journey-progress loading effect at `frontend/src/app/app/page.tsx` (plus an unused test variable warning); the changed `VoiceOrb3D.tsx` passes ESLint.
- Backend tests: 35 passed; MEDRAS Intelligence SDK tests: 47 passed. These include mocked provider contracts and are separate from live provider/human evidence.

## Recorded-audio and consent checks

- **PASS, one bounded live STT request:** the app UI accepted consent, used the browser `MediaRecorder` to record the existing synthetic speech sample, and sent that recorded WebM through the same-origin proxy. Sarvam Saaras v4 returned HTTP 200 and the non-empty transcript “This is a synthetic voice test. Please show my latest report.” No key or patient data was logged.
- This was synthetic WebAudio input supplied to the browser recorder, **not a physical microphone test** and not a human speech-accuracy evaluation. The original automated Chromium environment's fake audio input left native `getUserMedia()` pending even when its permission state was granted. The probe substitutes the synthetic sample as an audio stream while retaining the real browser `MediaRecorder`, frontend upload path, and live STT request.
- Consent acceptance/refusal, session-profile identity across refresh, permission-denial handling, recorded-file formatting, and transcription response handling have focused frontend/backend regression coverage. Denial is tested with a rejected browser API stub; an actual device permission-denial prompt remains untested.
- An isolated profile was observed empty on first visit, as intended. Clicking **Load Synthetic Demo Pack** ran the real PDF/OCR ingestion path and loaded four reports, five lab series, one draft care task, and the document-upload journey milestone. No other profile's records were copied; the empty state was session isolation, not a persistence regression.
- The earlier Sarvam STT HTTP 400 did not recur in this synthetic WebM test. Its original triggering audio/browser format is not yet known, so that separate report is not considered root-caused.

## Models, languages, and cost observations

- TTS: `bulbul:v4-flash` preferred, `bulbul:v3` alternative; STT: `saaras:v4`.
- Runtime advertises Tamil (`ta-IN`), English (`en-IN`), Hindi (`hi-IN`). Prior live samples cover Tamil/English TTS and one Tamil/code-mix STT. Hindi and human pronunciation quality were not verified.
- Provider status reports ₹20/10,000 characters for v4 Flash and ₹30/10,000 for v3, GST excluded. Previous eight-sample estimate was ₹1.694; the additional short request is about ₹0.06 by configured rate. These are estimates, not an invoice or independently verified final charge.
- Do not enable provider credentials in the judges' default Compose environment. Do not send real health records to speech providers.

## Remaining human acceptance work

Use a real Chrome/Edge device and synthetic records only. Test physical mic permission denial, Tamil and English capture, code-mix transcription, numbers/units/negation, unclear speech, voice interruption, stop/replay, pace selection, one active audio stream, and confirmation gating. Record outcomes without retaining raw voice unless separately authorized. Confirm whether the audible response matches the verified source before claiming a complete voice-first journey.

The opt-in local capture-to-STT check is `assurance/recorded_speech_probe.mjs`. It allows one live STT request only when `MEDRAS_ENABLE_LIVE_STT=1` and a synthetic WAV path is supplied; see `docs/TEST_REPORT.md`.

Full status matrix: `VOICE_ACCEPTANCE_CHECKLIST.md`. Synthetic automated and runtime evidence: `TEST_REPORT.md`.
