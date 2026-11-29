"""Stable intermediate document schema for MEDRAS Vision."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Literal, Optional

VerificationState = Literal["unverified", "needs_review", "verified", "corrected", "disagreed"]
ColumnRole = Literal[
    "analyte",
    "result",
    "unit",
    "reference_range",
    "flag",
    "methodology",
    "comments",
    "date",
    "specimen",
    "unknown",
]


@dataclass(frozen=True)
class BoundingBox:
    """Normalized page coordinates in [0.0, 1.0] (top-left origin)."""

    x0: float
    y0: float
    x1: float
    y1: float

    def to_dict(self) -> Dict[str, float]:
        return {
            "x0": round(float(self.x0), 4),
            "y0": round(float(self.y0), 4),
            "x1": round(float(self.x1), 4),
            "y1": round(float(self.y1), 4),
        }

    @classmethod
    def merge(cls, boxes: List["BoundingBox"]) -> Optional["BoundingBox"]:
        if not boxes:
            return None
        return cls(
            x0=min(b.x0 for b in boxes),
            y0=min(b.y0 for b in boxes),
            x1=max(b.x1 for b in boxes),
            y1=max(b.y1 for b in boxes),
        )


@dataclass
class WordToken:
    text: str
    bbox: BoundingBox
    confidence: float = 1.0


@dataclass
class TableCell:
    row_index: int
    col_index: int
    text: str
    bbox: Optional[BoundingBox] = None
    confidence: float = 1.0
    role: ColumnRole = "unknown"
    role_confidence: float = 0.0
    row_span: int = 1
    col_span: int = 1


@dataclass
class TableRow:
    row_index: int
    cells: List[TableCell]
    is_header: bool = False
    bbox: Optional[BoundingBox] = None


@dataclass
class ExtractedTable:
    table_id: str
    page_number: int
    bordered: bool
    headers: List[str]
    column_roles: Dict[int, ColumnRole]
    column_role_scores: Dict[int, float]
    rows: List[TableRow]
    bbox: Optional[BoundingBox] = None
    engine: str = "spatial_table"
    model_version: str = "0.1.0"


@dataclass
class VisionObservation:
    """Stable intermediate medical observation preserving full table & visual provenance."""

    patient_id: Optional[str]
    document_id: str
    page_number: int
    table_id: Optional[str]
    row_index: Optional[int]
    column_identifiers: Dict[str, Any]
    original_analyte_name: str
    canonical_metric: str
    exact_raw_result: str
    value_numeric: Optional[float]
    qualitative_value: Optional[str]
    operator_symbol: Optional[str]
    original_unit: Optional[str]
    normalized_unit: Optional[str]
    recorded_reference_range: Optional[str]
    original_flag: Optional[str]
    status_flag: str
    collection_date: Optional[str]
    report_date: Optional[str]
    source_excerpt: str
    bbox: Optional[BoundingBox]
    extraction_engine: str
    model_version: str
    confidence: float
    verification_state: VerificationState
    needs_review: bool
    review_reasons: List[str] = field(default_factory=list)

    def to_backend_observation(self) -> Dict[str, Any]:
        """Map directly to MEDRAS backend Observation schema fields."""
        return {
            "page_number": self.page_number,
            "metric_name": self.original_analyte_name[:120],
            "canonical_metric": self.canonical_metric,
            "value_numeric": self.value_numeric,
            "value_text": self.exact_raw_result[:120],
            "unit": self.original_unit[:64] if self.original_unit else None,
            "normalized_unit": self.normalized_unit[:64] if self.normalized_unit else None,
            "qualitative_value": self.qualitative_value,
            "operator_symbol": self.operator_symbol,
            "reference_range": self.recorded_reference_range[:120] if self.recorded_reference_range else None,
            "status_flag": self.status_flag,
            "observed_date": self.report_date or self.collection_date,
            "report_date": self.report_date,
            "confidence": round(float(self.confidence), 3),
            "needs_review": self.needs_review,
            "extraction_engine": self.extraction_engine,
            "verification_status": self.verification_state,
            "bbox_json": self.bbox.to_dict() if self.bbox else None,
            "source_snippet": self.source_excerpt[:240],
            "table_id": self.table_id,
            "row_index": self.row_index,
            "column_identifiers": self.column_identifiers,
            "review_reasons": list(self.review_reasons),
        }


@dataclass
class VisionPage:
    page_number: int
    width: int
    height: int
    has_embedded_text: bool
    has_images: bool
    is_mixed_page: bool
    engine: str
    model_version: str
    confidence: float
    raw_text: str
    report_date: Optional[str] = None
    collection_date: Optional[str] = None
    specimen: Optional[str] = None
    tables: List[ExtractedTable] = field(default_factory=list)
    observations: List[VisionObservation] = field(default_factory=list)
    doctags: Optional[str] = None
    html_tables: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


@dataclass
class VisionDocumentResult:
    document_id: str
    patient_id: Optional[str]
    document_type: str
    title: str
    facility: Optional[str]
    report_date: Optional[str]
    collection_date: Optional[str]
    page_count: int
    overall_confidence: float
    status: str  # ready | needs_review
    processing_stage: str  # READY | PARTIAL | REVIEW_REQUIRED | FAILED
    engine_used: str
    model_version: str
    extraction_version: str
    pages: List[VisionPage] = field(default_factory=list)
    observations: List[VisionObservation] = field(default_factory=list)
    low_confidence_fields: List[str] = field(default_factory=list)
    cross_check_disagreements: List[Dict[str, Any]] = field(default_factory=list)
    latency_ms: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
