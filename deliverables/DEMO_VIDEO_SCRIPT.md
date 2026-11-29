# MEDRAS AI — YouTube Demo Video Production Script (Target 2:50)

**Title:** `MEDRAS AI | Voice-First Patient Care OS | Scaler × Wispr Flow Build for Bharat`
**Visibility:** Public or Unlisted YouTube (must be <= 3:00; no Vimeo or Google Drive links)
**Thumbnail Concept:** Warm ivory background (`#FAFAE9`), deep ink border (`#17191F`), lilac 3D voice orb (`#EADBF8`), bold MEDRAS AI mark, and subtitle `"Your health. Your voice."`

**Description Template:**
> MEDRAS AI (Medical Evidence-driven Document Retrieval and Action Support) by Riven — an experimental voice-first prototype helping patients understand uploaded health records in Tamil, Tanglish, and English, verify medication timing with teach-back, and save explicitly confirmed follow-ups to a local calendar.
> Uses strictly synthetic demonstration data (`DEMO-001`). Not a medical device or clinical substitute.
> GitHub Repository: `<INSERT_PUBLIC_REPO_URL>`

---

## Shot List & Narration (00:00 – 02:50)

| Time | Visual / Screen Action | Spoken Narration & Captions |
|---|---|---|
| **00:00–00:15** | Open on Landing Page (`http://localhost:3000`) showing *"Your medical records have a voice."* | *"Millions of patients in India leave hospitals with English PDFs and prescriptions they can't easily navigate in their own language. MEDRAS AI turns scattered health documents into a verified, voice-first care companion."* |
| **00:15–00:30** | Click **Open MEDRAS** (`/app`). Show Voice Onboarding consent banner and tap **Allow Voice (தமிழ் / Tamil)**. Show 3D Voice Orb responding to live mic. | *"MEDRAS never records covertly. After explicit consent, the central 3D voice orb reacts in real time to your microphone."* |
| **00:30–00:55** | Switch to **Health Vault**. Upload synthetic lab PDFs and discharge summary (or click **Load Synthetic Demo Pack**). Click **Inspect Source** to show rendered page image + extracted OCR text. | *"Upload a lab report, discharge summary, or scanned photo. PyMuPDF and Tesseract OCR extract values with page-level provenance—and quarantine prompt-injection attempts."* |
| **00:55–01:25** | Return to **Voice Desk**. Speak into real microphone: *"Ennoda latest blood report-la enna change irukku?"* Show live transcript, Tamil spoken answer, and click a citation pill to open original page. | *"Ask in Tamil or Tanglish. MEDRAS compares compatible historical readings—showing Hemoglobin and HbA1c changes with exact dates and clickable page citations, while flagging incompatible units separately."* |
| **01:25–01:45** | Ask *"Why was I prescribed Medicine A?"* -> show honest abstention (`No evidence`). Show **Timeline & Graph** tab with 2D chart & Health Knowledge Graph. | *"If a reason isn't in your records, MEDRAS abstains instead of guessing. Every document, lab, and conflict appears in your Personal Health Knowledge Graph."* |
| **01:45–02:05** | Switch to **Teach-Back**. Speak *"before breakfast"* for Medicine A -> show **Mismatch** alert (*documented: after breakfast*), clinician review flag, and source link. Repeat *"after breakfast"* -> **Matched**. | *"In Teach-Back, saying 'before breakfast' when the record says 'after breakfast' immediately flags a mismatch and re-explains the documented instruction."* |
| **02:05–02:25** | Speak *"When is my next follow-up? Add it to my calendar"*. Show confirmation card, click **Confirm Local Save** (`Asia/Kolkata`), show truthful Google Calendar `key_not_set` fallback, and download `.ics`. | *"Follow-ups are never saved silently. After explicit confirmation, MEDRAS creates an idempotent local Asia/Kolkata calendar entry and downloadable ICS file—and reports truthfully when Google OAuth keys aren't set."* |
| **02:25–02:40** | Briefly show **Care & Safety** tab (Profile Isolation `DEMO-001` vs `DEMO-002`, Nijam Scam Shield, Bill Arithmetic Audit) and **Status** tab (`/providers/status`). | *"Profiles stay strictly isolated, suspicious payment SMS links are screened without opening URLs, and bill math is audited deterministically."* |
| **02:40–02:50** | Closing frame on MEDRAS Voice Orb + *"Scan · Speak · Understand · Verify · Act · Follow up."* | *"MEDRAS AI — Your health, your language, your voice. Built keyless with Docker Compose for Healthcare Access."* |
