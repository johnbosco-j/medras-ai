# MEDRAS AI submission manifest

| Submission field | Verified value |
| --- | --- |
| Build type | Extension of Round 1 idea |
| Project | MEDRAS AI by Riven |
| Theme | Healthcare access |
| State | Tamil Nadu |
| Public repository | [johnbosco-j/medras-ai](https://github.com/johnbosco-j/medras-ai) |
| Verified application revision | [`6fc91d819430b7a9a1ed1b29fbeccd03aecbc5df`](https://github.com/johnbosco-j/medras-ai/commit/6fc91d819430b7a9a1ed1b29fbeccd03aecbc5df) |
| CI | [Backend, frontend and Compose jobs passed](https://github.com/johnbosco-j/medras-ai/actions/runs/46349038952). |
| YouTube demonstration | [MEDRAS AI — Build for Bharat Hackathon 2026](https://youtu.be/n6_hLUaaJlw) |
| Pitch deck | Attach the owner-corrected local `deliverables/MEDRAS_AI_Pitch_Deck.pdf`. |
| Optional live application | Leave blank. Vercel access was verified. Deployment requires an authorized persistent FastAPI/OCR container host with private durable storage for SQLite, uploads and previews. |
| Keyless startup | From the repository root run `docker compose up` and open `http://localhost:3000`. An anonymous clean clone of the verified revision started without credentials and retained isolated synthetic records after a backend restart. |

Local testing verified 24/24 complete synthetic table fields and 28/28 exact value and source citation pairs. The browser flow verified synthetic Tamil speech, a cited answer and a confirmed local care task. Assurance recorded 29 passes, zero failures, one blocked check, two skips and three untested checks. The clean-clone probe separately verified restart persistence. Public HTTPS application testing remains pending a host.

## Submission steps

1. Paste the repository and published YouTube URLs into the competition form. Attach the corrected pitch deck.
2. Leave the optional live application URL blank and review the form. Final submission requires owner approval.

[Deployment configuration](../deploy/README.md) · [Release test report](../docs/TEST_REPORT.md)
