# MEDRAS Vision — Final Handover Report

This historical benchmark used the initial rasterizer. The release uses PDFium and has separate FastAPI results in [the release report](../docs/TEST_REPORT.md).

**Package:** `medras-vision` (`0.1.0`) under `medras-app/vision_engine/`  
**Primary Selected Engine:** `medras_spatial_table` (2D Spatial Coordinate Grid Reconstruction + Multiline Analyte Merging + Supervised Column-Role Classifier)  
**Optional Cross-Check / Pretrained Visual Engines:** IBM Docling + TableFormer (`accurate` mode, `docling==2.154.0`) and IBM Granite-Docling 258M MLX (`ibm-granite/granite-docling-258M-mlx`, Apple Silicon dev only)

---

## 1. Corpus Benchmark Comparison (`assurance/vision_fixtures.py`)

Evaluated on Copilot's independent 4-fixture / 24-field table-reading corpus (evaluation only; **never** used in training). Saved machine-readable output: [`benchmarks/results/corpus_benchmark.json`](benchmarks/results/corpus_benchmark.json).

| Engine | Complete Fields | Complete Acc. | Exact Value Acc. | Unit Acc. | Date / Page Acc. | Ref Range Acc. | Flag Acc. | Missing | Wrong Values | Range Subst. | Unexpected | Latency (ms) | Peak RSS (MB) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Legacy Baseline (recorded in `assurance/reports/table-reading/latest.json`) | 7 / 24 | 29.17% | 62.50% | 33.33% | — | — | — | 9 | — | — | 3 | — | — |
| `docling_tableformer_accurate` (`docling==2.154.0`) | 9 / 24 | 37.50% | 37.50% | 37.50% | 37.50% | 37.50% | 37.50% | 15 | 0 | 0 | 0 | 29,918.3 | 2,676.2 |
| `granite_docling_258m_mlx` (`ibm-granite/granite-docling-258M-mlx`) | 13 / 24 | 54.17% | 79.17% | 54.17% | 79.17% | 79.17% | 75.00% | 5 | 0 | 0 | 0 | 121,525.6 | 2,676.2 |
| `spatial_table_deterministic` | **24 / 24** | **100.00%** | **100.00%** | **100.00%** | **100.00%** | **100.00%** | **100.00%** | **0** | **0** | **0** | **0** | **2,272.0** | **276.7** |
| **`spatial_table_supervised` (Selected Primary)** | **24 / 24** | **100.00%** | **100.00%** | **100.00%** | **100.00%** | **100.00%** | **100.00%** | **0** | **0** | **0** | **0** | **2,295.7** | **276.7** |

### Per-Fixture Breakdown (`complete / expected`, latency in ms)

| Fixture | `spatial_table_supervised` | `docling_tableformer_accurate` | `granite_docling_258m_mlx` |
| --- | --- | --- | --- |
| `renal_history` (2 pages, 4 tables, multiline HbA1c, `2.45E5` / `2.61E5`, colliding `BUN \| NORMAL`) | **12 / 12** (`13.5 ms`) | 6 / 12 (`16,147.0 ms`) | 6 / 12 (`102,331.9 ms`) |
| `borderless_reordered` (reordered cols, `1.39e2`, `6.8e1`, Blood Urea vs BUN) | **4 / 4** (`5.5 ms`) | 0 / 4 (`701.7 ms`) | 4 / 4 (`5,222.2 ms`) |
| `scanned_multipage` (2 scanned JPEG-in-PDF pages, multiline HbA1c, colliding header) | **5 / 5** (`1,670.2 ms`) | 0 / 5 (`8,249.3 ms`) | 0 / 5 (`8,652.6 ms`) |
| `photographed_table` (skewed rotated mobile JPEG photo, low-contrast) | **3 / 3** (`606.0 ms`) | 3 / 3 (`4,819.9 ms`) | 3 / 3 (`5,317.5 ms`) |

### Key Selection Findings
1. **Why `spatial_table_supervised` is the primary engine (`engine="auto"`):**
   - Achieves **24/24 (100%)** complete observations with **0 missing**, **0 wrong values**, **0 reference-range substitutions**, and **0 unexpected observations** at **2.30s total** and **276.7 MB peak RSS** with **0 MB mandatory model weight downloads** (keyless Docker startup ready).
   - Handles digital PDF native coordinates (`PyMuPDF`), reordered/borderless columns, horizontally colliding column cells (`Reference interval` vs `Unit`, `Blood Urea Nitrogen (BUN)` vs `NORMAL`), multiline wrapped analytes (`Glycated` + `Hemoglobin (HbA1c)`), rotated mobile captures (via token-pair skew slope compensation `dy/dx`), and clean multi-pass grayscale OCR (`tesseract 5.5.5 --oem 1 --psm 6` / `4`, autocontrast applied only when contrast dynamic range `< 140`).
2. **Pretrained Engines Evaluation & Hardware/Docker Constraints:**
   - **IBM Docling + TableFormer (`docling==2.154.0`, MIT):** Missed borderless reordered tables (`0/4`) and scanned low-DPI raster tables (`0/5`), used **2.68 GB RSS**, took **29.9 s**, and requires ~550 MB weight downloads plus Python `>=3.10`. Useful as an explicit optional secondary verifier (`cross_check_engine="docling"`), not as the mandatory default.
   - **IBM Granite-Docling 258M MLX (`ibm-granite/granite-docling-258M-mlx`, Apache-2.0):** Runs only on Apple Silicon macOS with Metal GPU access (`mlx-vlm==0.8.1`), cannot run in Linux CPU Docker (`docker_ready: false`), requires ~520 MB weights and ~121.5 s across 6 pages, and merged `Result`/`Unit` cells on `renal_history` page 1.
   - **PaddleOCR PP-StructureV3 (`paddlepaddle` / `paddleocr`):** Unavailable (`paddleocr_pp_structure.available: false`) in this runtime environment and excluded from mandatory Docker image footprint; stub adapter (`medras_vision/engines/paddle_engine.py`) reports unavailability truthfully.

---

## 2. Specialized Column-Role & Critical Value Intelligence

- **Supervised Model (`medras_vision/models/column_role_model.json`):** Compact multinomial logistic regression (`scikit-learn==1.9.1`, exported as pure-NumPy inference weights with zero `sklearn` runtime dependency) over 7 clinical column roles (`analyte`, `comments`, `flag`, `methodology`, `reference_range`, `result`, `unit`) combining header token hints, regex cell statistics, numeric/range ratios, unit suffix match ratio, and normalized `X`-position.
- **Disjoint Training / Validation:** Trained via `python -m medras_vision.training.train_column_role` strictly on synthetic generated tables whose layout templates are disjoint from `assurance/vision_fixtures.py`:
  - Disjoint synthetic validation accuracy (supervised): **1.0000** (`100.0%`)
  - Disjoint synthetic validation accuracy (deterministic baseline): **0.9988** (`99.88%`)
  - End-to-end corpus score matched **24/24** cleanly for both deterministic and supervised role assignment.
- **Clinical Validation Rules (`medras_vision/terminology.py`, `medras_vision/validation.py`):**
  - Strictly preserves `Blood Urea` (`blood_urea`) vs `Blood Urea Nitrogen (BUN)` (`bun`) without collapsing them.
  - Preserves scientific notation (`2.45E5`, `1.39e2`, `6.8e1`) and inequality operators (`<`, `>`, `<=`, `>=`).
  - Preserves unknown laboratory tests via `slugify_metric()` rather than discarding unmapped tests.

---

## 3. Verified Package Versions & Dependencies

Verified in `medras-app/vision_engine/.venv` (Python `3.11.18`, macOS `arm64`, Tesseract `5.5.5` / `leptonica-1.87.0`):

- Core (`medras-app/vision_engine/pyproject.toml`, Python `>=3.9`):
  - `PyMuPDF==1.26.7` (`>=1.24.0,<1.27.0`, AGPL-3.0 / commercial notice — preserves native digital PDF word coordinates)
  - `pdfplumber==0.11.9` (`>=0.11.4,<0.12.0`, MIT)
  - `Pillow==11.3.0` (`>=10.4.0,<12.0.0`, HPND)
  - `numpy` (`>=1.26.0,<3.0.0`, BSD-3-Clause)
  - `pytesseract==0.3.13` (`>=0.3.13,<0.4.0`, Apache-2.0) + `tesseract 5.5.5` (`eng`)
  - `python-dateutil` (`>=2.9.0,<3.0.0`, Apache-2.0)
- Optional Extras tested:
  - `[docling]`: `docling==2.154.0` (MIT), `torch==2.15.0`
  - `[mlx]`: `mlx-vlm==0.8.1` (MIT, Darwin `arm64` dev only), `transformers==5.24.1`
  - `[training]`: `scikit-learn==1.9.1` (BSD-3-Clause; training-time only)
  - `[dev]`: `pytest==9.2.0`

---

## 4. Backend Integration Commands (For Agent 1 / `backend/`)

### Install in `backend/Dockerfile` (Keyless Linux CPU Docker)
Copy `vision_engine/` into the backend image (ensure `tesseract-ocr` is installed, which `backend/Dockerfile` already installs) and install the lightweight core package with zero weight downloads:

```dockerfile
COPY vision_engine /app/vision_engine
RUN pip install --no-cache-dir /app/vision_engine
```

### Python Integration in Backend Document Pipeline

```python
from pathlib import Path
from medras_vision import get_vision_capabilities, read_document

# Runtime status probe (used by /providers/status)
capabilities = get_vision_capabilities()

# In-process table-first document understanding (no separate server needed)
result = read_document(
    Path(stored_file_path),
    mime_type=mime_type,          # "application/pdf" or "image/jpeg" / "image/png"
    document_id=document_id,
    patient_id=patient_id,
    engine="auto",                # "medras_spatial_table" (24/24 verified)
    cross_check_engine=None,      # Optional "docling" if [docling] extra is installed
)

# Convert each VisionObservation into backend SQL Observation row kwargs
for obs in result.observations:
    row_dict = obs.to_backend_observation()
```

### Verification Commands Executed

```sh
export PATH="/opt/homebrew/bin:$PATH"
cd medras-app/vision_engine

# 1. Unit & corpus evaluation test suite
.venv/bin/pytest -v
# -> 6 passed in 3.20s (test_vision_engine.py: 5 passed, test_corpus_eval.py: 1 passed)

# 2. Full 4-engine benchmark on Copilot corpus
.venv/bin/python benchmarks/benchmark_corpus.py --with-granite
# -> spatial_table_supervised: 24/24 (2.30s, 276.7 MB RSS)
# -> docling_tableformer_accurate: 9/24 (29.92s, 2676.2 MB RSS)
# -> granite_docling_258m_mlx: 13/24 (121.53s, 2676.2 MB RSS)

# 3. End-to-end CLI inference example
.venv/bin/python scripts/demo_vision.py <path-to-report.pdf> auto
```
