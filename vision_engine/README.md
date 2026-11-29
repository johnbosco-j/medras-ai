# MEDRAS Vision (`medras-vision`)

Table-aware medical document understanding, column-role intelligence, and critical value validation for **MEDRAS AI**.

## Core Architecture
- **Table-First Spatial Engine (`spatial_table.py`):** Preserves native PDF word coordinates (pdfplumber) and multi-pass OCR word bounding boxes (`Tesseract`), segments multiple tables per page, clusters X-columns for bordered and borderless reordered tables, merges multiline analyte labels (e.g., `Glycated\nHemoglobin (HbA1c)`), and links every extracted observation to page & bounding-box provenance.
- **Medical Column-Role Intelligence (`cell_classifier.py`):** Combines deterministic clinical header/content scoring with a compact supervised multinomial logistic regression classifier trained on disjoint synthetic lab table layouts (exported to pure-JSON weights `models/column_role_model.json` for zero-dependency runtime inference).
- **Pretrained Visual Document Adapters (`docling_engine.py`, `paddle_engine.py`):** Evaluates and supports IBM Docling + TableFormer (accurate mode) and IBM Granite-Docling 258M (Apple Silicon MLX / Hugging Face).
- **Critical Value Validation (`validation.py`):** Preserves exact decimals, negative signs, `<` / `>` / `<=` / `>=` operators, scientific notation (`2.45E5`, `1.39e2`, `6.8e1`), units, reference ranges, flags, dates, and strict clinical separation (`blood_urea` vs `bun`), while flagging disagreements or missing values for review.

See [INTEGRATION.md](INTEGRATION.md) and [FINAL_HANDOVER.md](FINAL_HANDOVER.md) for benchmarks and backend integration.
