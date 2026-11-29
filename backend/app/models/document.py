"""Medical document, page, and source-span models."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    patient_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True
    )
    original_filename: Mapped[str] = mapped_column(String(255))
    safe_filename: Mapped[str] = mapped_column(String(255))
    mime_type: Mapped[str] = mapped_column(String(64))
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    sha256_hash: Mapped[str] = mapped_column(String(64), index=True)
    file_path: Mapped[str] = mapped_column(String(512))
    document_type: Mapped[str] = mapped_column(String(64), default="unknown")
    title: Mapped[str] = mapped_column(String(255), default="Uploaded Medical Document")
    facility: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    document_date: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    page_count: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(32), default="processing")
    processing_stage: Mapped[str] = mapped_column(String(32), default="UPLOADED")
    index_status: Mapped[str] = mapped_column(String(32), default="pending")
    extraction_version: Mapped[str] = mapped_column(String(32), default="2.0")
    overall_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    low_confidence_fields_json: Mapped[str] = mapped_column(Text, default="[]")
    quality_flags_json: Mapped[str] = mapped_column(Text, default="[]")
    quality_suggestions_json: Mapped[str] = mapped_column(Text, default="[]")
    injection_detected: Mapped[bool] = mapped_column(Boolean, default=False)
    injection_flags_json: Mapped[str] = mapped_column(Text, default="[]")
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class DocumentPage(Base):
    __tablename__ = "document_pages"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    document_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    patient_id: Mapped[str] = mapped_column(String(64), index=True)
    page_number: Mapped[int] = mapped_column(Integer)
    raw_text: Mapped[str] = mapped_column(Text, default="")
    ocr_engine: Mapped[str] = mapped_column(String(64), default="pdfplumber")
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    preview_image_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    width: Mapped[int] = mapped_column(Integer, default=0)
    height: Mapped[int] = mapped_column(Integer, default=0)
    has_embedded_text: Mapped[bool] = mapped_column(Boolean, default=False)
    has_images: Mapped[bool] = mapped_column(Boolean, default=False)
    is_mixed_page: Mapped[bool] = mapped_column(Boolean, default=False)
    ocr_details_json: Mapped[str] = mapped_column(Text, default="{}")


class DocumentSpan(Base):
    __tablename__ = "document_spans"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    document_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    patient_id: Mapped[str] = mapped_column(String(64), index=True)
    page_number: Mapped[int] = mapped_column(Integer)
    span_type: Mapped[str] = mapped_column(String(64), default="chunk")
    text: Mapped[str] = mapped_column(Text)
    char_start: Mapped[int] = mapped_column(Integer, default=0)
    char_end: Mapped[int] = mapped_column(Integer, default=0)
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    bbox_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    observation_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
