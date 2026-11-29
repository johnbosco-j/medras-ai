"""
Spoken teach-back verification service.
Integrates Codex `medras_intelligence.teachback.verify_teachback` when available,
with full DB attempt persistence and voice-normalized speakable explanation.
"""
from __future__ import annotations

import json
import re
import uuid
from typing import List, Optional

from medras_intelligence.conversation import render_teachback
from medras_intelligence.evidence import SourceRef
from medras_intelligence.teachback import ExpectedInstruction
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.care_task import TeachBackAttempt
from app.models.document import Document
from app.models.observation import MedicationInstruction
from app.schemas.common import CitationOut, TeachBackRequest, TeachBackResponse
from app.services.speech.voice_normalizer import prepare_speakable_text

TIMING_SYNONYMS = {
    "before_breakfast": [
        "before breakfast", "empty stomach", "prior to breakfast",
        "சாப்பாட்டுக்கு முன்", "காலை உணவுக்கு முன்", "saapadu munnadi", "tiffin munnadi",
    ],
    "after_breakfast": [
        "after breakfast", "after morning meal", "post breakfast",
        "சாப்பாட்டுக்குப் பின்", "காலை உணவுக்குப் பின்", "saapadu pinnadi", "tiffin pinnadi",
    ],
    "before_food": [
        "before food", "before meal", "before eating", "before dinner", "before lunch", "munnadi", "உணவுக்கு முன்",
    ],
    "after_food": [
        "after food", "after meal", "after eating", "after dinner", "after lunch", "pinnadi", "உணவுக்குப் பின்",
    ],
    "at_bedtime": [
        "bedtime", "before sleep", "at night", "night", "இரவு", "raat",
    ],
}

def _detect_timing_concepts(text: str) -> List[str]:
    low = (text or "").lower()
    return [concept for concept, phrases in TIMING_SYNONYMS.items() if any(p in low for p in phrases)]


async def evaluate_teachback(
    db: AsyncSession,
    patient_id: str,
    req: TeachBackRequest,
) -> TeachBackResponse:
    med: Optional[MedicationInstruction] = None
    if req.instruction_id:
        res = await db.execute(
            select(MedicationInstruction).where(
                MedicationInstruction.id == req.instruction_id,
                MedicationInstruction.patient_id == patient_id,
            )
        )
        med = res.scalar_one_or_none()
    elif req.medication_name:
        res = await db.execute(
            select(MedicationInstruction).where(
                MedicationInstruction.patient_id == patient_id,
                MedicationInstruction.medication_name.ilike(f"%{req.medication_name.strip()}%"),
            )
        )
        med = res.scalars().first()
    else:
        res = await db.execute(
            select(MedicationInstruction).where(MedicationInstruction.patient_id == patient_id)
        )
        med = res.scalars().first()

    if med is None:
        msg = "Please upload your prescription first or check directly with your pharmacist or doctor."
        speak_msg, _ = prepare_speakable_text(msg, req.language)
        return TeachBackResponse(
            status="unclear",
            expected_instruction="No medication instruction found in uploaded records for this profile.",
            patient_restatement=req.spoken_transcript,
            mismatches=["No documented instruction matched."],
            explanation=msg,
            speakable_explanation=speak_msg,
            next_prompt="Upload a prescription or name the medicine from your report.",
            requires_professional_review=True,
            citations=[],
        )

    doc_res = await db.execute(select(Document).where(Document.id == med.document_id))
    doc = doc_res.scalar_one_or_none()
    doc_title = doc.title if doc else "Uploaded Prescription"
    citation = CitationOut(
        document_id=med.document_id,
        document_title=doc_title,
        page=med.page_number,
        snippet=med.source_snippet or med.dosage_instruction,
        confidence=med.confidence,
    )

    expected_text = (
        f"{med.medication_name}"
        + (f" {med.strength}" if med.strength else "")
        + f": {med.dosage_instruction}"
    )
    expected_timings = _detect_timing_concepts(med.dosage_instruction + " " + (med.timing_rule or ""))
    frequency = med.frequency.replace(" ", "_") if med.frequency else None
    if frequency not in {"once_daily", "twice_daily", "three_times_daily"}:
        frequency = None

    full_source = med.source_snippet or med.dosage_instruction
    instruction_source = med.dosage_instruction.strip()
    exact_instruction = instruction_source if instruction_source and instruction_source in full_source else full_source
    source_verified_in_text = exact_instruction == instruction_source
    dose_match = re.search(
        r"\b(?:\d+(?:\.\d+)?|one|two|three|half)\s+(?:mg|mcg|µg|g|ml|mL|tablets?|capsules?)\b",
        exact_instruction,
        re.IGNORECASE,
    )
    sdk_source = SourceRef(
        document_id=med.document_id,
        page=max(1, med.page_number),
        span_id=med.id,
        snippet=exact_instruction,
        patient_id=patient_id,
        document_title=doc_title,
        confidence=med.confidence,
    )
    sdk_instruction = ExpectedInstruction(
        source=sdk_source,
        confirmed=(
            req.instruction_confirmed
            and source_verified_in_text
            and not med.needs_review
            and not med.conflict_with_id
        ),
        dose=dose_match.group(0) if dose_match else None,
        timing=expected_timings[0] if len(expected_timings) == 1 else None,
        frequency=frequency,
    )
    transcript_for_sdk = re.sub(
        re.escape(med.medication_name),
        "",
        req.spoken_transcript,
        flags=re.IGNORECASE,
    )
    sdk_result = render_teachback(
        sdk_instruction,
        transcript_for_sdk,
        req.language,
        transcript_confidence=req.transcript_confidence,
        transcript_confirmed=req.transcript_confirmed,
    )
    sdk_status = sdk_result.assessment.status
    status_val = {
        "correct": "matched",
        "partially_correct": "partial",
        "incorrect": "mismatch",
        "ambiguous": "unclear",
        "professional_clarification_required": "professional_review",
    }[sdk_status]
    mismatches: List[str] = []
    for field in sdk_result.assessment.fields:
        label = field.field.replace("_", " ")
        if field.status == "mismatch":
            mismatches.append(
                f"{label.capitalize()} mismatch: you said '{', '.join(field.observed)}'; "
                f"the source lists '{field.source_text}'."
            )
        elif field.status == "missing":
            mismatches.append(f"The restatement did not clearly include {label}.")
        elif field.status == "ambiguous":
            mismatches.append(f"The restatement of {label} was ambiguous; please check the source.")
    if not mismatches and sdk_result.assessment.reason:
        reason_messages = {
            "source_instruction_not_verifiable": "The source instruction needs professional verification.",
            "transcript_requires_confirmation": "Review and confirm the transcript before checking it.",
            "related_instructions_require_review": "Conflicting instructions need professional review.",
            "negated_restatement": "A negated restatement needs clarification.",
            "unclear_or_additional_instruction": "The restatement contains unclear or additional details.",
            "no_verified_fields": "No instruction details could be verified.",
        }
        mismatches.append(
            reason_messages.get(
                sdk_result.assessment.reason,
                "The instruction could not be verified from the selected source.",
            )
        )
    requires_review = status_val in {"mismatch", "unclear", "professional_review"} or bool(
        med.conflict_with_id or med.needs_review
    )

    prev_q = await db.execute(
        select(TeachBackAttempt).where(
            TeachBackAttempt.patient_id == patient_id,
            TeachBackAttempt.instruction_id == med.id,
        )
    )
    if status_val in ("mismatch", "partial") and len(prev_q.scalars().all()) >= 1:
        requires_review = True

    is_ta = (req.language or "en").startswith("ta")
    if status_val == "matched":
        next_prompt = (
            "வேறு ஏதேனும் மருந்து வழிமுறையைச் சரிபார்க்க வேண்டுமா?"
            if is_ta
            else "Would you like to check another documented instruction or set a reminder?"
        )
    elif status_val in {"mismatch", "professional_review"}:
        next_prompt = (
            "இந்த வழிமுறையை மருத்துவர் அல்லது மருந்தாளரிடம் உறுதிப்படுத்துங்கள்."
            if is_ta
            else "Confirm this instruction with your doctor or pharmacist."
        )
    else:
        next_prompt = (
            "தயவுசெய்து முழு வழிமுறையையும் மீண்டும் சொல்லுங்கள்."
            if is_ta
            else "Please restate the full timing and dosage from your record."
        )
    explanation = sdk_result.presentation.display_answer
    speakable_expl = sdk_result.presentation.speakable_answer

    attempt = TeachBackAttempt(
        id=f"tb-{uuid.uuid4().hex[:10]}",
        patient_id=patient_id,
        instruction_id=med.id,
        spoken_transcript=req.spoken_transcript[:1000],
        language=req.language,
        status=status_val,
        mismatch_details_json=json.dumps(mismatches),
        explanation=explanation,
        requires_professional_review=requires_review,
    )
    db.add(attempt)
    await db.commit()

    return TeachBackResponse(
        status=status_val,
        instruction_id=med.id,
        medication_name=med.medication_name,
        expected_instruction=expected_text,
        patient_restatement=req.spoken_transcript,
        mismatches=mismatches,
        explanation=explanation,
        speakable_explanation=speakable_expl,
        next_prompt=next_prompt,
        requires_professional_review=requires_review,
        citations=[citation],
    )
