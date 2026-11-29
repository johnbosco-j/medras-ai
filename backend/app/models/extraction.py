"""ORM models for extraction provenance, user verification audit trail, and medical terminology."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ExtractionRun(Base):
    __tablename__ = "extraction_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    document_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    patient_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True
    )
    run_version: Mapped[str] = mapped_column(String(32), default="2.0")
    engine_summary: Mapped[str] = mapped_column(String(256), default="hybrid")
    status: Mapped[str] = mapped_column(String(32), default="READY")
    processing_stage: Mapped[str] = mapped_column(String(32), default="READY")
    pages_processed: Mapped[int] = mapped_column(Integer, default=0)
    observations_extracted: Mapped[int] = mapped_column(Integer, default=0)
    overall_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    notes_json: Mapped[str] = mapped_column(Text, default="{}")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class VerificationRecord(Base):
    __tablename__ = "verification_records"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    patient_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True
    )
    document_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    observation_id: Mapped[Optional[str]] = mapped_column(
        String(64), ForeignKey("observations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    entity_type: Mapped[str] = mapped_column(String(32), default="observation")
    entity_id: Mapped[str] = mapped_column(String(64), index=True)
    verified_by: Mapped[str] = mapped_column(String(64))
    action: Mapped[str] = mapped_column(String(32), default="verified")  # verified | corrected | flagged
    original_value_text: Mapped[str] = mapped_column(String(128), default="")
    verified_value_text: Mapped[str] = mapped_column(String(128), default="")
    original_unit: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    verified_unit: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    original_reference_range: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    verified_reference_range: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class MedicalTerminology(Base):
    __tablename__ = "medical_terminology"

    canonical_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    display_name: Mapped[str] = mapped_column(String(128))
    panel: Mapped[str] = mapped_column(String(64), index=True)
    synonyms_json: Mapped[str] = mapped_column(Text, default="[]")
    expected_units_json: Mapped[str] = mapped_column(Text, default="[]")
    distinct_from_json: Mapped[str] = mapped_column(Text, default="[]")
    tamil_label: Mapped[str] = mapped_column(String(256), default="")
    tanglish_aliases_json: Mapped[str] = mapped_column(Text, default="[]")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
