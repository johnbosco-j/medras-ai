"""Clinical observations, medication instructions, and bill line items."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Observation(Base):
    __tablename__ = "observations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    patient_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True
    )
    document_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    page_number: Mapped[int] = mapped_column(Integer, default=1)
    metric_name: Mapped[str] = mapped_column(String(128))
    canonical_metric: Mapped[str] = mapped_column(String(128), index=True)
    value_numeric: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    value_text: Mapped[str] = mapped_column(String(128))
    unit: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    reference_range: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    status_flag: Mapped[str] = mapped_column(String(32), default="unknown")
    observed_date: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    report_date: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    normalized_unit: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    qualitative_value: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    operator_symbol: Mapped[Optional[str]] = mapped_column(String(8), nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.8)
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False)
    extraction_engine: Mapped[str] = mapped_column(String(64), default="hybrid")
    verification_status: Mapped[str] = mapped_column(String(32), default="unverified")
    extraction_run_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    bbox_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source_snippet: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class MedicationInstruction(Base):
    __tablename__ = "medication_instructions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    patient_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True
    )
    document_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    page_number: Mapped[int] = mapped_column(Integer, default=1)
    medication_name: Mapped[str] = mapped_column(String(128), index=True)
    strength: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    dosage_instruction: Mapped[str] = mapped_column(Text)
    timing_rule: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    frequency: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    prescribed_date: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.8)
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False)
    conflict_with_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    source_snippet: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class BillLineItem(Base):
    __tablename__ = "bill_line_items"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    patient_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True
    )
    document_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    page_number: Mapped[int] = mapped_column(Integer, default=1)
    description: Mapped[str] = mapped_column(String(255))
    quantity: Mapped[float] = mapped_column(Float, default=1.0)
    unit_price: Mapped[float] = mapped_column(Float, default=0.0)
    line_total: Mapped[float] = mapped_column(Float, default=0.0)
    stated_document_total: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    is_duplicate_candidate: Mapped[bool] = mapped_column(Boolean, default=False)
    arithmetic_mismatch: Mapped[bool] = mapped_column(Boolean, default=False)
    source_snippet: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
