# MEDRAS AI — YouTube Demo Metadata, Voiceover Narration & Shot List

## 1. YouTube Upload Metadata
- **Title:** `MEDRAS AI | Voice-First Patient Care OS | Scaler × Wispr Flow Build for Bharat`
- **Visibility:** Public or Unlisted (<= 3:00 total runtime; target **2:50**)
- **Thumbnail:** `deliverables/thumbnail.png` (and vector source `deliverables/thumbnail.svg`)
- **Captions:** `deliverables/medras-demo.en.srt`
- **Description:**
  ```text
  MEDRAS AI (Medical Evidence-driven Document Retrieval and Action Support) by Riven.
  Your Health. Your Language. Your Voice.

  An experimental voice-first Patient Care OS built for the Scaler × Wispr Flow Build for Bharat hackathon (Healthcare Access track).
  - Keyless Docker Compose startup (`docker compose up` — no .env or paid keys required)
  - Real PDF & scanned image extraction (PyMuPDF + Tesseract OCR eng+tam)
  - Tamil, Tanglish & English voice interaction with clickable page-level source provenance
  - Compatible-unit longitudinal lab comparison & 3D Personal Health Knowledge Graph (with 2D/table fallback)
  - Explicit confirmation-gated local Care Calendar (Asia/Kolkata) + RFC 5545 .ics export
  - Medication teach-back mismatch detection & clinician review escalation
  - Nijam-adapted healthcare scam screening, bill arithmetic audit, SAFER clinic lookup & strict profile isolation

  Disclaimer: Uses strictly synthetic test fixtures (DEMO-001). MEDRAS AI is an experimental prototype — not a medical device, clinical diagnostic tool, or substitute for a qualified doctor.
  ```

---

## 2. Full Voiceover Narration & Shot List (00:00 – 02:50)

| Shot | Time | Camera / Screen Action | Voiceover Narration |
|---|---|---|---|
| **S01** | `00:00–00:15` | Landing page (`http://localhost:3000`). Pan across *"Your medical records have a voice."* and interactive 3D Document-to-Intelligence schematic. | "In India, patients often leave clinics holding English lab PDFs and discharge sheets they struggle to act on at home. Meet MEDRAS AI by Riven — a voice-first Patient Care Operating System built for Bharat." |
| **S02** | `00:15–00:30` | Click **Open MEDRAS** (`/app`). Tap **Allow Voice (தமிழ் / Tanglish)**. Speak into mic and show live audio-reactive Three.js Voice Orb. | "MEDRAS never listens silently. Once you grant explicit microphone consent and select Tamil or English, the 3D intelligence orb responds directly to your live microphone waveform." |
| **S03** | `00:30–00:55` | Open **Health Vault**. Drag & drop synthetic PDF lab reports & discharge summary (or click **Load Synthetic Demo Pack**). Click **Inspect Source & Fields** to view rendered page preview & extracted OCR values. | "Upload a lab report, prescription, or camera photo. PyMuPDF and Tesseract extract measurements with page-level provenance, flag missing fields like Creatinine, and quarantine prompt-injection attempts." |
| **S04** | `00:55–01:25` | Return to **Voice Desk**. Speak: *"Ennoda latest blood report-la enna change irukku?"* Show Tamil spoken summary, compatible-unit Hemoglobin delta (`+1.4 g/dL`), incompatible glucose unit warning, and open original cited page. | "Ask naturally in Tanglish or Tamil. MEDRAS compares only compatible lab units, reads the summary aloud in Tamil, separates incompatible mg/dL vs mmol/L readings, and links directly to the source page." |
| **S05** | `01:25–01:45` | Ask *"Why was I prescribed Medicine A?"* -> show honest abstention (`No evidence`). Switch to **3D Graph** tab, orbit nodes, click observation node -> open source page. | "Ask why a drug was prescribed when the reason isn't documented, and MEDRAS refuses to guess. Every fact connects cleanly to its source document inside the 3D and accessible 2D Knowledge Graph." |
| **S06** | `01:45–02:05` | Switch to **Teach-Back**. Speak *"before breakfast"* for Medicine A -> show **Mismatch** alert (*record says after breakfast*), clinician review flag. Repeat *"after breakfast"* -> **Matched**. | "In spoken Teach-Back, saying 'before breakfast' when your discharge sheet specifies 'after breakfast' triggers an instant mismatch warning and repeats the verified instruction." |
| **S07** | `02:05–02:25` | Return to **Voice Desk**. Ask *"When is my next follow-up? Add it to my calendar."* Show `5 Dec 2026 10:00 AM IST` read-back card. Say *"Yes, add pannunga"*, show local save + truthful Google Calendar `key_not_set` badge, download `.ics`. | "Follow-ups never write silently. MEDRAS reads back the exact IST date and waits for verbal confirmation before saving an idempotent local calendar event and .ics export — reporting honestly when cloud OAuth keys are unset." |
| **S08** | `02:25–02:40` | Open **Care & Safety** and **Status & Offline** tabs. Show 403 Profile Isolation (`DEMO-001` vs `DEMO-002`), Nijam Scam Shield, Bill Arithmetic Audit, and offline passport pin. | "Strict profile isolation, healthcare scam screening, deterministic bill checks, and opt-in offline Emergency Passports keep patient data safe." |
| **S09** | `02:40–02:50` | Closing shot on Voice Orb + *"Your Health. Your Language. Your Voice."* | "MEDRAS AI — keyless, source-cited, and voice-first. Built with Docker Compose for Healthcare Access." |
