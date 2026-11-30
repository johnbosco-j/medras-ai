# MEDRAS AI release status

Public source is available at [johnbosco-j/medras-ai](https://github.com/johnbosco-j/medras-ai). The application runs on localhost with keyless Docker Compose.

| Gate | Result |
| --- | --- |
| Local application | FastAPI and Next.js rebuilt with Docker. Optional speech credentials are used only by the configured local instance. |
| Medical table reader | Integrated local Vision and PDFium, 24/24 complete fields on the synthetic corpus, with zero incorrect measured values or reference-range substitutions. One matching photographed field remained flagged for review. |
| Local Assurance | 29 pass, 0 fail, 1 blocked by the runner's restart policy, 2 skipped, 3 not tested. |
| End-to-end rehearsal | Unseen report, 4/4 fields, exact cited reading, live Sarvam transcription, generated Tamil audio and confirmed local scheduling. |
| Licensing and credentials | Riven MIT permission recorded. PDFium, pdfplumber and ReportLab replace PyMuPDF. The staged index and repository scan reported no credential matches. |
| Pitch deck and video | 18 selectable-text slides, 4.44 MB. 70-second playable MP4 with audio. |
| YouTube | Upload pending. The manifest provides the exact upload steps. |
| Optional public application | Pending an authorised persistent FastAPI/OCR host with private storage. |
| Competition form | Final submission pending owner approval. |

[Release test report](TEST_REPORT.md) · [Submission manifest](../deliverables/SUBMISSION_READY.md)
