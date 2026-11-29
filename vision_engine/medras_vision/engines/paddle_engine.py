"""Optional PaddleOCR PP-StructureV3 document reader adapter."""
from __future__ import annotations

import importlib.util
from pathlib import Path

from medras_vision.schema import VisionDocumentResult


class PaddleStructureEngine:
    name = "paddleocr_pp_structure"
    model_version = "pp-structure-v3"

    def is_available(self) -> bool:
        return importlib.util.find_spec("paddleocr") is not None

    def read_document(
        self,
        file_path: Path,
        mime_type: str,
        *,
        document_id: str,
        patient_id: str | None = None,
    ) -> VisionDocumentResult:
        if not self.is_available():
            raise RuntimeError("PaddleOCR is not installed in this runtime.")
        raise NotImplementedError("PaddleOCR PP-Structure adapter requires paddleocr runtime.")
