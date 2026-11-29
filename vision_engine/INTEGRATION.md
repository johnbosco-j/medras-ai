# MEDRAS Vision Integration Guide (`medras-vision`)

`medras-vision` is an independently installable, table-first medical document understanding package under `medras-app/vision_engine/`.

## Installation

### Standard / Keyless Docker Runtime (Linux CPU, Python 3.9–3.11+)
No massive model weights are downloaded on startup:
```sh
pip install --no-cache-dir /app/vision_engine
```

### Optional Pretrained Engines
- **IBM Docling + TableFormer (MIT, CPU-compatible, Python >=3.10):**
  `pip install "/app/vision_engine[docling]"`
- **Apple Silicon MLX Granite-Docling 258M (macOS arm64 dev only):**
  `pip install "/app/vision_engine[mlx]"`

## Backend Calling Contract

```python
from pathlib import Path
from medras_vision import get_vision_capabilities, read_document

# 1. Inspect runtime engine availability truthfully (for /providers/status)
caps = get_vision_capabilities()

# 2. Parse PDF or image into structured tables + validated observations
result = read_document(
    Path("/app/medras_data/uploads/report.pdf"),
    mime_type="application/pdf",
    document_id="doc-123",
    patient_id="PROF-001",
    engine="auto",             # or "spatial_table", "docling", "granite_docling"
    cross_check_engine=None,   # optional e.g. "docling" to flag cross-engine cell disagreements
)

# 3. Map directly to backend SQL Observation rows
backend_obs_dicts = [obs.to_backend_observation() for obs in result.observations]
```

## Key Integration Guarantees
1. **No Flattening Before Table Reconstruction:** Digital PDFs preserve native pdfplumber word coordinates; scanned PDFs/images preserve OCR bounding boxes; both pass through 2D column-interval clustering and multiline analyte merging before extraction.
2. **Backend Schema Compatibility:** `VisionObservation.to_backend_observation()` produces `page_number`, `metric_name`, `canonical_metric`, `value_numeric`, `value_text`, `unit`, `normalized_unit`, `qualitative_value`, `operator_symbol`, `reference_range`, `status_flag`, `observed_date`, `report_date`, `confidence`, `needs_review`, `extraction_engine`, `verification_status`, `bbox_json`, `source_snippet`, plus `table_id`, `row_index`, and `column_identifiers`.
3. **Critical Safety:** Reference ranges (`15 - 40`) are never substituted for measured results; `blood_urea` and `bun` remain strictly distinct; scientific notation (`2.45E5`, `1.39e2`, `6.8e1`) and `<`/`>` operators are preserved verbatim; unknown analytes are slugified and kept rather than dropped.
4. **Reprocessing Safety:** Backend `pipeline.reprocess_existing_document()` can invoke `read_document()` on the stored file while preserving existing `VerificationRecord` manual overrides.
