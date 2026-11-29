"""Abstract engine interface for MEDRAS Vision document readers."""
from __future__ import annotations

from pathlib import Path
from typing import Protocol

from medras_vision.schema import VisionDocumentResult


class DocumentVisionEngine(Protocol):
    name: str
    model_version: str

    def is_available(self) -> bool: ...

    def read_document(
        self,
        file_path: Path,
        mime_type: str,
        *,
        document_id: str,
        patient_id: str | None = None,
    ) -> VisionDocumentResult: ...
