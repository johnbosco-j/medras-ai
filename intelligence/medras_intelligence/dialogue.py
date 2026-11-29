"""Scoped retrieval for colloquial and context-dependent queries."""
from __future__ import annotations

import re
from dataclasses import dataclass, replace
from datetime import date, timedelta
from typing import Literal, Sequence

from .conversation import response_locale
from .evidence import Chunk, EvidenceFilters, RankedEvidence, rank_evidence, terms
from .nlp import classify_intent, extract_entities, matches, normalized

Temporal = Literal["any", "latest", "earlier"]
STOP = frozenset("""
level value amount number reading result results lab blood idhu ithu adhu athu en how much s potrukku
konjam sollu sollunga sonna paaru paathunga kaatunga paakalaam
வந்து சொல்லுங்க காட்டுங்க காமிங்க சொல்றீங்களா எவ்வளவு இருந்துச்சு ரிப்போர்ட்ல
அளவு அதிகம் கம்மி ல உங்க எனது எந்த என்னோட இருக்குது இருக்கு
जरा कितना कितना था में का बताइए स्तर नतीजा दिखाइए
""".split())
ANALYTE_TERMS = frozenset({"creatinine", "hba1c", "hemoglobin", "glucose", "tsh",
                          "platelets", "potassium", "sodium", "cholesterol"})
LATEST = r"latest|most recent|newest|pudhu|ippo|புது|இப்போ|சமீபத்திய|सबसे नई|ताज़ा|ताजा"
EARLIER = (
    r"(?:and |what about |how about |show me |show )?(?:the )?(?:previous|earlier|prior|older)"
    r"(?: one| reading| result| value| report| record| test| test result)?|"
    r"before that|(?:adha |adhu )?(?:munnadi|munnaadi)(?: enna)?|"
    r"அதுக்கு முன்னாடி என்ன|அதுக்கு முன்னாடி|முந்தையது|முன்னாடி என்ன|"
    r"उससे पहले क्या|उससे पहले|पहले वाला|पिछली वाली"
)
SAME = r"that (?:one|result|reading|report)|this one|same one|அதே ரிப்போர்ட்|அது என்ன|adha sollunga|वही रिपोर्ट|उस रिपोर्ट में"
NEGATED_REQUEST = r"don't show|do not show|cancel|வேண்டாம்|मत दिखाओ"


@dataclass(frozen=True)
class QueryContext:
    """Short-lived report focus for the authorised patient/session."""

    patient_id: str
    focus: tuple[str, ...]
    document_id: str
    recorded_on: date | None = None


@dataclass(frozen=True)
class QueryPlan:
    intent: str
    language: str
    focus: tuple[str, ...]
    temporal: Temporal = "any"
    document_id: str | None = None
    before: date | None = None
    used_context: bool = False
    reason: str | None = None
    medications: tuple[str, ...] = ()


@dataclass(frozen=True)
class DialogueRetrieval:
    status: Literal["matched", "clarification", "abstained"]
    plan: QueryPlan
    hits: tuple[RankedEvidence, ...] = ()
    reason: str | None = None


def normalize_conversation_query(question: str, *, patient_id: str, language: str | None = None,
                                 context: QueryContext | None = None,
                                 known_medications: tuple[str, ...] = ()) -> QueryPlan:
    if not patient_id.strip():
        raise ValueError("patient_id is required")
    classified = classify_intent(question, language)
    lang = response_locale(language or classified.language)
    if classified.intent in {"emergency_assistance", "safety_blocked", "unsupported_clinical"}:
        return QueryPlan(classified.intent, lang, (), reason=classified.intent)
    clean = normalized(question).strip().strip(".!?।")
    if matches(clean, NEGATED_REQUEST):
        return QueryPlan("clarification", lang, (), reason="negated_request")
    previous = re.fullmatch(EARLIER, clean)
    temporal: Temporal = "earlier" if previous else "any"
    if previous or re.fullmatch(SAME, clean):
        if (context is None or context.patient_id != patient_id or not context.focus
                or temporal == "earlier" and context.recorded_on is None):
            return QueryPlan("clarification", lang, (), reason="followup_context_required")
        return QueryPlan("document_explanation", lang, context.focus, temporal,
                         context.document_id if temporal == "any" else None,
                         context.recorded_on if temporal == "earlier" else None, True)

    focus = tuple(dict.fromkeys(token for token in terms(question, query=True)
                               if token not in STOP and not matches(token, LATEST)))
    if len(focus) > 1:
        focus = tuple(t for t in focus if t != "report")
    intent = classified.intent
    if intent == "clarification" and set(focus).intersection(ANALYTE_TERMS) and not classified.matched_rules:
        intent = "document_explanation"
    medications = tuple(dict.fromkeys(normalized(entity.text) for entity in extract_entities(question, known_medications)
                                     if entity.kind == "medication"))
    if len(medications) > 1:
        return QueryPlan("clarification", lang, (), reason="multiple_medication_mentions")
    if medications and intent == "clarification" and not classified.matched_rules:
        intent = "medication_retrieval"
    if intent == "appointment_retrieval":
        focus = tuple(token for token in focus if token not in {"date", "time", "scheduled", "நேரம்", "தேதி", "तारीख", "समय"})
    if intent == "medication_retrieval":
        focus = ("medication",) if medications else tuple(token for token in focus if token not in {"take", "timing", "when"})
    if matches(clean, LATEST):
        temporal = "latest"
    if intent == "clarification" or not focus:
        return QueryPlan("clarification", lang, focus, reason="unclear_query")
    # This helper ranks records. The app owns confirmation and other action routes.
    if intent not in {"document_explanation", "historical_comparison", "appointment_retrieval",
                      "medication_retrieval", "bill_explanation"}:
        return QueryPlan(intent, lang, focus, reason="handled_by_other_workflow")
    return QueryPlan(intent, lang, focus, temporal, medications=medications)


def rank_conversation(question: str, chunks: Sequence[Chunk], filters: EvidenceFilters, *,
                      language: str | None = None, context: QueryContext | None = None,
                      limit: int = 5, known_medications: tuple[str, ...] = ()) -> DialogueRetrieval:
    if limit < 1:
        raise ValueError("limit must be positive")
    plan = normalize_conversation_query(question, patient_id=filters.patient_id,
                                        language=language, context=context, known_medications=known_medications)
    if plan.reason:
        status = "clarification" if plan.intent == "clarification" else "abstained"
        return DialogueRetrieval(status, plan, reason=plan.reason)
    scoped = filters
    if plan.document_id:
        if filters.document_ids and plan.document_id not in filters.document_ids:
            return DialogueRetrieval("abstained", plan, reason="document_outside_scope")
        scoped = replace(scoped, document_ids=frozenset({plan.document_id}))
    if plan.before:
        if plan.before == date.min or scoped.from_date and scoped.from_date >= plan.before:
            return DialogueRetrieval("abstained", plan, reason="no_earlier_date_in_scope")
        end = plan.before - timedelta(days=1)
        scoped = replace(scoped, through_date=min(scoped.through_date or date.max, end))
    kind_filters = {
        "appointment_retrieval": {"appointment", "followup", "follow_up"},
        "medication_retrieval": {"medication", "prescription", "medication_instruction"},
    }
    kinds = kind_filters.get(plan.intent)
    candidates = [chunk for chunk in chunks if chunk.kind in kinds] if kinds else chunks
    focus = set(plan.focus)
    if plan.medications:
        candidates = [chunk for chunk in candidates if any(
            entity.kind == "medication" and normalized(entity.text) in plan.medications
            for entity in extract_entities(chunk.source.snippet, known_medications)
        )]
        # The verified full medicine name anchors the query. Some prescription rows lack a heading.
        ranked = rank_evidence(" ".join(plan.medications), candidates, scoped, limit=None)
        focus = set(terms(" ".join(plan.medications), query=True))
    else:
        ranked = rank_evidence(" ".join(plan.focus), candidates, scoped, limit=None)
    # Metadata narrows scope, but names and qualifiers must be present in the source itself.
    relevant = [hit for hit in ranked if focus.issubset(hit.matched_terms)
                and not ("fasting" in focus and matches(normalized(hit.chunk.source.snippet),
                          r"not fasting|non[ -]fasting|random glucose|postprandial"))]
    if not relevant:
        return DialogueRetrieval("abstained", plan, reason="no_matching_evidence")
    if plan.temporal in {"latest", "earlier"}:
        dates = [hit.chunk.recorded_on for hit in relevant]
        if any(value is None for value in dates):
            return DialogueRetrieval("clarification", plan, reason="missing_record_dates")
        newest = max(dates)
        relevant = [hit for hit in relevant if hit.chunk.recorded_on == newest]
    if plan.intent == "medication_retrieval" and len({hit.chunk.source.snippet for hit in relevant}) > 1:
        return DialogueRetrieval("clarification", plan, reason="multiple_medication_instructions")
    usable = tuple(hit for hit in relevant if hit.sufficient)
    if not usable:
        return DialogueRetrieval("clarification", plan, reason="evidence_requires_review")
    return DialogueRetrieval("matched", plan, usable[:limit])
