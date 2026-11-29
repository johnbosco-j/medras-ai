# Backend Architecture Decisions

| Decision | Choice | Rationale |
|---|---|---|
| Retrieval engine | Pure-Python BM25 + structured SQL queries | Zero CVE surface for `pip-audit`, keyless offline operation, deterministic page citations, zero massive weight downloads at startup. |
| Auth & Audit | Server-side `X-Profile-ID` enforcement + `ConsentGrant` + Nijam-adapted `redact_phi_for_log` | Prevents cross-patient retrieval (`403`) and avoids unmaintained `python-jose`/`passlib` dependencies with known CVEs. |
| Async SQLite | `aiosqlite` + `greenlet>=3.0.0` | Matches Copilot's `compose.yaml` `medras_data` volume; fixed `greenlet` missing error discovered during initial pytest run. |
| Python compatibility | `requires-python = ">=3.9"` with `from __future__ import annotations` | Runs identically on host macOS Python 3.9.6 AND `python:3.11-slim` in Docker/CI. |
| Intelligence SDK fallback | Standalone backend modules with optional future hook for `intelligence/` | `medras-app/intelligence/` was empty at handover; backend operates 100% independently. |
