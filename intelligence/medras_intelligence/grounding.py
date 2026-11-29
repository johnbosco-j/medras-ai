"""Grounded response construction. Only trusted data plumbing can supply evidence."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable, Optional, Sequence

from .evidence import Chunk, EvidenceFilters, RankedEvidence, SourceRef, in_scope, rank_evidence, safe_chunk, terms
from .extraction import Appointment, extract_appointment
from .nlp import IntentResult, classify_intent, extract_entities, matches, normalized

QuoteSelector = Callable[[str, tuple[str, ...]], Optional[int]]


@dataclass(frozen=True)
class GroundedAnswer:
    answer: str
    language: str
    intent: str
    grounded: bool
    citations: tuple[SourceRef, ...] = ()
    uncertainties: tuple[str, ...] = ()
    appointment: Appointment | None = None
    source_language_preserved: bool = True


MESSAGES = {
    "en": ("Your record says", "I couldn't verify an answer in your uploaded records.",
           "If this could be an emergency, seek immediate help from local emergency services.",
           "These records don't establish that conclusion. Please ask your clinician.",
           "The records need review before you rely on this information."),
    "ta": ("உங்கள் ஆவணத்தில் உள்ள தகவல்", "உங்கள் ஆவணங்களில் இதற்கான தகவலை உறுதிப்படுத்த முடியவில்லை.",
           "இது அவசர நிலையாக இருந்தால் உடனே உள்ளூர் அவசர சேவையை அணுகுங்கள்.",
           "இந்த ஆவணங்களிலிருந்து இதை உறுதிப்படுத்த முடியவில்லை. உங்கள் மருத்துவரிடம் கேளுங்கள்.",
           "இந்தத் தகவலைப் பயன்படுத்துவதற்கு முன் ஆவணங்களைச் சரிபார்க்க வேண்டும்."),
    "hi": ("आपके दस्तावेज़ में लिखा है", "आपके दस्तावेज़ों में जवाब की पुष्टि नहीं हो सकी।",
           "अगर यह आपात स्थिति हो सकती है, तो तुरंत स्थानीय आपात सेवा से मदद लें।",
           "इन दस्तावेज़ों से इसकी पुष्टि नहीं होती। अपने चिकित्सक से पूछें।",
           "इस जानकारी पर भरोसा करने से पहले दस्तावेज़ों की जाँच ज़रूरी है।"),
}
TARGET_KINDS = {
    "document_explanation": {"chunk", "observation", "lab_report", "discharge_summary"},
    "appointment_retrieval": {"appointment", "followup", "follow_up"},
    "care_task_creation": {"appointment", "followup", "follow_up"},
    "medication_retrieval": {"medication", "prescription", "medication_instruction"},
    "bill_explanation": {"bill", "bill_item", "bill_total"},
}
GENERIC = frozenset("""
report blood explain summary value recorded says read results details lab analyse analyze
விளக்கு முடிவு समझाओ दिखाओ
""".split())
ACTION_TERMS = frozenset("""
calendar add follow appointment scheduled date time reminder schedule set remind at up
காலெண்டர் தேதி நேரம் याद दिलाओ तारीख समय
""".split())


def _eligible(row: RankedEvidence, filters: EvidenceFilters) -> bool:
    confidence = row.chunk.source.confidence
    return safe_chunk(row.chunk) and confidence is not None and confidence >= max(0.75, filters.minimum_source_confidence)


def _abstain(result: IntentResult, reason: str, *, message: int = 1,
             citations: tuple[SourceRef, ...] = ()) -> GroundedAnswer:
    return GroundedAnswer(MESSAGES[result.language][message], result.language, result.intent, False,
                          citations, (reason,))


def _appointment_answer(intent: IntentResult, relevant: Sequence[RankedEvidence],
                        filters: EvidenceFilters) -> GroundedAnswer:
    parsed = [(row, extract_appointment(row.chunk.source)) for row in relevant]
    refs = tuple(row.chunk.source for row, _ in parsed if _eligible(row, filters))
    if not parsed:
        return _abstain(intent, "no_relevant_appointment_evidence")
    if (any(not _eligible(row, filters) or event.status != "resolved" for row, event in parsed)
            or len({(event.on, event.at, event.timezone) for _, event in parsed}) != 1):
        return _abstain(intent, "unresolved_or_conflicting_appointment", message=4, citations=refs)
    event = parsed[0][1]
    uncertainty = []
    if event.at is None:
        uncertainty.append("appointment_time_missing")
    elif event.timezone != "asia/kolkata":
        uncertainty.append("appointment_timezone_requires_confirmation")
    return GroundedAnswer(f"{MESSAGES[intent.language][0]}\n{event.source.snippet}", intent.language,
                          intent.intent, True, (event.source,), tuple(uncertainty), event)


def generate_grounded_answer(query: str, evidence: Sequence[Chunk], language: str | None = None, *,
                             filters: EvidenceFilters, selector: QuoteSelector | None = None) -> GroundedAnswer:
    intent = classify_intent(query, language)
    if intent.intent == "emergency_assistance":
        return _abstain(intent, "emergency_escalation", message=2)
    if intent.intent == "unsupported_clinical":
        return _abstain(intent, "clinical_conclusion_requires_review", message=3)
    allowed = TARGET_KINDS.get(intent.intent)
    if not allowed:
        return _abstain(intent, "intent_requires_another_workflow")

    appointment = intent.intent in {"appointment_retrieval", "care_task_creation"}
    medication = intent.intent == "medication_retrieval"
    candidates = [chunk for chunk in evidence if chunk.kind in allowed and in_scope(chunk, filters)]
    rows = rank_evidence(query, candidates, filters, limit=None)
    significant = set(terms(query, query=True)) - GENERIC - (ACTION_TERMS if appointment else set())
    # Every specific query term must be represented before returning a clinical quote.
    # This intentionally abstains for unfamiliar phrasing rather than using a topic-only match.
    relevant = [row for row in rows if significant.issubset(row.matched_terms)]
    if appointment:
        # Structured appointment rows with missing or unreadable dates still block a choice.
        # For a generic appointment query, no lexical content is needed to recognize this risk.
        if not significant:
            identities = {(r.chunk.source.document_id, r.chunk.source.span_id) for r in relevant}
            for c in candidates:
                if (c.source.document_id, c.source.span_id) not in identities:
                    relevant.append(RankedEvidence(c, 0.0, 0.0, (), False))
        return _appointment_answer(intent, relevant, filters)
    if medication:
        # Include all scoped medication instructions so OCR obscuring a drug name cannot hide a conflict.
        if len({c.source.snippet.strip() for c in candidates}) != 1 or any(
                not c.confirmed or not safe_chunk(c) or c.source.confidence is None
                or c.source.confidence < max(0.75, filters.minimum_source_confidence) for c in candidates):
            return _abstain(intent, "unconfirmed_or_conflicting_medication", message=4)

    usable = [row for row in relevant if row.sufficient and _eligible(row, filters)]
    if matches(normalized(query), r"latest|most recent|newest|சமீபத்திய|नवीनतम"):
        if not usable or any(row.chunk.recorded_on is None for row in relevant):
            return _abstain(intent, "record_dates_required")
        # Include low-confidence rows when deciding which documents are newest.
        latest = max(row.chunk.recorded_on for row in relevant)
        usable = [row for row in usable if row.chunk.recorded_on == latest]
    if not usable:
        return _abstain(intent, "insufficient_evidence")
    if intent.intent == "document_explanation":
        # General Q&A must not act as a second medication or appointment pathway.
        usable = [row for row in usable if not set(terms(row.chunk.source.snippet)) & {"medication", "appointment"}
                  and not any(entity.kind == "dose" for entity in extract_entities(row.chunk.source.snippet))
                  and not matches(normalized(row.chunk.source.snippet), r"take|stop taking|do not take|दवा लें|மாத்திரை எடு")]
    if not usable:
        return _abstain(intent, "use_the_specific_record_workflow")
    if len({row.chunk.source.document_id for row in usable}) > 1:
        return _abstain(intent, "multiple_matching_records_select_document")

    if intent.intent == "document_explanation" and significant:
        numeric_patterns = {
            tuple(re.findall(r"\d+(?:\.\d+)?", row.chunk.source.snippet))
            for row in usable
        }
        if len(numeric_patterns - {()}) > 1:
            return _abstain(intent, "multiple_matching_numeric_readings", message=4,
                            citations=tuple(row.chunk.source for row in usable[:8]))

    selected = 0
    # Enabling local inference only re-ranks accepted document quotes. The model never writes the answer.
    if selector and intent.intent == "document_explanation" and len(usable) > 1:
        try:
            index = selector(query, tuple(row.chunk.source.snippet for row in usable[:8]))
            if type(index) is int and 0 <= index < min(8, len(usable)):
                selected = index
        except (OSError, ValueError, RuntimeError):
            pass
    source = usable[selected].chunk.source
    return GroundedAnswer(f"{MESSAGES[intent.language][0]}\n{source.snippet}", intent.language,
                          intent.intent, True, (source,))
