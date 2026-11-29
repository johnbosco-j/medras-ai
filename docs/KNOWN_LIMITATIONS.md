# MEDRAS AI — Known Limitations

1. **Experimental Prototype:** Not a certified medical device; has not undergone clinical safety validation, regulatory review, or formal security penetration testing.
2. **Environment Runtime Verification Pending:** In the current build environment, Docker daemon was unavailable and Node.js was not installed on the host PATH, so container startup (`docker compose up`) and `npm run build` have not yet been executed locally (must be run on a machine with Docker Desktop running).
3. **Browser Speech Dependency:** In keyless mode (`SPEECH_PROVIDER=none`), live voice STT/TTS relies on the client browser's Web Speech API (`SpeechRecognition` / `speechSynthesis`), whose Tamil accuracy and offline availability vary by browser/OS (typically requiring internet in Chromium).
4. **OCR Quality on Noisy Photos:** Handwritten prescriptions or blurry/low-light photos depend on Tesseract (`eng+tam`) installed inside the Docker image; low-confidence fields require human review against the original page preview.
5. **External Integrations Require Keys:** Google Calendar OAuth sync, Sarvam AI speech, and cloud/local LLMs remain `key_not_set` until explicitly configured in `.env`.
6. **Facility Directory Scope:** MEDRAS Reach uses a curated sample directory for spatial lookup demonstration and does not provide live hospital bed availability or ambulance dispatch.
