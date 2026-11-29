# Voice quality acceptance checklist

This checklist separates software/runtime evidence from physical microphone and human listening evidence. Do not claim a live microphone test from injected or typed transcripts.

## Current evidence

| Item | Evidence | Status |
|---|---|---|
| Keyless provider behavior | Isolated no-`.env` runtime reports provider `none` / `key_not_set`; missing-provider response is explicit. | PASS |
| Optional Sarvam provider | Main local runtime reports Bulbul v4 Flash and Saaras v4 available. | PASS (runtime status) |
| Live TTS response | One short synthetic request through the frontend proxy returned valid 1.75-second WAV audio. | PASS (bounded provider call) |
| Live STT | One previous synthetic Saaras v4 transcription succeeded; no microphone capture was involved. | PASS (sample only) |
| Frontend audio lifecycle | Existing genuine WAV sample was played through the UI path; Stop and replay were exercised with synthesis response intercepted. Pace logic has software-test coverage. | PASS (sample playback only) |
| Voice regression tests | Frontend focused voice suite includes the brand-context regression; full frontend suite 27 passed. Backend provider tests use mocked transport. | PASS (software only) |
| Human microphone, listening, and pronunciation | No physical device/browser session or human listening evaluation. | NOT TESTED |
| Invalid provider credentials / provider failure UX | Not exercised against a deliberately invalid credential. | NOT TESTED |
| Playback failure, interruption, and overlap on real hardware | Not physically tested. | NOT TESTED |
| Hindi spoken quality | Provider advertises Hindi, but no end-to-end or human Hindi evaluation. | NOT TESTED |

## Repeatable software checks

```sh
cd medras-app/frontend
npm test -- --reporter=dot src/test/voicePipeline.test.ts
npx eslint src/lib/voiceEngine.ts src/lib/voicePreferences.ts \
  src/lib/speechFormatter.ts src/lib/api.ts src/components/VoiceStudio.tsx

cd ..
backend/.venv/bin/pytest -q backend/tests/test_speech_service_contract.py \
  backend/tests/test_neural_voice_and_hardening.py
```

The synthetic Assurance `paid_audio` check is skipped by default and requires explicit opt-in and a nonzero budget. Do not use real patient text.

## Required human run

Use a real Chrome or Edge device with microphone and speakers at `http://localhost:3000/app`. Use only the synthetic MEDRAS fixture and do not record real patient data or another person's voice without consent.

1. Confirm the displayed provider matches the actual runtime; in keyless mode, verify the browser fallback or explicit unavailable state.
2. Speak short Tamil and English questions; confirm the captured/transcribed words, negation, dates, units, and numbers against what was said.
3. Ask a source-grounded synthetic question; verify each citation and hear the spoken answer.
4. Stop and repeat once; confirm no overlap and that playback stops. Change pace and choose an advertised persona.
5. Deny microphone/audio permission, interrupt speech, and simulate unclear input. The app must report failure and must not create actions.
6. Ask for a local follow-up; confirm date/time aloud and verify that no action occurs without explicit confirmation.

Record browser/OS, provider state, language, transcript correctness, playback outcome, and pass/fail. Do not retain raw audio unless explicitly authorized. Current human test result: **NOT TESTED**.
