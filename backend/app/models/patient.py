"""Patient profile and caregiver consent models."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class PatientProfile(Base):
    __tablename__ = "patient_profiles"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    display_name: Mapped[str] = mapped_column(String(128))
    preferred_language: Mapped[str] = mapped_column(String(16), default="en")
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True)
    voice_consent_granted: Mapped[bool] = mapped_column(Boolean, default=False)
    blood_group: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    emergency_contact_name: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    emergency_contact_phone: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    allergies_json: Mapped[str] = mapped_column(Text, default="[]")
    conditions_json: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class ConsentGrant(Base):
    __tablename__ = "consent_grants"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    patient_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True
    )
    grantee_profile_id: Mapped[str] = mapped_column(String(64), index=True)
    grantee_role: Mapped[str] = mapped_column(String(32), default="caregiver")
    scope: Mapped[str] = mapped_column(String(64), default="read_docs")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
