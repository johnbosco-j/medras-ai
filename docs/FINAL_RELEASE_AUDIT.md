# MEDRAS AI release audit

**Reviewed on 30 November 2026.** This audit covers the public source and the synthetic-data Docker release. Earlier extraction and security reports describe older snapshots.

## Medical document verification

| Check | Result |
| --- | --- |
| Integrated Vision table suite | 24/24 complete fields across four synthetic layouts. Zero incorrect measured values and zero reference-range substitutions. |
| Scanned multipage HbA1c | The first OCR pass could not read both cells. The revised reader recovered the printed **5.7%**, range **4.0–5.6**, and the result's page 2 provenance. |
| Additional uploaded layouts | 7/7 exact results and 7/7 date-specific responses with matching source pages. The layouts cover changed column order, repeated analytes across dates, scientific notation, and Blood Urea versus BUN. |
| Independent direct medical questions | 28/28 exact value and unit answers with 28/28 matching document and page citations. |
| Review behavior | One photographed field still carried a review flag even though its extracted value matched the fixture. Ambiguous results still require checking against the original. |

The reader tries a bounded second pass only for low-confidence invalid value or unit cells. Both reprocessed crops must return the same text with adequate OCR confidence. The fixture code contains the expected values. Runtime extraction does not.

[Current table report](../assurance/reports/table-reading/summary.md) · [Additional layout probe](../assurance/extra_layouts.py)

## Security and persistence

- Server-validated sessions blocked cross-session and unauthorized sibling-profile access to documents, retrieval, the knowledge graph, the emergency passport, and care tasks. Session refresh retained the authorized records.
- Deleting a synthetic upload removed its source, preview, indexed result, and derived evidence. Unrelated records and separately confirmed care actions were retained.
- Sensitive routes returned `Cache-Control: no-store`. The browser check found no legacy medical cache entries. Foreign-origin mutations, invalid files, and a 12 MiB upload were rejected.
- The backend requires current session consent before sending audio to transcription. Revoke and denial cases are covered by tests. Separate tests verified the request cap and disabled provider calls in public-demo mode.
- A concurrent upload previously failed because SQLite held the writer lock through OCR. New uploads extract the document before the first write. A regression test checks that another SQLite connection can acquire the writer lock during OCR.

[Security scope](../SECURITY.md) · [Release test report](TEST_REPORT.md)

## Browser and Assurance

Release Assurance recorded 29 passes, zero failures, one blocked check, two skips and three untested checks. The browser workflow passed on desktop and mobile. It exercised the source viewer, a live Sarvam transcription and Gokul Tamil playback at 1.0×, the exact cited result, explicit care confirmation, historical comparison and teach-back mismatch. The recording source was synthetic audio injected into Chromium. Physical microphone testing and human listening remain pending. Google Calendar OAuth and public hosting require separate infrastructure or authorization.

[Assurance report](../assurance/reports/summary.md) · [Browser speech evidence](../assurance/reports/remediation-browser-live.json)

## Publication and compliance

The repository is public. The project uses PDFium, pdfplumber, ReportLab and Tesseract for its local reader. Redistribution permission covers the identified Riven derivatives. The publication review excluded keys, local databases, uploads, recordings, original private repositories and restricted or heavyweight model files.

[Public repository](https://github.com/johnbosco-j/medras-ai) · [Third-party notices](../THIRD_PARTY_NOTICES.md) · [Release checklist](../RELEASE_CHECKLIST.md)
