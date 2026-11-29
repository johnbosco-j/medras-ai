"""
High-level MEDRAS Vision pipeline combining engine selection, cross-engine critical
validation, and backend-ready serialization.
"""
from __future__ import annotations

import tempfile
from pathlib import Path
from time import perf_counter
from typing import Any, Dict, List, Optional

from medras_vision.engines.docling_engine import DoclingTableFormerEngine, GraniteDoclingEngine
from medras_vision.engines.paddle_engine import PaddleStructureEngine
from medras_vision.engines.spatial_table import SpatialTableVisionEngine
from medras_vision.schema import VisionDocumentResult, VisionObservation


def _cross_check_observations(
    primary: VisionDocumentResult,
    secondary: VisionDocumentResult,
) -> List[Dict[str, Any]]:
    """
    Cross-check critical numeric/qualitative values between two independent engines.
    If engines disagree on a cell's value or unit, flag that specific observation
    for human review rather than guessing!
    """
    disagreements: List[Dict[str, Any]] = []
    sec_index: Dict[tuple, VisionObservation] = {
        (o.page_number, o.canonical_metric): o for o in secondary.observations
    }
    for obs in primary.observations:
        other = sec_index.get((obs.page_number, obs.canonical_metric))
        if other is None:
            continue
        val_disagree = (
            obs.value_numeric is not None
            and other.value_numeric is not None
            and abs(obs.value_numeric - other.value_numeric) > max(1e-5, abs(obs.value_numeric) * 1e-4)
        )
        unit_disagree = (
            obs.normalized_unit is not None
            and other.normalized_unit is not None
            and obs.normalized_unit.lower() != other.normalized_unit.lower()
        )
        if val_disagree or unit_disagree:
            obs.needs_review = True
            obs.verification_state = "disagreed"
            obs.review_reasons.append(
                f"engine_disagreement:{secondary.engine_used}={other.exact_raw_result} {other.original_unit or ''}".strip()
            )
            primary.status = "needs_review"
            primary.processing_stage = "PARTIAL"
            disagreements.append(
                {
                    "page": obs.page_number,
                    "metric": obs.canonical_metric,
                    "primary_engine": primary.engine_used,
                    "primary_value": obs.exact_raw_result,
                    "secondary_engine": secondary.engine_used,
                    "secondary_value": other.exact_raw_result,
                }
            )
    return disagreements


def read_document(
    file_path: Path | str,
    mime_type: str = "application/pdf",
    *,
    document_id: str = "doc-vision",
    patient_id: Optional[str] = None,
    engine: str = "auto",
    cross_check_engine: Optional[str] = None,
) -> VisionDocumentResult:
    """
    Parse a medical PDF or image into structured tables, observations, and provenance.

    Engines:
      - 'auto': uses `medras_spatial_table` (zero massive download, deterministic + supervised column roles),
                optionally cross-checking with Docling if explicitly requested.
      - 'spatial_table': SpatialTableVisionEngine (native PDF coords + multi-pass OCR coords).
      - 'docling': DoclingTableFormerEngine (TableFormer accurate mode).
      - 'granite_docling': GraniteDoclingEngine (258M VLM via MLX on Apple Silicon or HF).
      - 'paddle': PaddleStructureEngine.
    """
    path = Path(file_path)
    started = perf_counter()

    def _resolve(name: str):
        if name in ("auto", "spatial_table"):
            return SpatialTableVisionEngine(use_supervised_roles=True)
        if name == "docling":
            eng = DoclingTableFormerEngine()
            if not eng.is_available():
                raise RuntimeError("Docling is not installed. Install medras-vision[docling].")
            return eng
        if name == "granite_docling":
            eng = GraniteDoclingEngine()
            if not eng.is_available():
                raise RuntimeError("Granite-Docling runtime (mlx_vlm or transformers+torch) is not installed.")
            return eng
        if name == "paddle":
            eng = PaddleStructureEngine()
            if not eng.is_available():
                raise RuntimeError("PaddleOCR is not installed.")
            return eng
        raise ValueError(f"Unknown MEDRAS Vision engine '{name}'")

    primary_eng = _resolve(engine)
    result = primary_eng.read_document(path, mime_type, document_id=document_id, patient_id=patient_id)

    if cross_check_engine:
        try:
            sec_eng = _resolve(cross_check_engine)
            if sec_eng.is_available():
                sec_res = sec_eng.read_document(path, mime_type, document_id=document_id, patient_id=patient_id)
                result.cross_check_disagreements = _cross_check_observations(result, sec_res)
        except Exception as exc:
            result.low_confidence_fields.append(f"cross_check_skipped:{type(exc).__name__}")

    result.latency_ms = round((perf_counter() - started) * 1000.0, 2)
    return result


def read_document_bytes(
    payload: bytes,
    filename: str,
    mime_type: str,
    *,
    document_id: str = "doc-vision",
    patient_id: Optional[str] = None,
    engine: str = "auto",
    cross_check_engine: Optional[str] = None,
) -> VisionDocumentResult:
    suffix = Path(filename or "doc.pdf").suffix or (".pdf" if mime_type == "application/pdf" else ".png")
    with tempfile.NamedTemporaryFile(suffix=suffix) as tmp:
        tmp.write(payload)
        tmp.flush()
        return read_document(
            Path(tmp.name),
            mime_type=mime_type,
            document_id=document_id,
            patient_id=patient_id,
            engine=engine,
            cross_check_engine=cross_check_engine,
        )
