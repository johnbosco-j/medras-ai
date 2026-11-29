"""Seed strictly synthetic profiles for demonstration and isolation testing."""
from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.patient import PatientProfile


async def seed_demo_profiles(db: AsyncSession) -> None:
    settings = get_settings()
    if not settings.DEMO_MODE:
        return

    synthetic_profiles = [
        PatientProfile(
            id="DEMO-001",
            display_name="Demo Patient (DEMO-001 · Synthetic)",
            preferred_language="ta",
            is_synthetic=True,
            voice_consent_granted=False,
            blood_group="O+",
            emergency_contact_name="Demo Caregiver (Synthetic)",
            emergency_contact_phone="+91-00000-00001",
            allergies_json=json.dumps(["Synthetic Sample Allergy: None Recorded"]),
            conditions_json=json.dumps(["Synthetic Demo Record Only"]),
        ),
        PatientProfile(
            id="DEMO-002",
            display_name="Demo Patient Two (DEMO-002 · Isolated Synthetic)",
            preferred_language="en",
            is_synthetic=True,
            voice_consent_granted=False,
            blood_group="B+",
            emergency_contact_name="Demo Secondary Contact (Synthetic)",
            emergency_contact_phone="+91-00000-00002",
            allergies_json=json.dumps([]),
            conditions_json=json.dumps(["Isolated Profile Fixture"]),
        ),
        PatientProfile(
            id="CAREGIVER-001",
            display_name="Demo Family Caregiver (Synthetic)",
            preferred_language="en",
            is_synthetic=True,
            voice_consent_granted=False,
            blood_group=None,
            allergies_json=json.dumps([]),
            conditions_json=json.dumps([]),
        ),
    ]

    for prof in synthetic_profiles:
        existing = (
            await db.execute(select(PatientProfile).where(PatientProfile.id == prof.id))
        ).scalar_one_or_none()
        if existing is None:
            db.add(prof)
    await db.commit()
