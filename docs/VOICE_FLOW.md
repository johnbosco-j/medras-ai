# MEDRAS AI — Voice Interaction & State Machine

## Voice State Machine
`IDLE → LISTENING → TRANSCRIBING → INTERPRETING → RETRIEVING → SPEAKING → CONFIRMING → EXECUTING → COMPLETE`
With explicit recovery states: `ERROR`, `OFFLINE`, and user interruption (`Stop Audio` / `cancel`).

## Consent & Privacy
- Voice recording requires explicit gesture and profile consent (`POST /profiles/{profile_id}/voice-consent`).
- No background or covert microphone recording occurs.
- Switching patient profiles immediately stops active speech synthesis/recognition and clears stale `CONFIRMING` action proposals.

## Language & Spoken Commands
- **Languages:** Tamil (`ta-IN`), Tanglish (`ta-Latn`), English (`en-IN`), with Hindi detection support in the backend safety/language layer.
- **Spoken Navigation & Action Commands:**
  - `"Tamil-la pesunga"` / `"switch to tamil"` → switches UI and speech synthesis to Tamil (`ta-IN`).
  - `"switch to english"` → switches UI and speech synthesis to English (`en-IN`).
  - `"Add my hospital reports"` → opens Health Vault upload/camera picker.
  - `"Show original report"` → opens the cited document's page preview modal.
  - `"Repeat slowly"` → replays the last spoken answer at `0.78x` speed.
  - `"Yes, add pannunga"` / `"confirm"` → executes a pending `CONFIRMING` calendar action with an idempotency key.
  - `"Cancel"` → cancels active speech or declines a pending confirmation without creating a calendar event.

## Provider Architecture & Failure Recovery
- **Keyless Default (`SPEECH_PROVIDER=none`):** Uses browser Web Speech API (`SpeechRecognition` / `speechSynthesis`) plus Web Audio API `AnalyserNode` to drive the 3D Voice Orb (`VoiceOrb3D.tsx`) from measured microphone amplitude.
- **Optional Sarvam AI (`SPEECH_PROVIDER=sarvam`):** Configured via `SARVAM_API_KEY`; backend `/voice/transcribe` and `/voice/synthesize` call Sarvam REST endpoints. When unconfigured, they truthfully return `provider_unavailable`.
- **Recovery Cases:**
  - Microphone denied / unsupported browser → clear status banner + editable text input fallback.
  - Ambiguous follow-up date (e.g., missing clock time or `"fifth or fifteenth"`) → `date_ambiguous: true` blocks automatic confirmation until user clarifies.
  - No evidence / unsupported `"why was I prescribed this?"` → abstains (`grounded: false`) and advises asking the prescribing clinician.
  - Emergency symptoms (e.g. chest pain, difficulty breathing) → immediate escalation directing to 108 / 112 in India.
