# MEDRAS AI — Model & Retrieval Card (`MEDRAS-LM` Staged Baseline)

## 1. Current Keyless Engine (Implemented in `medras-app`)
- **Retrieval:** Pure-Python BM25 lexical ranker over patient-scoped `DocumentSpan` chunks combined with deterministic SQL queries over extracted `Observation`, `MedicationInstruction`, `CareTask`, and `BillLineItem` tables (`backend/app/services/retrieval/rag.py`).
- **Extraction & Normalization:** Deterministic regex + canonical metric/unit mapping (`ingestor.py`) over `PyMuPDF`, `pdfplumber`, and `pytesseract` (`eng+tam`) outputs. Unknown or missing values remain explicitly marked (`needs_review=True`).
- **Safety & Language Classification:** Rule-based script/code-mix detector (`ta`, `ta-Latn`, `hi`, `hi-Latn`, `en`), regex PHI redactor, and healthcare scam/prompt-injection pattern matcher adapted from `Nijam.AI-main`.
- **Training Claim:** **No foundation model was trained from scratch or fine-tuned in this build.** All current inference is deterministic/lexical so startup remains 100% keyless, fast, and auditable.

## 2. Optional Future Local / Cloud Model Profile
- Environment configuration supports `LLM_PROVIDER` (`none`, `openai`, `google`, `local`) and `LOCAL_LLM_ENABLED` / `LOCAL_LLM_MODEL`.
- No model weights are bundled or downloaded during `docker compose up`.

## 3. Intended Use & Limitations
- Intended solely for experimental hackathon demonstration on synthetic records.
- Deterministic extractors expect structured or semi-structured text; handwritten or heavily degraded scans require Tesseract (`eng+tam`) and human review of low-confidence fields.
- Never used for autonomous clinical diagnosis, prescribing, or emergency dispatch.
