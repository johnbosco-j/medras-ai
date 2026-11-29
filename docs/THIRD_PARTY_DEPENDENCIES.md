# Third-party dependencies, providers, costs, and licensing

This inventory records the observed implementation and runtime, not a guarantee of future provider pricing or availability. Checked **2026-11-29**. No real patient records were sent to an external provider.

## Application dependencies

| Component | Observed use | License / release note |
|---|---|---|
| Next.js 16, React, TypeScript, Tailwind CSS, Three.js | Frontend, proxy, accessible visualizations | Frontend lockfile is present. Package metadata scan found 185 packages without a direct `license` field; metadata alone is not a complete license audit. |
| FastAPI, Pydantic, SQLAlchemy, aiosqlite | API and local persistence | Open-source dependencies; exact transitive license notices still require review. |
| pypdfium2 5.15.2, pdfplumber 0.11.9, ReportLab 4.4.6 | PDF rendering, positioned text and synthetic PDF generation | BSD/Apache-2.0 and bundled PDFium notices, MIT, and BSD respectively. See [third-party notices](../THIRD_PARTY_NOTICES.md). |
| Pillow 13.0.0, Tesseract OCR (`eng+tam`) | Local image preprocessing and OCR | Tesseract is installed in the backend image. Check the system-package and language-data notices for distribution. |
| `intelligence/` package | Intent, evidence ranking, conversational rendering, teach-back | MEDRAS-owned package; internal Riven code adaptations and publication permissions are listed in `docs/REUSE_AUDIT.md` and must be confirmed before external publication. |
| SQLite and local files | Keyless DB, uploads, indexes | No service fee. Host security, durability, encryption, backup, and retention are operator responsibilities. |

The internal frontend package scan reported 515 MIT, 36 Apache-2.0, 34 ISC, 17 BSD-family, several other permissive licenses, one LGPL-3.0-or-later package, and 185 packages without a direct package.json license label. This is a preliminary metadata inventory, not a legal review or complete transitive notice file.

## Optional services

| Provider | Intended use | Observed status | Cost / availability risk and fallback |
|---|---|---|---|
| Sarvam AI | Indian-language TTS/STT | Main private local runtime reported `bulbul:v4-flash` and `saaras:v4` available. One synthetic English TTS call through the application proxy returned valid WAV audio. Previous bounded probes verified eight TTS WAV samples and one synthetic Saaras transcription. | Runtime pricing reported ₹20 per 10,000 characters for Bulbul v4 Flash, ₹30 per 10,000 for v3; previous config reports Saaras at ₹0.49/min. GST/account terms may differ; treat as estimates, not an invoice. One 29-character TTS request is estimated at about ₹0.06 before tax. Keyless fallback is browser speech where supported or explicit provider-unavailable status. |
| OpenAI / Google AI | Optional language model | `LLM_PROVIDER=none`; no live model call was verified on the current query path. | Costs/terms not verified. No paid request is made at startup. Current local evidence retrieval does not claim to be an LLM. |
| Google Calendar | Optional external calendar sync | OAuth is not configured; provider status reports `key_not_set`. | Pricing/quotas not assessed. Local confirmed task storage and ICS export are available; do not report an external sync as successful. |
| Local models | Optional inference/embeddings | Disabled by default; no model weights downloaded at startup. | Hardware, model license, and storage costs depend on any future model choice. No device-offline inference claim. |
| Tesseract / PDF processing | Local OCR and extraction | Tesseract `eng+tam` and PDF processing run in Docker. | No per-call provider fee. Accuracy depends on document quality; verify critical fields against the source. |

Prices are runtime/configuration observations, not independently audited invoices. Recheck official provider pricing, data retention, region, quota, and terms before enabling paid services. Do not send real medical records to optional providers during demo/testing.

## Reuse and publication review

`docs/REUSE_AUDIT.md` describes adaptations from Riven-owned source repositories and an MIT-licensed source. The original `source_projects/` directory is outside this app repository and must not be copied or published. Internal source repositories need explicit documented rights/approval for public derivative distribution.

The shared release replaced PyMuPDF with PDFium and pdfplumber. ReportLab generates the fixtures and pitch deck. The owner approved MIT redistribution for the derivatives listed in the reuse audit. The GitHub source contains dependency declarations and approved project assets. Third-party modules keep their package licenses.
