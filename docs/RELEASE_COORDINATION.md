# Final release coordination

Codex owns the root release configuration, deployment verification, integration snapshot and publication. The backend, frontend, Vision and Assurance owners retain their work directories until they record a handoff. Use the existing handover file to record released paths and test commands.

## Publication dependencies

- Internal Riven adaptations are listed in [REUSE_AUDIT.md](REUSE_AUDIT.md). The Riven rights holder has authorised public MIT redistribution of the listed MEDRAS derivatives. Original projects and their assets remain outside the release.
- The current backend installs PyMuPDF. For an MIT release, replace that runtime dependency with a permissively licensed reader/rendering stack or record an alternative approved by the owner. Preserve existing reader test cases and remeasure exact values, citations and page provenance. PDFium through pypdfium2 is a candidate for rendering, pdfplumber for positioned text and tables, and ReportLab for synthetic PDF generation. [PDFium binding licensing](https://pypdfium2.readthedocs.io/en/stable/readme.html#licensing)
- Recovered Copilot results refer to the current measured baseline. A dedicated Vision runtime and its handover were absent during initial recovery. Experimental model training is outside the critical release path.
