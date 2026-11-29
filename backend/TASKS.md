# Backend Tasks

- [x] Recover Claude's scaffold (`pyproject.toml`, `config.py`, `database.py`) and fix SQLAlchemy `greenlet` dependency
- [x] Publish `contracts/API_CONTRACT.md` and `INTEGRATION_STATUS.md`
- [x] Implement SQLAlchemy models (`PatientProfile`, `ConsentGrant`, `Document`, `DocumentPage`, `DocumentSpan`, `Observation`, `MedicationInstruction`, `BillLineItem`, `CareTask`, `TeachBackAttempt`, `AuditEvent`)
- [x] Implement PDF & image ingestion (`PyMuPDF`, `Pillow`, `pytesseract` fallback when system binary absent)
- [x] Implement patient-scoped BM25 RAG, historical compatible-unit comparison, safe abstention, emergency escalation
- [x] Implement Personal Health Knowledge Graph & Timeline API
- [x] Implement idempotent local calendar, ICS export, and honest Google OAuth status
- [x] Implement spoken teach-back verification & conflict flagging
- [x] Implement Nijam-adapted Shield, deterministic bill audit, and SAFER KDTree Reach
- [x] Write `backend/Dockerfile` and `.dockerignore`
- [x] Generate synthetic fixtures (`DEMO-001`) and pass pytest suite (8/8 tests)
- [ ] Verify `docker compose up` build & runtime once Docker daemon is running
- [ ] Run Playwright E2E acceptance suite against live backend + frontend
