# Hackathon compliance status

Statuses reflect direct evidence as of **2026-11-29**. No public deployment or final submission was performed.

| Requirement | Status | Evidence |
|---|---|---|
| Healthcare Access track, solo entry, MEDRAS AI | PASS | Recorded in the competition brief; confirm final portal fields before submission. |
| Public GitHub repository containing only MEDRAS | BLOCKED | No remote/public repository exists. Publication is on hold for PyMuPDF dual-license and internal-code reuse authorization review. |
| Exact keyless Docker startup | PASS | Isolated clean Compose project built and became healthy without `.env`, keys, or external database. `docker compose up` is the documented command. |
| `.env.example` | PASS | Optional settings use placeholders; `.env` is ignored and was not read by the secret scan. |
| Working voice-first prototype with a real microphone | NOT TESTED | Sarvam TTS returned real audio through the app proxy and the UI handled saved real audio samples. Physical microphone/STT and human listening are not verified. |
| Synthetic document upload, extraction, evidence, citations | FAIL | Existing basic scenarios passed, but the new independent table corpus scored the available extraction v2.0 reader at 7/24 complete fields; 9 values were missing. Vision is NOT TESTED because no reader target is available. |
| Independent blood-urea exact-answer/citation regression | NOT TESTED | The new table corpus measures structured extraction only; question-answer and citation acceptance remain unrun. |
| User-confirmed local calendar task | PASS | Synthetic confirmation/idempotency and ICS export verified; Google Calendar OAuth is not configured. |
| Teach-back | PASS | Synthetic mismatch workflow and source-linked professional-review status verified. |
| Security/privacy review | PASS with limitation | One MEDIUM sibling-profile bypass was fixed and regression-tested. Review scope is not a penetration test; use synthetic data only. |
| Pitch PDF ≤30 pages and ≤10 MB, selectable text | PASS | 18 pages, 1,239,986 bytes, selectable text on all pages; test, voice/offline, and pricing claims were corrected. |
| Deck problem, solution, users, addressable market, dependencies, costs, risks, go-to-market | PASS | Selectable text reviewed after regeneration; relevant topics are present. |
| YouTube video public/unlisted, ≤3 minutes | BLOCKED | No genuine video file or YouTube URL exists. Scripts and subtitles do not satisfy this requirement. |
| Optional public deployment | NOT TESTED | No cloud environment is configured. Vercel CLI is not installed; local SQLite/uploads require durable hosting. |
| Final portal submission | NOT TESTED | No submission was made. Obtain explicit owner authorization before the final irreversible submission. |

See `TEST_REPORT.md`, `THIRD_PARTY_DEPENDENCIES.md`, `DEPLOYMENT.md`, and `../RELEASE_CHECKLIST.md`.
