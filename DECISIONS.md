# Infrastructure decisions

| Decision | Rationale |
|---|---|
| SQLite in a named Compose volume by default | Keeps `docker compose up` keyless and avoids extra database infrastructure; data persists across container recreation. |
| No model service/download in default Compose | Prevents large downloads and startup dependency on credentials, network, or costly services. |
| Backend and frontend are named `backend` and `frontend` | Matches service discovery and the agreed port/URL requirements. |
| Frontend receives `BACKEND_INTERNAL_URL=http://backend:8000` | Container-to-container calls use the Compose DNS name; browser-facing API base is separately localhost. |
| Health dependency gates frontend startup on backend health | Prevents frontend startup racing a backend that has not initialized. |
| Optional provider variables default empty | Startup remains independent of API keys; absence must be surfaced as unavailable by application code. |
| Healthchecks use Python/Node runtimes | Avoids assuming `curl` is installed in either application image. |
| Use permissively licensed PDF tooling for the public snapshot | PDFium, pdfplumber and ReportLab are being checked in isolation before replacing the current PyMuPDF runtime. Final reader selection depends on exact measured values and provenance in the integrated API. |
| Defer the optional Vercel deployment until a persistent backend host is available | The owner prioritised GitHub and the durable, keyless Compose release. The current backend needs private, persistent SQLite and document storage. |
