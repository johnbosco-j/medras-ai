"""MEDRAS Vision — Table-aware medical document understanding engine."""
from __future__ import annotations

from medras_vision.capabilities import get_vision_capabilities
from medras_vision.pipeline import read_document, read_document_bytes
from medras_vision.schema import (
    BoundingBox,
    ExtractedTable,
    TableCell,
    TableRow,
    VisionDocumentResult,
    VisionObservation,
    VisionPage,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "BoundingBox",
    "ExtractedTable",
    "TableCell",
    "TableRow",
    "VisionDocumentResult",
    "VisionObservation",
    "VisionPage",
    "get_vision_capabilities",
    "read_document",
    "read_document_bytes",
]
