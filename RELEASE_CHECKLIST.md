# MEDRAS AI release checklist

| Gate | Evidence |
| --- | --- |
| Source and licensing | Public GitHub repository. Riven redistribution approval and third-party notices are recorded. PDFium, pdfplumber and ReportLab replaced PyMuPDF. |
| Core document reader | 24/24 complete fields across four synthetic layouts. Zero incorrect values and zero reference-range substitutions. Two additional layouts passed 7/7 exact readings and citations. |
| Retrieval and care | 28/28 independent value and citation pairs. Longitudinal follow-up, uncertain-answer handling, source-backed teach-back, explicit local calendar confirmation and ICS export passed. |
| Local data protection | Session and profile isolation, no-store responses, CSRF, upload rejection, source deletion, and retention of unrelated and separately confirmed care records passed. Consent and provider caps were checked in backend tests. |
| Frontend | 45 Vitest tests, TypeScript, ESLint, and production Docker build passed. |
| Python and Assurance | 112 Python tests and 134 subtests passed. Assurance recorded 29 passes and zero failures. Remaining runner statuses are detailed in the test report. |
| Live speech | Chromium completed one synthetic live transcription and playback using Gokul Tamil at 1.0×. Physical microphone and human listening remain open. |
| Keyless verification | The anonymous clone verifier starts a fresh Compose stack and checks session isolation, provider fallback and persistence across restart. |
| Media | 18 selectable-text slides under 10 MB. The 70-second H.264/AAC demo is ready for upload. |
| Optional public application | Pending an authorized durable FastAPI/OCR host with private storage. |
| Final submission | Upload the demo to YouTube, check the watch link while signed out, and review the competition form for owner approval. |

[Release test report](docs/TEST_REPORT.md) · [Independent audit](docs/FINAL_RELEASE_AUDIT.md) · [Submission manifest](deliverables/SUBMISSION_READY.md)
