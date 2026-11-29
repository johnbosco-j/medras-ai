# MEDRAS AI — Offline & Local Execution Matrix

MEDRAS separates **server-local keyless execution** (running Docker Compose or localhost backend without external API keys) from **client browser capabilities** and **network-dependent optional providers**.

| Capability | Keyless Localhost / Docker (No Internet) | Browser / Client Notes | External Provider Required? |
|---|---|---|---|
| PDF text extraction (`PyMuPDF` / `pdfplumber`) | Available | Runs inside backend container | No |
| Image / scanned PDF OCR (`Tesseract eng+tam`) | Available (inside Docker image) | Quality depends on image clarity; low-confidence fields flagged | No |
| Patient-scoped BM25 & SQL retrieval | Available | Deterministic local execution | No |
| Historical lab comparison & conflict flagging | Available | Compatible units only | No |
| Local Care Calendar & `.ics` export | Available (`Asia/Kolkata`) | Stored in SQLite `medras_data` volume | No |
| Teach-back mismatch verification | Available (text/transcript) | Live mic STT depends on browser/provider | No |
| Nijam Shield & Bill Arithmetic Audit | Available | Never opens external URLs | No |
| SAFER KDTree Facility Directory | Available | Static sample directory; not live bed/ambulance data | No |
| Browser Web Speech STT / TTS | Depends on browser/OS | Chrome/Edge Web Speech API typically requires internet; Safari/Firefox vary | Browser vendor service |
| Sarvam AI STT / TTS | Unavailable (`key_not_set`) | Requires `SPEECH_PROVIDER=sarvam` + `SARVAM_API_KEY` + internet | Yes |
| Cloud LLM / Google Calendar OAuth | Unavailable (`key_not_set`) | Requires explicit API keys / OAuth credentials + internet | Yes |
