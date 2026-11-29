"""Care tasks, appointments, confirmations, and teach-back attempts."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class CareTask(Base):
    __tablename__ = "care_tasks"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    patient_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True
    )
    document_id: Mapped[Optional[str]] = mapped_column(
        String(64), ForeignKey("documents.id", ondelete="SET NULL"), nullable=True, index=True
    )
    page_number: Mapped[int] = mapped_column(Integer, default=1)
    task_type: Mapped[str] = mapped_column(String(64), default="appointment")
    title: Mapped[str] = mapped_column(String(255))
    generic_title: Mapped[str] = mapped_column(String(255), default="Scheduled Healthcare Follow-up")
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    scheduled_at: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    all_day: Mapped[bool] = mapped_column(Boolean, default=False)
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Kolkata")
    date_ambiguous: Mapped[bool] = mapped_column(Boolean, default=False)
    ambiguity_prompt: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="proposed")
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, unique=True)
    google_event_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    google_sync_status: Mapped[str] = mapped_column(String(32), default="not_requested")
    source_snippet: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class TeachBackAttempt(Base):
    __tablename__ = "teachback_attempts"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    patient_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True
    )
    instruction_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    spoken_transcript: Mapped[str] = mapped_column(Text)
    language: Mapped[str] = mapped_column(String(16), default="en")
    status: Mapped[str] = mapped_column(String(32), default="unclear")
    mismatch_details_json: Mapped[str] = mapped_column(Text, default="[]")
    explanation: Mapped[str] = mapped_column(Text, default="")
    requires_professional_review: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
