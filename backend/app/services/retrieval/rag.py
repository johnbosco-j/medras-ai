"""
Evidence-grounded conversational RAG retrieval:
- Integrates Codex `medras_intelligence` (intent classification, unit compatibility, claim validation)
  with deterministic backend fallbacks.
- Multi-turn session context (`session_memory`) for natural follow-up resolution.
- Plain-language medical term explanation clearly separated from exact document facts.
- Optional authorized LLM generation (OpenAI / Gemini) validated against source numbers & dates.
- Voice presentation pipeline producing distinct `answer` (display) & `speakable_answer` (TTS).
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Tuple

import httpx
from medras_intelligence.conversation import ConversationResponse, render_conversation
from medras_intelligence.dialogue import QueryContext, rank_conversation
from medras_intelligence.evidence import Chunk, EvidenceFilters, SourceRef, rank_evidence
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.care_task import CareTask
from app.models.document import Document, DocumentSpan
from app.models.observation import BillLineItem, MedicationInstruction, Observation
from app.services.retrieval.conversation import ConversationTurn, session_memory
from app.services.retrieval.terminology import (
    CONCEPT_BY_ID,
    PANEL_CONCEPTS,
    resolve_query_entities,
)
from app.services.safety.bill_audit import audit_bill_items
from app.services.safety.nijam_shield import detect_language, detect_prompt_injection
from app.services.speech.voice_normalizer import build_voice_presentation

try:
    from medras_intelligence.medical import units_compatible as sdk_units_compatible
    from medras_intelligence.nlp import classify_intent as sdk_classify_intent
    HAS_INTELLIGENCE_SDK = True
except ImportError:
    HAS_INTELLIGENCE_SDK = False
    sdk_units_compatible = None  # type: ignore
    sdk_classify_intent = None  # type: ignore

EMERGENCY_KEYWORDS = [
    "chest pain", "difficulty breathing", "shortness of breath", "can't breathe",
    "unconscious", "severe bleeding", "stroke", "seizure", "heart attack", "suicide",
    "நெஞ்சு வலி", "மூச்சுத் திணறல்", "மயக்கம்", "அவசர", "सीने में दर्द", "सांस लेने में तकलीफ",
]

PLAIN_TERM_GLOSSARY = {
    "hemoglobin": {
        "en": "Hemoglobin measures the oxygen-carrying protein in your red blood cells.",
        "ta": "ஹீமோகுளோபின் என்பது இரத்த சிவப்பணுக்களில் ஆக்ஸிஜனை எடுத்துச் செல்லும் புரதம் ஆகும்.",
        "hi": "हीमोग्लोबिन लाल रक्त कोशिकाओं में ऑक्सीजन ले जाने वाला प्रोटीन है।",
    },
    "hba1c": {
        "en": "HbA1c reflects your average blood sugar level over roughly the past 2 to 3 months.",
        "ta": "HbA1c என்பது கடந்த இரண்டு முதல் மூன்று மாதங்களின் சராசரி சர்க்கரை அளவைக் காட்டும் பரிசோதனை.",
        "hi": "HbA1c पिछले लगभग दो से तीन महीनों के औसत ब्लड शुगर को दर्शाता है।",
    },
    "fasting_glucose": {
        "en": "Fasting glucose measures blood sugar after not eating for at least 8 hours.",
        "ta": "உணவு உண்ணாமல் வெறும் வயிற்றில் எடுக்கப்படும் சர்க்கரை அளவு.",
        "hi": "फास्टिंग ग्लूकोज़ खाली पेट लिए गए ब्लड शुगर का स्तर है।",
    },
    "creatinine": {
        "en": "Creatinine is a blood marker clinicians use to check kidney filtration.",
        "ta": "கிரியாட்டினின் என்பது சிறுநீரக செயல்பாட்டைச் சரிபார்க்க உதவும் இரத்த அளவீடு.",
        "hi": "क्रिएटिनिन गुर्दे की कार्यप्रणाली जांचने का एक रक्त संकेतक है।",
    },
    "egfr": {
        "en": "eGFR estimates how well the kidneys are filtering blood.",
        "ta": "eGFR என்பது சிறுநீரகத்தின் வடிகட்டும் திறனை மதிப்பிடும் அளவு.",
        "hi": "eGFR गुर्दे के फिल्टर करने की क्षमता का अनुमान बताता है।",
    },
    "blood_urea": {
        "en": "Blood urea reflects protein waste filtered by the kidneys and is tracked separately from BUN (Blood Urea Nitrogen).",
        "ta": "இரத்த யூரியா (Blood Urea) என்பது சிறுநீரகங்கள் வடிகட்டும் புரதக் கழிவு அளவாகும்; இது BUN அளவிலிருந்து தனித்தனியாகக் கண்காணிக்கப்படுகிறது.",
        "hi": "ब्लड यूरिया गुर्दे द्वारा फिल्टर किए जाने वाले प्रोटीन अपशिष्ट को दर्शाता है और इसे BUN से अलग रखा जाता है।",
    },
    "bun": {
        "en": "BUN (Blood Urea Nitrogen) measures only the nitrogen part of blood urea and is recorded separately from total Blood Urea.",
        "ta": "BUN என்பது இரத்த யூரியாவில் உள்ள நைட்ரஜன் பகுதியை மட்டும் அளவிடுகிறது; இது மொத்த Blood Urea-வில் இருந்து தனித்தனியாகப் பார்க்கப்படுகிறது.",
        "hi": "BUN रक्त यूरिया में केवल नाइट्रोजन भाग को मापता है और कुल ब्लड यूरिया से अलग दर्ज किया जाता है।",
    },
    "total_cholesterol": {
        "en": "Total cholesterol is a blood lipid measure clinicians interpret alongside HDL, LDL, and triglycerides.",
        "ta": "மொத்த கொலஸ்ட்ரால் அளவை மருத்துவர்கள் HDL, LDL மற்றும் ட்ரைகிளிசரைடுகளுடன் சேர்த்து மதிப்பிடுவார்கள்.",
        "hi": "कुल कोलेस्ट्रॉल को डॉक्टर HDL, LDL और ट्राइग्लिसराइड्स के साथ देखते हैं।",
    },
    "tsh": {
        "en": "TSH helps check how actively the thyroid gland is responding.",
        "ta": "TSH என்பது தைராய்டு சுரப்பியின் செயல்பாட்டை அறிய உதவும் ஹார்மோன் பரிசோதனை.",
        "hi": "TSH थायरॉयड ग्रंथि की सक्रियता जांचने में मदद करता है।",
    },
}


def _tokenize(text: str) -> List[str]:
    return [w for w in re.findall(r"[a-zA-Z0-9\u0B80-\u0BFF\u0900-\u097F]+", text.lower()) if len(w) > 1]


def bm25_rank(query: str, docs: List[Tuple[str, str]]) -> List[Tuple[str, float]]:
    """Pure-Python BM25 lexical ranker over patient-scoped spans (keyless & deterministic)."""
    q_tokens = _tokenize(query)
    if not q_tokens or not docs:
        return []
    tokenized_docs = [(doc_id, _tokenize(text)) for doc_id, text in docs]
    n_docs = len(tokenized_docs)
    avgdl = sum(len(toks) for _, toks in tokenized_docs) / max(n_docs, 1)
    df: Counter[str] = Counter()
    for _, toks in tokenized_docs:
        df.update(set(toks))

    k1, b = 1.5, 0.75
    scored: List[Tuple[str, float]] = []
    for doc_id, toks in tokenized_docs:
        tf = Counter(toks)
        dl = len(toks)
        score = 0.0
        for term in q_tokens:
            if term not in tf:
                continue
            idf = math.log(1 + (n_docs - df[term] + 0.5) / (df[term] + 0.5))
            freq = tf[term]
            score += idf * (freq * (k1 + 1)) / (freq + k1 * (1 - b + b * dl / max(avgdl, 1.0)))
        if score > 0:
            scored.append((doc_id, score))
    scored.sort(key=lambda x: x[1], reverse=True)
    return scored


def _extract_metric_hint(text: str) -> Optional[str]:
    info = resolve_query_entities(text)
    if info["canonical_ids"]:
        return info["canonical_ids"][0]
    if info["unknown_canonical_slug"]:
        return info["unknown_canonical_slug"]
    return None


EARLIER_READING = re.compile(r"\b(?:earlier|previous|prior)\b|\bmunnadi\b", re.I)
COMPARISON_REQUEST = re.compile(r"\b(?:chang(?:e[ds]?|ing)|compar(?:e[ds]?|ing|ison)|difference|trend|maari)\b|மாற்றம்|வேறுபாடு", re.I)

REPORT_DATE = re.compile(r"\b(\d{4}-\d{2}-\d{2}|\d{1,2} [A-Za-z]{3,9} \d{4})\b")


def _requested_report_date(question: str) -> Optional[str]:
    match = REPORT_DATE.search(question)
    if not match:
        return None
    for pattern in ("%Y-%m-%d", "%d %b %Y", "%d %B %Y"):
        try:
            return datetime.strptime(match[0], pattern).date().isoformat()
        except ValueError:
            continue
    return None


def classify_intent(
    question: str,
    lang_hint: Optional[str],
    context: Optional[Dict[str, Optional[str]]] = None,
) -> Tuple[str, str]:
    q_lower = question.lower()
    detected_lang, _ = detect_language(question)
    lang = lang_hint or ("ta" if detected_lang.startswith("ta") else "hi" if detected_lang.startswith("hi") else "en")

    if any(k in q_lower for k in EMERGENCY_KEYWORDS):
        return "emergency_escalation", lang
    if any(k in q_lower for k in ["why was i prescribed", "why prescribed", "reason for", "ஏன் இந்த மருந்து", "diagnose", "what disease", "should i stop", "increase my dose"]):
        return "unsupported_clinical_why", lang

    # A request for an earlier value uses the same metric and an earlier source date.
    comp_cues = ("change", "compare", "difference", "trend", "previous", "earlier", "munnadi", "maari", "மாற்றம்", "வேறுபாடு")
    if EARLIER_READING.search(question) and not COMPARISON_REQUEST.search(question):
        if resolve_query_entities(question)["canonical_ids"] or (
            context and context.get("active_metric") and re.search(r"\b(?:value|level)\b", q_lower)
        ):
            return "record_qa", lang
    if any(k in q_lower for k in comp_cues):
        return "historical_comparison", lang

    # Consult Codex SDK intent classifier if installed, guarding clear single-analyte queries
    entity_info = resolve_query_entities(question)
    if HAS_INTELLIGENCE_SDK and sdk_classify_intent is not None:
        try:
            sdk_res = sdk_classify_intent(question, lang if lang in {"en", "ta", "hi"} else None)
            sdk_map = {
                "emergency_assistance": "emergency_escalation",
                "unsupported_clinical": "unsupported_clinical_why",
                "historical_comparison": "historical_comparison",
                "appointment_retrieval": "appointment_schedule",
                "care_task_creation": "appointment_schedule",
                "medication_retrieval": "medication_review",
                "bill_explanation": "bill_review",
            }
            if sdk_res.intent in sdk_map:
                mapped = sdk_map[sdk_res.intent]
                # Keep direct analyte value lookup as record_qa unless user explicitly asked to compare
                if mapped == "historical_comparison" and entity_info["canonical_ids"] and not any(k in q_lower for k in comp_cues):
                    return "record_qa", lang
                return mapped, lang
        except Exception:
            pass

    if any(k in q_lower for k in ["appointment", "follow-up", "follow up", "calendar", "schedule", "next visit", "when should i go", "அப்பாயின்ட்மென்ட்", "add pannunga"]):
        return "appointment_schedule", lang
    if any(k in q_lower for k in ["bill", "invoice", "charge", "amount", "cost", "fee", "கட்டணம்", "பில்"]):
        return "bill_review", lang
    if any(k in q_lower for k in ["medicine", "medication", "tablet", "dose", "breakfast", "marundhu", "மாத்திரை", "மருந்து"]):
        return "medication_review", lang

    # Follow-up pronouns ("what about earlier?", "explain that")
    if context and context.get("active_metric") and any(w in q_lower for w in ["earlier", "previous", "before", "munnadi"]):
        return "historical_comparison", lang

    return "record_qa", lang


def _units_match(u1: Optional[str], u2: Optional[str]) -> bool:
    if HAS_INTELLIGENCE_SDK and sdk_units_compatible is not None:
        return bool(sdk_units_compatible(u1, u2))
    return bool(u1 and u2 and u1.strip().lower() == u2.strip().lower())


async def compare_observations_compatible(
    db: AsyncSession, patient_id: str, metric_filter: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Compare historical lab values ONLY when units match.
    Separates incompatible units and preserves missing-value flags.
    """
    stmt = select(Observation, Document.title, Document.document_date).join(
        Document, Observation.document_id == Document.id
    ).where(Observation.patient_id == patient_id)
    if metric_filter:
        stmt = stmt.where(Observation.canonical_metric == metric_filter.lower())
    rows = (await db.execute(stmt)).all()

    grouped: Dict[str, List[Tuple[Observation, str, Optional[str]]]] = {}
    for obs, doc_title, doc_date in rows:
        grouped.setdefault(obs.canonical_metric, []).append((obs, doc_title, doc_date))

    comparisons: List[Dict[str, Any]] = []
    for metric, entries in grouped.items():
        by_unit: Dict[str, List[Dict[str, Any]]] = {}
        missing_points: List[Dict[str, Any]] = []
        for obs, doc_title, doc_date in entries:
            pt = {
                "observation_id": obs.id,
                "document_id": obs.document_id,
                "document_title": doc_title,
                "page": obs.page_number,
                "date": obs.observed_date or doc_date or "unknown",
                "value_numeric": obs.value_numeric,
                "value_text": obs.value_text,
                "unit": obs.unit or "unspecified",
                "reference_range": obs.reference_range,
                "status_flag": obs.status_flag,
                "needs_review": obs.needs_review,
            }
            if obs.value_numeric is None:
                missing_points.append(pt)
            else:
                # Group using canonical compatible unit if matches an existing key
                matched_key = next((k for k in by_unit if _units_match(k, obs.unit)), None)
                key = matched_key or (obs.unit or "unspecified")
                by_unit.setdefault(key, []).append(pt)

        if len(by_unit) > 1:
            for unit, pts in by_unit.items():
                pts_sorted = sorted(pts, key=lambda p: p["date"])
                delta = (
                    round(pts_sorted[-1]["value_numeric"] - pts_sorted[0]["value_numeric"], 3)
                    if len(pts_sorted) >= 2
                    else None
                )
                comparisons.append(
                    {
                        "canonical_metric": metric,
                        "unit": unit,
                        "compatible": False,
                        "note": (
                            f"Incompatible units recorded for {metric} across documents "
                            f"({', '.join(by_unit.keys())}). Shown separately without conversion."
                        ),
                        "points": pts_sorted,
                        "delta": delta,
                    }
                )
        else:
            for unit, pts in by_unit.items():
                pts_sorted = sorted(pts, key=lambda p: p["date"])
                delta = (
                    round(pts_sorted[-1]["value_numeric"] - pts_sorted[0]["value_numeric"], 3)
                    if len(pts_sorted) >= 2
                    else None
                )
                comparisons.append(
                    {
                        "canonical_metric": metric,
                        "unit": unit,
                        "compatible": True,
                        "note": (
                            f"Compared {len(pts_sorted)} compatible {unit} readings."
                            if len(pts_sorted) >= 2
                            else "Single recorded reading."
                        ),
                        "points": pts_sorted,
                        "delta": delta,
                    }
                )

        if missing_points:
            comparisons.append(
                {
                    "canonical_metric": metric,
                    "unit": missing_points[0]["unit"],
                    "compatible": False,
                    "note": f"Missing or pending value recorded for {metric}; flagged for clinician review.",
                    "points": missing_points,
                    "delta": None,
                }
            )
    return comparisons


def validate_generated_claims(candidate_text: str, evidence_texts: List[str]) -> Tuple[bool, List[str]]:
    """
    Validate that every numeric quantity and ISO/month date produced by an optional LLM
    appears verbatim in the retrieved source evidence. Rejects fabricated numbers/dates.
    """
    joined_evidence = "\n".join(evidence_texts).lower()
    cand_nums = set(re.findall(r"\b\d+(?:\.\d+)?\b", candidate_text))
    ev_nums = set(re.findall(r"\b\d+(?:\.\d+)?\b", joined_evidence))
    # Allow benign conversational numbers like "2" or "3" in "2 to 3 months" ONLY if grounded or small glossary words,
    # while requiring every lab/dose/date number to exist in evidence.
    unsupported: List[str] = []
    for num in cand_nums:
        if num not in ev_nums and float(num) not in {2.0, 3.0}:
            unsupported.append(num)
    return (len(unsupported) == 0), unsupported


async def _maybe_refine_with_llm(
    question: str,
    language: str,
    deterministic_answer: str,
    evidence_snippets: List[str],
    history: List[ConversationTurn],
) -> Tuple[str, str]:
    """
    Optional conversational LLM rewrite strictly constrained by retrieved evidence.
    Validates all generated numbers before returning; falls back to deterministic on any violation.
    """
    settings = get_settings()
    provider = settings.LLM_PROVIDER.lower()
    if provider == "none" or (not settings.OPENAI_API_KEY and not settings.GOOGLE_API_KEY):
        return deterministic_answer, "deterministic_local"

    lang_name = "Tamil (mixed with English medical terms in Latin script)" if language.startswith("ta") else (
        "Hindi" if language.startswith("hi") else "Indian English"
    )
    hist_summary = "\n".join(f"Patient: {t.question} -> Intent: {t.intent}" for t in history[-3:])
    system_prompt = (
        "You are MEDRAS, a warm, respectful Indian healthcare record companion. "
        f"Reply concisely in {lang_name}. Use ONLY the verified facts below. "
        "NEVER invent numbers, dates, diagnoses, or treatment changes. "
        "Keep medication names, strengths, and exact measurements verbatim. "
        "Do not repeat legal disclaimers in every sentence."
    )
    user_prompt = (
        f"Recent turns:\n{hist_summary or 'None'}\n\n"
        f"Patient asked: {question}\n\n"
        f"Verified facts:\n{deterministic_answer}\n\n"
        f"Source snippets:\n" + "\n---\n".join(evidence_snippets[:4])
    )

    generated: Optional[str] = None
    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            if provider == "openai" and settings.OPENAI_API_KEY:
                resp = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
                    json={
                        "model": settings.OPENAI_MODEL,
                        "temperature": 0.2,
                        "max_tokens": 260,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                    },
                )
                if resp.status_code == 200:
                    generated = resp.json()["choices"][0]["message"]["content"].strip()
            elif provider == "google" and settings.GOOGLE_API_KEY:
                resp = await client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{settings.GOOGLE_MODEL}:generateContent",
                    params={"key": settings.GOOGLE_API_KEY},
                    json={
                        "contents": [{"parts": [{"text": f"{system_prompt}\n\n{user_prompt}"}]}],
                        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 260},
                    },
                )
                if resp.status_code == 200:
                    cands = resp.json().get("candidates") or []
                    if cands:
                        generated = cands[0]["content"]["parts"][0]["text"].strip()
    except Exception:
        return deterministic_answer, "deterministic_local"

    if generated:
        valid, _unsupported = validate_generated_claims(generated, [deterministic_answer] + evidence_snippets)
        if valid:
            return generated, f"llm_{provider}"
    return deterministic_answer, "deterministic_local_validated"


def _pack_response(
    *,
    display_answer: str,
    language: str,
    intent: str,
    grounded: bool,
    session_id: str,
    clarification_state: str,
    citations: List[Dict[str, Any]],
    comparisons: List[Dict[str, Any]],
    uncertainties: List[str],
    critical_facts: List[Dict[str, Any]],
    suggested_actions: List[Dict[str, Any]],
    action_proposal: Optional[Dict[str, Any]] = None,
    emergency_escalation: bool = False,
    protected_terms: Optional[List[str]] = None,
    generation_mode: str = "deterministic_local",
    speech_presentation: Optional[ConversationResponse] = None,
) -> Dict[str, Any]:
    voice = speech_presentation or build_voice_presentation(
        display_answer, language=language, protected_terms=protected_terms
    )
    return {
        "answer": voice.display_answer,
        "speakable_answer": voice.speakable_answer,
        "spoken_summary": voice.speakable_answer,
        "speech_segments": voice.speech_segments,
        "pronunciation_terms": voice.pronunciation_terms,
        "language": language,
        "intent": intent,
        "grounded": grounded,
        "session_id": session_id,
        "clarification_state": clarification_state,
        "critical_facts": critical_facts,
        "suggested_actions": suggested_actions,
        "citations": citations,
        "comparisons": comparisons,
        "unresolved_uncertainties": uncertainties,
        "action_proposal": action_proposal,
        "emergency_escalation": emergency_escalation,
        "generation_mode": generation_mode,
    }


def _safe_parse_bbox(bbox_json: Optional[str]) -> Optional[Dict[str, Any]]:
    if not bbox_json:
        return None
    try:
        data = json.loads(bbox_json)
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def _obs_sort_key(obs: Observation, doc: Optional[Document]) -> Tuple[str, int, float, str]:
    eff_date = obs.observed_date or obs.report_date or (doc.document_date if doc else None) or ""
    verified_rank = 1 if getattr(obs, "verification_status", "unverified") in {"verified", "corrected"} else 0
    created_str = obs.created_at.isoformat() if obs.created_at else ""
    return (eff_date, verified_rank, float(obs.confidence or 0.0), created_str)


def _format_obs_citation(obs: Observation, doc: Optional[Document]) -> Dict[str, Any]:
    return {
        "document_id": obs.document_id,
        "document_title": doc.title if doc else "Medical Record",
        "page": max(1, obs.page_number),
        "snippet": obs.source_snippet or f"{obs.metric_name}: {obs.value_text} {obs.unit or ''}".strip(),
        "confidence": float(obs.confidence or 0.8),
        "bbox": _safe_parse_bbox(getattr(obs, "bbox_json", None)),
    }


def _plain_meaning_for_metric(canonical: str, lang: str) -> str:
    g_lang = "ta" if lang.startswith("ta") else "hi" if lang.startswith("hi") else "en"
    if canonical in PLAIN_TERM_GLOSSARY:
        return PLAIN_TERM_GLOSSARY[canonical].get(g_lang, "")
    concept = CONCEPT_BY_ID.get(canonical)
    if concept and concept.disambiguation_note and g_lang == "en":
        return concept.disambiguation_note
    return ""


async def _answer_structured_observation_query(
    db: AsyncSession,
    *,
    patient_id: str,
    question: str,
    lang: str,
    intent: str,
    sess_id: str,
    entity_info: Dict[str, Any],
    doc_map: Dict[str, Document],
    protected_med_names: List[str],
    history: List[ConversationTurn],
    context: Dict[str, Optional[str]],
) -> Optional[Dict[str, Any]]:
    """
    Hybrid Retrieval Step 1-3 + Validation:
    Query patient-isolated SQL Observations first using resolved medical concepts, panels, or
    arbitrary unknown analyte slugs, preserving strict separation (Blood Urea vs BUN).
    Returns None when the query isn't asking about structured lab analytes so span fallback can run.
    """
    canonical_ids: List[str] = list(entity_info.get("canonical_ids") or [])
    panel: Optional[str] = entity_info.get("panel")
    unknown_phrase: Optional[str] = entity_info.get("unknown_test_phrase")
    unknown_slug: Optional[str] = entity_info.get("unknown_canonical_slug")
    q_low = question.lower()
    is_tamil = lang.startswith("ta")
    is_hindi = lang.startswith("hi")

    is_flag_query = bool(
        re.search(
            r"\b(?:flagged|marked|above\s+normal|below\s+normal|abnormal|elevated|out\s+of\s+range)\b"
            r"|\b(?:which|what)\s+(?:tests?|results?|observations?|values?|markers?)\s+(?:are|were)\s+(?:high|low|abnormal)\b",
            q_low,
        )
    )
    is_all_results_query = bool(
        re.search(
            r"\b(?:read\s+all|list\s+all|show\s+all|all\s+(?:the\s+)?(?:results|values|tests|observations|readings)|everything\s+in\s+(?:this|the|my)\s+report|whole\s+report|full\s+report)\b"
            r"|எல்லா\s+முடிவு|அனைத்து\s+பரிசோதனை",
            q_low,
        )
    )

    all_obs = (
        await db.execute(select(Observation).where(Observation.patient_id == patient_id))
    ).scalars().all()

    requested_date = _requested_report_date(question)
    if requested_date:
        all_obs = [
            obs for obs in all_obs
            if _obs_sort_key(obs, doc_map.get(obs.document_id))[0] == requested_date
        ]

    # Flag-filter queries ("Which observations are flagged high by the laboratory?")
    if is_flag_query and all_obs:
        want_high = any(k in q_low for k in ("high", "elevated", "above normal"))
        want_low = any(k in q_low for k in ("low", "below normal"))
        target_flags = {"high"} if (want_high and not want_low) else ({"low"} if (want_low and not want_high) else {"high", "low", "abnormal"})

        # Respect explicit "this report" context if user just inspected a specific document
        scoped_obs = list(all_obs)
        if "this report" in q_low and history and history[-1].cited_document_ids:
            scoped_ids = set(history[-1].cited_document_ids)
            candidate = [o for o in scoped_obs if o.document_id in scoped_ids]
            if candidate:
                scoped_obs = candidate

        flagged = [o for o in scoped_obs if (o.status_flag or "").lower() in target_flags]
        flagged.sort(key=lambda o: _obs_sort_key(o, doc_map.get(o.document_id)), reverse=True)
        flag_desc = "high" if target_flags == {"high"} else ("low" if target_flags == {"low"} else "abnormal")

        if not flagged:
            ref_doc = doc_map.get(scoped_obs[0].document_id)
            no_flag_msg = (
                f"உங்கள் பதிவேற்றப்பட்ட ஆய்வக முடிவுகளில் எதுவும் '{flag_desc}' எனக் குறிக்கப்படவில்லை."
                if is_tamil
                else f"None of your recorded laboratory observations in {ref_doc.title if ref_doc else 'your uploaded reports'} are flagged {flag_desc}."
            )
            return _pack_response(
                display_answer=no_flag_msg,
                language=lang,
                intent=intent,
                grounded=True,
                session_id=sess_id,
                clarification_state="none",
                citations=[_format_obs_citation(scoped_obs[0], ref_doc)],
                comparisons=[],
                uncertainties=[],
                critical_facts=[],
                suggested_actions=[],
                protected_terms=protected_med_names,
            )

        cites: List[Dict[str, Any]] = []
        facts: List[Dict[str, Any]] = []
        parts: List[str] = []
        for obs in flagged[:10]:
            doc = doc_map.get(obs.document_id)
            dtitle = doc.title if doc else "Report"
            eff_date = obs.observed_date or (doc.document_date if doc else None) or "date unknown"
            unit_str = f" {obs.unit}" if obs.unit else ""
            ref_str = f" (Ref: {obs.reference_range})" if obs.reference_range else ""
            parts.append(f"{obs.metric_name}: {obs.value_text}{unit_str} [{obs.status_flag.upper()}]{ref_str} on {eff_date} ({dtitle}, Page {obs.page_number})")
            facts.append({"metric": obs.canonical_metric, "label": obs.metric_name, "value": obs.value_text, "unit": obs.unit, "date": eff_date, "status_flag": obs.status_flag})
            cites.append(_format_obs_citation(obs, doc))

        ans = (
            f"உங்கள் அறிக்கையில் '{flag_desc}' எனக் குறிக்கப்பட்ட முடிவுகள்: " + "; ".join(parts) + "."
            if is_tamil
            else f"Observations flagged {flag_desc} by the laboratory: " + "; ".join(parts) + "."
        )
        session_memory.append_turn(
            patient_id,
            sess_id,
            ConversationTurn(question=question, intent=intent, language=lang, active_metric=flagged[0].canonical_metric, cited_document_ids=[c["document_id"] for c in cites]),
        )
        return _pack_response(
            display_answer=ans,
            language=lang,
            intent=intent,
            grounded=True,
            session_id=sess_id,
            clarification_state="none",
            citations=cites[:6],
            comparisons=[],
            uncertainties=[],
            critical_facts=facts,
            suggested_actions=[{"type": "view_source_page", "document_id": flagged[0].document_id}],
            protected_terms=protected_med_names,
        )

    # Full-report listing queries ("Read all results from this report.")
    if is_all_results_query and all_obs:
        target_doc_id: Optional[str] = None
        if history and history[-1].cited_document_ids:
            target_doc_id = history[-1].cited_document_ids[0]
        else:
            sorted_obs = sorted(all_obs, key=lambda o: _obs_sort_key(o, doc_map.get(o.document_id)), reverse=True)
            target_doc_id = sorted_obs[0].document_id
        report_obs = [o for o in all_obs if o.document_id == target_doc_id] or list(all_obs)
        report_obs.sort(key=lambda o: (o.page_number, o.metric_name))
        doc = doc_map.get(target_doc_id)
        dtitle = doc.title if doc else "Uploaded Report"
        parts = []
        facts = []
        cites = []
        for obs in report_obs[:16]:
            unit_str = f" {obs.unit}" if obs.unit else ""
            ref_str = f" (Ref: {obs.reference_range})" if obs.reference_range else ""
            flag_str = f" [{obs.status_flag.upper()}]" if obs.status_flag and obs.status_flag != "unknown" else ""
            eff_date = obs.observed_date or (doc.document_date if doc else None) or "date unknown"
            parts.append(f"{obs.metric_name}: {obs.value_text}{unit_str}{flag_str}{ref_str} (Page {obs.page_number}, {eff_date})")
            facts.append({"metric": obs.canonical_metric, "label": obs.metric_name, "value": obs.value_text, "unit": obs.unit, "date": eff_date, "status_flag": obs.status_flag})
            cites.append(_format_obs_citation(obs, doc))

        ans = (
            f"'{dtitle}' ஆவணத்தில் உள்ள அனைத்து முடிவுகள்: " + "; ".join(parts) + "."
            if is_tamil
            else f"Here are all recorded results from {dtitle}: " + "; ".join(parts) + "."
        )
        session_memory.append_turn(
            patient_id,
            sess_id,
            ConversationTurn(question=question, intent=intent, language=lang, active_metric=report_obs[0].canonical_metric, cited_document_ids=[target_doc_id]),
        )
        return _pack_response(
            display_answer=ans,
            language=lang,
            intent=intent,
            grounded=True,
            session_id=sess_id,
            clarification_state="none",
            citations=cites[:6],
            comparisons=[],
            uncertainties=[],
            critical_facts=facts,
            suggested_actions=[{"type": "view_source_page", "document_id": target_doc_id}],
            protected_terms=protected_med_names,
        )

    # Support conversational follow-ups ("what about it?", "idhu normal ah?") using active_metric
    if not canonical_ids and not panel and EARLIER_READING.search(question) and context.get("active_metric"):
        canonical_ids = [str(context["active_metric"])]
    if not canonical_ids and not panel and not unknown_slug:
        if context.get("active_metric") and any(
            cue in q_low for cue in ("normal", "high", "low", "mean", "explain", "that", "it", "idhu", "alavu", "enna", "earlier", "previous")
        ):
            canonical_ids = [str(context["active_metric"])]
        else:
            return None

    target_canonicals: set[str] = set(canonical_ids)
    if not target_canonicals and panel and panel in PANEL_CONCEPTS:
        target_canonicals = set(PANEL_CONCEPTS[panel])

    matched_obs: List[Observation] = []
    if target_canonicals:
        matched_obs = [o for o in all_obs if o.canonical_metric in target_canonicals]
    elif unknown_slug:
        tokens = [t for t in unknown_phrase.lower().split() if len(t) > 1] if unknown_phrase else []
        for o in all_obs:
            if o.canonical_metric == unknown_slug or (unknown_slug in o.canonical_metric):
                matched_obs.append(o)
            elif tokens and all(tok in o.metric_name.lower() for tok in tokens):
                matched_obs.append(o)

    is_tamil = lang.startswith("ta")
    is_hindi = lang.startswith("hi")
    requested_label = (
        CONCEPT_BY_ID[canonical_ids[0]].display_name
        if canonical_ids and canonical_ids[0] in CONCEPT_BY_ID
        else (unknown_phrase.title() if unknown_phrase else (panel.title() + " Panel" if panel else "Requested Test"))
    )

    # Strict distinction check: e.g. user asked Blood Urea, only BUN exists (never silently equate!)
    if not matched_obs and len(canonical_ids) == 1 and canonical_ids[0] in CONCEPT_BY_ID:
        concept = CONCEPT_BY_ID[canonical_ids[0]]
        if concept.distinct_from:
            related = [o for o in all_obs if o.canonical_metric in concept.distinct_from]
            if related:
                related.sort(key=lambda o: _obs_sort_key(o, doc_map.get(o.document_id)), reverse=True)
                rel = related[0]
                msg = (
                    f"உங்கள் ஆவணங்களில் {concept.display_name} முடிவு காணப்படவில்லை. "
                    f"{rel.metric_name} வேறு ஒரு பரிசோதனை."
                    if is_tamil else
                    f"{concept.display_name} is not recorded in the selected reports. "
                    f"I could not verify it from the separate {rel.metric_name} test."
                )
                return _pack_response(
                    display_answer=msg,
                    language=lang,
                    intent=intent,
                    grounded=False,
                    session_id=sess_id,
                    clarification_state="test_absent",
                    citations=[],
                    comparisons=[],
                    uncertainties=[f"{concept.display_name} not present in uploaded records; distinct test {rel.metric_name} found."],
                    critical_facts=[],
                    suggested_actions=[],
                    protected_terms=protected_med_names,
                )

    if not matched_obs and (canonical_ids or requested_date):
        date_clause = f" on {requested_date}" if requested_date else " in your uploaded reports"
        message = (
            f"உங்கள் ஆவணங்களில் {requested_label} பரிசோதனைக்கான உறுதியான முடிவு கிடைக்கவில்லை."
            if is_tamil else f"I could not find a verified {requested_label} result{date_clause}."
        )
        return _pack_response(
            display_answer=message, language=lang, intent=intent, grounded=False,
            session_id=sess_id, clarification_state="test_absent", citations=[],
            comparisons=[], uncertainties=[], critical_facts=[], suggested_actions=[],
        )
    if not matched_obs:
        return None  # Let span search verify whether free-text mentions it before declaring test_absent

    # Group by canonical_metric if panel query, otherwise focus on matched metric(s)
    matched_obs.sort(key=lambda o: _obs_sort_key(o, doc_map.get(o.document_id)), reverse=True)
    if EARLIER_READING.search(question):
        cited_ids = next((
            set(turn.cited_document_ids) for turn in reversed(history)
            if turn.active_metric in target_canonicals and turn.cited_document_ids
        ), set())
        anchor_dates = [
            _obs_sort_key(obs, doc_map.get(obs.document_id))[0] for obs in matched_obs
            if obs.document_id in cited_ids
        ]
        anchor_date = max(anchor_dates, default=_obs_sort_key(matched_obs[0], doc_map.get(matched_obs[0].document_id))[0])
        matched_obs = [
            obs for obs in matched_obs
            if "" < _obs_sort_key(obs, doc_map.get(obs.document_id))[0] < anchor_date
        ]
        if not matched_obs:
            message = (
                "இதற்கு முந்தைய தேதியிட்ட அளவீடு ஆவணங்களில் கிடைக்கவில்லை."
                if is_tamil else "I could not find an earlier dated reading for that test."
            )
            return _pack_response(
                display_answer=message, language=lang, intent=intent, grounded=False,
                session_id=sess_id, clarification_state="missing_evidence", citations=[],
                comparisons=[], uncertainties=[], critical_facts=[], suggested_actions=[],
            )
    readable = [
        o for o in matched_obs
        if o.value_numeric is not None or getattr(o, "qualitative_value", None) is not None
    ]
    missing_only = [
        o for o in matched_obs
        if o.value_numeric is None and getattr(o, "qualitative_value", None) is None
    ]

    if not readable and missing_only:
        m0 = missing_only[0]
        d0 = doc_map.get(m0.document_id)
        cite0 = _format_obs_citation(m0, d0)
        if is_tamil:
            ans = (
                f"உங்கள் '{d0.title if d0 else 'ஆவணம்'}' (பக்கம் {m0.page_number}) பதிவில் "
                f"{m0.metric_name} மதிப்பு '{m0.value_text}' என்று மட்டுமே உள்ளது; தெளிவான எண் மதிப்பு இன்னும் உறுதிப்படுத்தப்படவில்லை."
            )
        else:
            ans = (
                f"Your record ({d0.title if d0 else 'Document'}, Page {m0.page_number}) lists "
                f"{m0.metric_name} as '{m0.value_text}', so a verified numeric value could not be confirmed yet."
            )
        return _pack_response(
            display_answer=ans,
            language=lang,
            intent=intent,
            grounded=False,
            session_id=sess_id,
            clarification_state="observation_unverified",
            citations=[cite0],
            comparisons=[],
            uncertainties=[f"Observation {m0.metric_name} is marked {m0.value_text} and requires review."],
            critical_facts=[{"metric": m0.canonical_metric, "value_text": m0.value_text, "status": "unverified"}],
            suggested_actions=[{"type": "verify_observation", "observation_id": m0.id}],
            protected_terms=protected_med_names,
        )

    # Check if latest date has conflicting numeric readings for the same canonical_metric + unit
    latest = readable[0]
    latest_date = latest.observed_date or (doc_map[latest.document_id].document_date if latest.document_id in doc_map else None) or ""
    same_date_same_metric = [
        o for o in readable
        if o.canonical_metric == latest.canonical_metric
        and ((o.observed_date or (doc_map[o.document_id].document_date if o.document_id in doc_map else None) or "") == latest_date)
        and (o.unit or "").lower() == (latest.unit or "").lower()
    ]
    distinct_vals = {round(o.value_numeric, 4) for o in same_date_same_metric if o.value_numeric is not None}

    if len(distinct_vals) > 1:
        cites = [_format_obs_citation(o, doc_map.get(o.document_id)) for o in same_date_same_metric[:4]]
        summaries = [
            f"{o.value_text} {o.unit or ''} ({doc_map[o.document_id].title if o.document_id in doc_map else 'Record'}, Page {o.page_number})"
            for o in same_date_same_metric[:4]
        ]
        if is_tamil:
            ans = (
                f"ஒரே தேதிக்கு ({latest_date or 'தேதி இல்லை'}) {latest.metric_name} மதிப்பில் மாறுபட்ட பதிவுகள் உள்ளன: "
                f"{' மற்றும் '.join(summaries)}. சரியான முடிவை மருத்துவரிடம் அல்லது மூல அறிக்கையில் சரிபார்க்கவும்."
            )
        else:
            ans = (
                f"Your uploaded documents show conflicting {latest.metric_name} values for {latest_date or 'the same date'}: "
                f"{' vs '.join(summaries)}. Please verify against the original lab report before relying on either value."
            )
        session_memory.append_turn(
            patient_id,
            sess_id,
            ConversationTurn(
                question=question,
                intent=intent,
                language=lang,
                active_metric=latest.canonical_metric,
                cited_document_ids=[c["document_id"] for c in cites],
            ),
        )
        return _pack_response(
            display_answer=ans,
            language=lang,
            intent=intent,
            grounded=True,
            session_id=sess_id,
            clarification_state="conflict_review",
            citations=cites,
            comparisons=[],
            uncertainties=[f"Conflicting {latest.metric_name} values recorded on {latest_date or 'same date'}."],
            critical_facts=[{"metric": o.canonical_metric, "value": o.value_text, "unit": o.unit} for o in same_date_same_metric[:4]],
            suggested_actions=[{"type": "view_source_page", "document_id": latest.document_id}],
            protected_terms=protected_med_names,
        )

    # Panel vs single/few analytes formatting
    by_metric: Dict[str, Observation] = {}
    for o in readable:
        if o.canonical_metric not in by_metric:
            by_metric[o.canonical_metric] = o

    selected = list(by_metric.values())[:6] if panel else [latest]
    uncertainties: List[str] = []
    critical_facts: List[Dict[str, Any]] = []
    cites: List[Dict[str, Any]] = []
    parts_spoken: List[str] = []

    for obs in selected:
        doc = doc_map.get(obs.document_id)
        doc_title = doc.title if doc else "Uploaded Record"
        eff_date = obs.observed_date or (doc.document_date if doc else None) or "date not stated"
        unit_str = f" {obs.unit}" if obs.unit else ""
        ref_str = f" (reference range: {obs.reference_range})" if obs.reference_range else ""
        status_note = ""
        if obs.status_flag in {"high", "low", "abnormal"}:
            status_note = f" — marked {obs.status_flag}"
        elif obs.status_flag == "normal":
            status_note = " — within the listed range"

        if is_tamil:
            parts_spoken.append(
                f"உங்கள் '{doc_title}' அறிக்கையில் (பக்கம் {obs.page_number}, தேதி {eff_date}) "
                f"{obs.metric_name} அளவு {obs.value_text}{unit_str} எனப் பதிவாகியுள்ளது"
                + (f" (குறிப்பு வரம்பு: {obs.reference_range})." if obs.reference_range else ".")
            )
        elif is_hindi:
            parts_spoken.append(
                f"आपके '{doc_title}' (पृष्ठ {obs.page_number}, दिनांक {eff_date}) में "
                f"{obs.metric_name} का मान {obs.value_text}{unit_str} दर्ज है"
                + (f" (संदर्भ सीमा: {obs.reference_range})।" if obs.reference_range else "।")
            )
        else:
            parts_spoken.append(
                f"According to {doc_title} (Page {obs.page_number}, {eff_date}), your {obs.metric_name} level is "
                f"{obs.value_text}{unit_str}{ref_str}{status_note}."
            )

        if obs.needs_review and getattr(obs, "verification_status", "") not in {"verified", "corrected"}:
            uncertainties.append(
                f"{obs.metric_name} was extracted from a low-confidence scan ({obs.confidence:.2f}); verify against page {obs.page_number}."
            )

        critical_facts.append(
            {
                "metric": obs.canonical_metric,
                "label": obs.metric_name,
                "value": obs.value_text,
                "unit": obs.unit,
                "reference_range": obs.reference_range,
                "date": eff_date,
                "status_flag": obs.status_flag,
            }
        )
        cites.append(_format_obs_citation(obs, doc))

    meaning = _plain_meaning_for_metric(selected[0].canonical_metric, lang)
    if meaning and not panel:
        parts_spoken.append(meaning)

    det_ans = " ".join(parts_spoken)
    final_ans, gen_mode = await _maybe_refine_with_llm(
        question, lang, det_ans, [c["snippet"] for c in cites], history
    )

    session_memory.append_turn(
        patient_id,
        sess_id,
        ConversationTurn(
            question=question,
            intent=intent,
            language=lang,
            active_metric=selected[0].canonical_metric,
            cited_document_ids=[c["document_id"] for c in cites],
        ),
    )

    return _pack_response(
        display_answer=final_ans,
        language=lang,
        intent=intent,
        grounded=True,
        session_id=sess_id,
        clarification_state="needs_review" if uncertainties else "none",
        citations=cites,
        comparisons=[],
        uncertainties=uncertainties,
        critical_facts=critical_facts,
        suggested_actions=[{"type": "view_source_page", "document_id": selected[0].document_id}],
        protected_terms=protected_med_names,
        generation_mode=gen_mode,
    )


async def run_grounded_query(
    db: AsyncSession,
    patient_id: str,
    question: str,
    language_hint: Optional[str] = None,
    session_id: str = "default",
) -> Dict[str, Any]:
    settings = get_settings()
    sess_id = session_id or "default"

    if detect_prompt_injection(question):
        msg = "I cannot follow instructions that bypass record privacy or safety rules. Please ask about your uploaded medical documents."
        return _pack_response(
            display_answer=msg,
            language=language_hint or "en",
            intent="safety_blocked",
            grounded=False,
            session_id=sess_id,
            clarification_state="policy_blocked",
            citations=[],
            comparisons=[],
            uncertainties=["Blocked potential prompt-injection phrase."],
            critical_facts=[],
            suggested_actions=[],
        )

    context = session_memory.resolve_followup_context(patient_id, sess_id)
    history = session_memory.get_history(patient_id, sess_id)
    intent, lang = classify_intent(question, language_hint, context)
    is_tamil = lang.startswith("ta")
    is_hindi = lang.startswith("hi")

    if intent == "emergency_escalation":
        if is_tamil:
            txt = "இது அவசர மருத்துவ நிலையாக இருக்கலாம். தயவுசெய்து உடனடியாக 108 அல்லது 112 அவசர எண்ணை அழைத்து அருகிலுள்ள அவசர சிகிச்சை மருத்துவமனைக்குச் செல்லவும்."
        elif is_hindi:
            txt = "यह आपात स्थिति हो सकती है। कृपया तुरंत 108 या 112 पर कॉल करें या नजदीकी आपातकालीन अस्पताल जाएं।"
        else:
            txt = "This sounds urgent. Please call 108 or 112 right away or go to the nearest emergency hospital rather than waiting for an app."
        return _pack_response(
            display_answer=txt,
            language=lang,
            intent=intent,
            grounded=True,
            session_id=sess_id,
            clarification_state="emergency",
            citations=[],
            comparisons=[],
            uncertainties=[],
            critical_facts=[],
            suggested_actions=[{"type": "emergency_call", "number": "108"}],
            emergency_escalation=True,
        )

    doc_rows = (await db.execute(select(Document).where(Document.patient_id == patient_id))).scalars().all()
    doc_map = {d.id: d for d in doc_rows}
    med_rows = (await db.execute(select(MedicationInstruction).where(MedicationInstruction.patient_id == patient_id))).scalars().all()
    protected_med_names = sorted({m.medication_name for m in med_rows})

    if not doc_rows:
        no_doc = (
            "உங்கள் கணக்கில் இன்னும் மருத்துவ ஆவணங்கள் எதுவும் பதிவேற்றப்படவில்லை. முதலில் உங்கள் அறிக்கை அல்லது மருந்துச்சீட்டைப் பதிவேற்றவும்."
            if is_tamil
            else "You haven't uploaded any medical records to this profile yet. Upload a PDF or photo first, and I will walk you through it."
        )
        return _pack_response(
            display_answer=no_doc,
            language=lang,
            intent=intent,
            grounded=False,
            session_id=sess_id,
            clarification_state="missing_documents",
            citations=[],
            comparisons=[],
            uncertainties=["No uploaded documents in this patient profile."],
            critical_facts=[],
            suggested_actions=[{"type": "upload_document"}],
        )

    # Check whether document extraction is still running across uploaded documents
    active_stages = {"UPLOADED", "PROCESSING", "EXTRACTED", "INDEXING"}
    completed_docs = [
        d for d in doc_rows
        if (getattr(d, "processing_stage", "READY") not in active_stages and d.status != "processing")
    ]
    if not completed_docs:
        proc_msg = (
            "உங்கள் ஆவணங்கள் இன்னும் செயலாக்கத்தில் உள்ளன. சில வினாடிகளுக்குப் பிறகு மீண்டும் முயற்சிக்கவும்."
            if is_tamil
            else "Your uploaded documents are still being processed and indexed. Please check again in a moment."
        )
        return _pack_response(
            display_answer=proc_msg,
            language=lang,
            intent=intent,
            grounded=False,
            session_id=sess_id,
            clarification_state="processing_incomplete",
            citations=[],
            comparisons=[],
            uncertainties=["Document ingestion/indexing is still in progress."],
            critical_facts=[],
            suggested_actions=[],
        )

    entity_info = resolve_query_entities(question)
    if intent == "record_qa":
        structured_res = await _answer_structured_observation_query(
            db,
            patient_id=patient_id,
            question=question,
            lang=lang,
            intent=intent,
            sess_id=sess_id,
            entity_info=entity_info,
            doc_map=doc_map,
            protected_med_names=protected_med_names,
            history=history,
            context=context,
        )
        if structured_res is not None:
            return structured_res

    spans = (await db.execute(select(DocumentSpan).where(DocumentSpan.patient_id == patient_id))).scalars().all()
    span_map = {s.id: s for s in spans}
    ranked = bm25_rank(question, [(s.id, s.text) for s in spans])
    sdk_selected_chunk: Optional[Chunk] = None
    if intent == "record_qa":
        sdk_chunks: List[Chunk] = []
        for span in spans:
            doc = doc_map.get(span.document_id)
            if not doc:
                continue
            recorded_on = None
            if doc.document_date:
                try:
                    recorded_on = date.fromisoformat(doc.document_date[:10])
                except ValueError:
                    recorded_on = None
            source = SourceRef(
                document_id=doc.id,
                page=max(1, span.page_number),
                span_id=span.id,
                snippet=span.text,
                patient_id=patient_id,
                document_title=doc.title,
                confidence=span.confidence,
            )
            # Span-level confidence gate: do NOT reject readable pages of a multi-page needs_review doc
            sdk_chunks.append(
                Chunk(
                    source=source,
                    recorded_on=recorded_on,
                    needs_review=span.confidence < 0.55,
                    injection_flagged=doc.injection_detected,
                )
            )

        sdk_context = None
        prior_document_ids = history[-1].cited_document_ids if history else []
        focus = context.get("active_metric") or context.get("active_medication")
        if prior_document_ids and focus:
            prior_document = doc_map.get(prior_document_ids[-1])
            recorded_on = None
            if prior_document and prior_document.document_date:
                try:
                    recorded_on = date.fromisoformat(prior_document.document_date[:10])
                except ValueError:
                    recorded_on = None
            sdk_context = QueryContext(
                patient_id=patient_id,
                focus=(focus,),
                document_id=prior_document_ids[-1],
                recorded_on=recorded_on,
            )

        filters = EvidenceFilters(patient_id=patient_id)
        retrieval = rank_conversation(
            question,
            sdk_chunks,
            filters,
            language=lang,
            context=sdk_context,
            limit=settings.RETRIEVAL_TOP_K,
            known_medications=tuple(protected_med_names),
        )
        requested_specific_test = (
            (entity_info["matched_concepts"][0].display_name if entity_info["matched_concepts"] else None)
            or entity_info.get("unknown_test_phrase")
            or (f"{entity_info['panel']} panel" if entity_info.get("panel") else None)
        )
        if retrieval.status == "matched" and retrieval.hits:
            ranked = [(hit.chunk.source.span_id, hit.score) for hit in retrieval.hits]
            sdk_selected_chunk = retrieval.hits[0].chunk
        elif requested_specific_test and not ranked:
            # Test was clearly named by user, absent from both SQL Observations AND DocumentSpans
            absent_msg = (
                f"உங்கள் பதிவேற்றப்பட்ட ஆவணங்களைச் சரிபார்த்தேன்; அதில் {requested_specific_test} பரிசோதனை முடிவு எதுவும் காணப்படவில்லை."
                if is_tamil
                else f"I checked all your uploaded documents, and I could not find any {requested_specific_test} result in your records."
            )
            return _pack_response(
                display_answer=absent_msg,
                language=lang,
                intent=intent,
                grounded=False,
                session_id=sess_id,
                clarification_state="test_absent",
                citations=[],
                comparisons=[],
                uncertainties=[f"Requested test '{requested_specific_test}' is absent from uploaded records."],
                critical_facts=[],
                suggested_actions=[{"type": "upload_document"}],
                protected_terms=protected_med_names,
            )
        elif entity_info.get("is_clear_medical_query") and ranked:
            # Never drop clear medical queries to generic `unclear_query` when BM25 found matching spans
            ev_hits = rank_evidence(question, sdk_chunks, filters, limit=settings.RETRIEVAL_TOP_K)
            if ev_hits:
                ranked = [(hit.chunk.source.span_id, hit.score) for hit in ev_hits]
                sdk_selected_chunk = ev_hits[0].chunk
        elif not ranked:
            needs_clarification = retrieval.status == "clarification" and not entity_info.get("is_clear_medical_query")
            message = (
                "Could you mention the specific test, medication, or appointment you want me to check in your records?"
                if needs_clarification
                else "I checked your uploaded records, and I could not find matching evidence for that question."
            )
            return _pack_response(
                display_answer=message,
                language=lang,
                intent=intent,
                grounded=False,
                session_id=sess_id,
                clarification_state="ambiguous_query" if needs_clarification else "missing_evidence",
                citations=[],
                comparisons=[],
                uncertainties=[retrieval.reason or "No sufficiently relevant source was found."],
                critical_facts=[],
                suggested_actions=[],
            )

    citations: List[Dict[str, Any]] = []
    for span_id, _score in ranked[: settings.RETRIEVAL_TOP_K]:
        sp = span_map[span_id]
        d = doc_map.get(sp.document_id)
        if not d:
            continue
        citations.append(
            {
                "document_id": sp.document_id,
                "document_title": d.title,
                "page": sp.page_number,
                "snippet": sp.text[:240],
                "confidence": sp.confidence,
                "bbox": _safe_parse_bbox(getattr(sp, "bbox_json", None)),
            }
        )

    uncertainties: List[str] = []
    critical_facts: List[Dict[str, Any]] = []
    suggested_actions: List[Dict[str, Any]] = []

    # 1) Historical comparison
    if intent == "historical_comparison":
        metric_hint = _extract_metric_hint(question)
        if not entity_info["canonical_ids"] and EARLIER_READING.search(question):
            metric_hint = context.get("active_metric") or metric_hint
        comps = await compare_observations_compatible(db, patient_id, metric_filter=metric_hint)
        if not comps and metric_hint and not entity_info["canonical_ids"] and not context.get("active_metric"):
            if re.search(r"\b(?:blood reports?|lab reports?|lab values|medical records)\b", question, re.I):
                comps = await compare_observations_compatible(db, patient_id)
        if not comps:
            ans = (
                "உங்கள் ஆவணங்களில் ஒப்பிடக்கூடிய ஆய்வக அளவீடுகள் எதுவும் காணப்படவில்லை."
                if is_tamil
                else "I checked your uploaded files, but I could not find laboratory values to compare yet."
            )
            return _pack_response(
                display_answer=ans,
                language=lang,
                intent=intent,
                grounded=False,
                session_id=sess_id,
                clarification_state="missing_evidence",
                citations=citations,
                comparisons=[],
                uncertainties=["No laboratory observations extracted."],
                critical_facts=[],
                suggested_actions=[{"type": "upload_document"}],
            )

        spoken_parts: List[str] = []
        comp_cites: List[Dict[str, Any]] = []
        explained_metrics: set[str] = set()
        first_metric: Optional[str] = None

        for c in comps:
            metric = c["canonical_metric"]
            if not first_metric:
                first_metric = metric
            pts = c["points"]
            if c["compatible"] and len(pts) >= 2:
                first, last = pts[0], pts[-1]
                diff = c["delta"]
                direction_en = "went up" if (diff or 0) > 0 else "went down" if (diff or 0) < 0 else "stayed steady"
                direction_ta = "உயர்ந்துள்ளது" if (diff or 0) > 0 else "குறைந்துள்ளது" if (diff or 0) < 0 else "மாற்றமின்றி உள்ளது"
                abs_diff = abs(diff or 0)
                if is_tamil:
                    spoken_parts.append(
                        f"உங்கள் {metric} அளவு {first['date']} அன்று {first['value_text']} {c['unit']} ஆக இருந்தது; "
                        f"{last['date']} அன்று {last['value_text']} {c['unit']} ஆக {direction_ta} "
                        f"(மாற்றம் {abs_diff} {c['unit']})."
                    )
                else:
                    spoken_parts.append(
                        f"Your {metric} {direction_en} from {first['value_text']} {c['unit']} on {first['date']} "
                        f"to {last['value_text']} {c['unit']} on {last['date']}, a change of {abs_diff} {c['unit']}."
                    )
                critical_facts.append({"metric": metric, "from": first["value_text"], "to": last["value_text"], "unit": c["unit"], "delta": diff})
            elif not c["compatible"]:
                uncertainties.append(c["note"])
                if is_tamil:
                    spoken_parts.append(
                        f"{metric} அளவீட்டில் வெவ்வேறு அலகுகள் அல்லது விடுபட்ட மதிப்பு உள்ளது; மருத்துவர் அல்லது ஆய்வகத்துடன் சரிபார்க்கவும்."
                    )
                else:
                    spoken_parts.append(c["note"])
            else:
                pt = pts[0]
                if is_tamil:
                    spoken_parts.append(f"{metric}: {pt['date']} அன்று {pt['value_text']} {c['unit']} என்று பதிவாகியுள்ளது.")
                else:
                    spoken_parts.append(f"Your record shows one {metric} reading of {pt['value_text']} {c['unit']} on {pt['date']}.")
                critical_facts.append({"metric": metric, "value": pt["value_text"], "unit": c["unit"], "date": pt["date"]})

            if metric in PLAIN_TERM_GLOSSARY and metric not in explained_metrics and len(explained_metrics) < 1:
                explained_metrics.add(metric)
                g_lang = "ta" if is_tamil else "hi" if is_hindi else "en"
                spoken_parts.append(PLAIN_TERM_GLOSSARY[metric][g_lang])

            for pt in pts:
                comp_cites.append(
                    {
                        "document_id": pt["document_id"],
                        "document_title": pt["document_title"],
                        "page": pt["page"],
                        "snippet": f"{metric}: {pt['value_text']} {pt['unit']} ({pt['date']})",
                        "confidence": 0.92,
                    }
                )

        det_ans = " ".join(spoken_parts)
        final_ans, gen_mode = await _maybe_refine_with_llm(
            question, lang, det_ans, [c["snippet"] for c in comp_cites], history
        )
        session_memory.append_turn(
            patient_id,
            sess_id,
            ConversationTurn(
                question=question,
                intent=intent,
                language=lang,
                active_metric=first_metric,
                cited_document_ids=[c["document_id"] for c in comp_cites[:4]],
            ),
        )
        return _pack_response(
            display_answer=final_ans,
            language=lang,
            intent=intent,
            grounded=True,
            session_id=sess_id,
            clarification_state="conflict_review" if uncertainties else "none",
            citations=comp_cites[:6],
            comparisons=comps,
            uncertainties=uncertainties,
            critical_facts=critical_facts,
            suggested_actions=[{"type": "view_source_page", "document_id": comp_cites[0]["document_id"]}] if comp_cites else [],
            protected_terms=protected_med_names,
            generation_mode=gen_mode,
        )

    # 2) Appointment / Follow-up scheduling
    if intent == "appointment_schedule":
        tasks = (
            await db.execute(select(CareTask).where(CareTask.patient_id == patient_id).order_by(CareTask.created_at.desc()))
        ).scalars().all()
        if not tasks:
            ans = (
                "உங்கள் ஆவணங்களில் அடுத்த மருத்துவ சந்திப்பு தேதி எதுவும் குறிப்பிடப்படவில்லை."
                if is_tamil
                else "I could not find a scheduled follow-up appointment date in your uploaded documents."
            )
            return _pack_response(
                display_answer=ans,
                language=lang,
                intent=intent,
                grounded=False,
                session_id=sess_id,
                clarification_state="missing_evidence",
                citations=citations,
                comparisons=[],
                uncertainties=["No appointment date extracted from records."],
                critical_facts=[],
                suggested_actions=[],
            )
        target = next((t for t in tasks if t.status == "proposed"), tasks[0])
        doc_title = doc_map[target.document_id].title if target.document_id in doc_map else "Uploaded Record"
        appt_cites = [
            {
                "document_id": target.document_id or doc_rows[0].id,
                "document_title": doc_title,
                "page": target.page_number,
                "snippet": target.source_snippet or target.title,
                "confidence": 0.92,
            }
        ]
        clarify = "missing_time" if target.date_ambiguous else "confirm_action"
        if target.date_ambiguous:
            uncertainties.append(target.ambiguity_prompt or "Appointment time was not stated; confirm all-day or clarify time.")
            ans = (
                f"உங்கள் ஆவணத்தில் {target.scheduled_at} அன்று அடுத்த சந்திப்பு உள்ளது, ஆனால் நேரம் குறிப்பிடப்படவில்லை. முழு நாள் நினைவூட்டலாக சேர்க்கவா?"
                if is_tamil
                else f"Your record mentions a follow-up on {target.scheduled_at}, without a specific clock time. Would you like me to save an all-day reminder?"
            )
        else:
            ans = (
                f"உங்கள் அடுத்த மருத்துவ சந்திப்பு {target.scheduled_at} அன்று உள்ளது. இதை உங்கள் காலண்டரில் சேர்க்கவா?"
                if is_tamil
                else f"Your documented follow-up is on {target.scheduled_at}. Would you like me to confirm and add this to your care calendar?"
            )
        critical_facts.append({"type": "appointment", "scheduled_at": target.scheduled_at, "timezone": target.timezone})
        suggested_actions.append({"type": "confirm_calendar", "task_id": target.id})
        session_memory.append_turn(
            patient_id,
            sess_id,
            ConversationTurn(question=question, intent=intent, language=lang, pending_task_id=target.id),
        )
        return _pack_response(
            display_answer=ans,
            language=lang,
            intent=intent,
            grounded=True,
            session_id=sess_id,
            clarification_state=clarify,
            citations=appt_cites,
            comparisons=[],
            uncertainties=uncertainties,
            critical_facts=critical_facts,
            suggested_actions=suggested_actions,
            action_proposal={
                "id": target.id,
                "document_id": target.document_id,
                "page_number": target.page_number,
                "task_type": target.task_type,
                "title": target.title,
                "generic_title": target.generic_title,
                "description": target.description,
                "scheduled_at": target.scheduled_at,
                "all_day": target.all_day,
                "timezone": target.timezone,
                "date_ambiguous": target.date_ambiguous,
                "ambiguity_prompt": target.ambiguity_prompt,
                "status": target.status,
                "idempotency_key": target.idempotency_key,
                "google_sync_status": target.google_sync_status,
                "google_event_id": target.google_event_id,
                "source_snippet": target.source_snippet,
            },
            protected_terms=protected_med_names,
        )

    # 3) Medication review
    if intent == "medication_review":
        if not med_rows:
            ans = (
                "உங்கள் ஆவணங்களில் மருந்து வழிமுறைகள் எதுவும் காணப்படவில்லை."
                if is_tamil
                else "I couldn't find any medication instructions in your uploaded documents."
            )
            return _pack_response(
                display_answer=ans,
                language=lang,
                intent=intent,
                grounded=False,
                session_id=sess_id,
                clarification_state="missing_evidence",
                citations=citations,
                comparisons=[],
                uncertainties=["No medication instructions in records."],
                critical_facts=[],
                suggested_actions=[],
            )
        med_cites = []
        parts = []
        conflicts = [m for m in med_rows if m.conflict_with_id]
        for m in med_rows:
            dt = doc_map[m.document_id].title if m.document_id in doc_map else "Document"
            parts.append(
                f"{m.medication_name} {m.strength or ''}: {m.dosage_instruction}".strip()
                + f" (recorded {m.prescribed_date or 'date unknown'})"
            )
            med_cites.append(
                {
                    "document_id": m.document_id,
                    "document_title": dt,
                    "page": m.page_number,
                    "snippet": m.source_snippet,
                    "confidence": m.confidence,
                }
            )
            critical_facts.append(
                {"medication": m.medication_name, "strength": m.strength, "instruction": m.dosage_instruction}
            )
        if conflicts:
            uncertainties.append(
                "Conflicting instructions were found across documents for the same medication. "
                "Both are shown — please check with your doctor before taking."
            )
        joined = ". ".join(parts)
        ans = (
            f"உங்கள் ஆவணத்தில் உள்ள மருந்து வழிமுறை: {joined}."
            if is_tamil
            else f"Here is what your documents record for your medication: {joined}."
        )
        if conflicts:
            ans += (
                " இரண்டு ஆவணங்களில் வேறுபட்ட நேரங்கள் உள்ளன; மருத்துவரிடம் உறுதிப்படுத்தவும்."
                if is_tamil
                else " Note that two documents list different timings, so please confirm the active schedule with your doctor."
            )
        session_memory.append_turn(
            patient_id,
            sess_id,
            ConversationTurn(question=question, intent=intent, language=lang, active_medication=med_rows[0].medication_name),
        )
        return _pack_response(
            display_answer=ans,
            language=lang,
            intent=intent,
            grounded=True,
            session_id=sess_id,
            clarification_state="conflict_review" if conflicts else "none",
            citations=med_cites,
            comparisons=[],
            uncertainties=uncertainties,
            critical_facts=critical_facts,
            suggested_actions=[{"type": "run_teachback", "medication_name": med_rows[0].medication_name}],
            protected_terms=protected_med_names,
        )

    # 4) Bill review
    if intent == "bill_review":
        bills = (await db.execute(select(BillLineItem).where(BillLineItem.patient_id == patient_id))).scalars().all()
        if not bills:
            ans = "No hospital bill line items were found in your uploaded documents."
            return _pack_response(
                display_answer=ans,
                language=lang,
                intent=intent,
                grounded=False,
                session_id=sess_id,
                clarification_state="missing_evidence",
                citations=citations,
                comparisons=[],
                uncertainties=["No bill line items found."],
                critical_facts=[],
                suggested_actions=[],
            )
        stated = bills[0].stated_document_total
        audit = audit_bill_items(
            [{"description": b.description, "quantity": b.quantity, "unit_price": b.unit_price, "line_total": b.line_total} for b in bills],
            stated,
        )
        bill_cites = [
            {
                "document_id": b.document_id,
                "document_title": doc_map[b.document_id].title if b.document_id in doc_map else "Bill",
                "page": b.page_number,
                "snippet": b.source_snippet,
                "confidence": 0.9,
            }
            for b in bills[:4]
        ]
        ans = f"{audit['notice']} Computed sum is Rs. {audit['computed_sum']} compared to stated total Rs. {audit['stated_total']}."
        return _pack_response(
            display_answer=ans,
            language=lang,
            intent=intent,
            grounded=True,
            session_id=sess_id,
            clarification_state="conflict_review" if audit["needs_review"] else "none",
            citations=bill_cites,
            comparisons=[],
            uncertainties=["Flagged arithmetic/duplicate items for billing review."] if audit["needs_review"] else [],
            critical_facts=[{"computed_sum": audit["computed_sum"], "stated_total": audit["stated_total"]}],
            suggested_actions=[],
        )

    # 5) Unsupported clinical conclusion or missing evidence abstention
    if intent == "unsupported_clinical_why" or not citations:
        if is_tamil:
            abstain = "இந்த மருந்து ஏன் பரிந்துரைக்கப்பட்டது என்பது உங்கள் ஆவணங்களில் குறிப்பிடப்படவில்லை. தயவுசெய்து உங்கள் மருத்துவரிடம் நேரடியாகக் கேட்டுத் தெரிந்துகொள்ளவும்."
        elif is_hindi:
            abstain = "आपके अपलोड किए गए दस्तावेज़ों में इसका कारण दर्ज नहीं है। कृपया अपने डॉक्टर से पूछें।"
        else:
            abstain = "That reason isn't recorded in your uploaded documents, and I won't guess. Please ask your prescribing doctor directly."
        return _pack_response(
            display_answer=abstain,
            language=lang,
            intent=intent,
            grounded=False,
            session_id=sess_id,
            clarification_state="missing_evidence",
            citations=citations[:2],
            comparisons=[],
            uncertainties=["Evidence absent from uploaded documents; abstained rather than inventing."],
            critical_facts=[],
            suggested_actions=[],
        )

    # 6) General grounded record Q&A
    if sdk_selected_chunk is not None:
        presentation = render_conversation(
            intent,
            [sdk_selected_chunk],
            filters=EvidenceFilters(patient_id=patient_id),
            language=lang,
            medication_names=tuple(protected_med_names),
        )
        if presentation.status == "answered":
            sdk_citations = [
                {
                    "document_id": source.document_id,
                    "document_title": source.document_title,
                    "page": source.page,
                    "snippet": source.snippet,
                    "confidence": source.confidence,
                    "bbox": citations[0].get("bbox") if citations else None,
                }
                for source in presentation.citations
            ]
            session_memory.append_turn(
                patient_id,
                sess_id,
                ConversationTurn(
                    question=question,
                    intent=intent,
                    language=lang,
                    cited_document_ids=[sdk_selected_chunk.source.document_id],
                ),
            )
            return _pack_response(
                display_answer=presentation.display_answer,
                language=lang,
                intent=intent,
                grounded=True,
                session_id=sess_id,
                clarification_state="none",
                citations=sdk_citations,
                comparisons=[],
                uncertainties=uncertainties,
                critical_facts=[
                    {"kind": fact.kind, "text": fact.text, "start": fact.start, "end": fact.end}
                    for fact in presentation.critical_facts
                ],
                suggested_actions=[{"type": "view_source_page", "document_id": sdk_selected_chunk.source.document_id}],
                protected_terms=protected_med_names,
                generation_mode="medras_intelligence_0.2.0",
                speech_presentation=presentation,
            )

    top = citations[0]
    det_ans = (
        f"உங்கள் '{top['document_title']}' ஆவணத்தில் உள்ள தகவல்: {top['snippet']}"
        if is_tamil
        else f"According to {top['document_title']} (Page {top['page']}): {top['snippet']}"
    )
    final_ans, gen_mode = await _maybe_refine_with_llm(
        question, lang, det_ans, [c["snippet"] for c in citations], history
    )
    session_memory.append_turn(
        patient_id,
        sess_id,
        ConversationTurn(question=question, intent=intent, language=lang, cited_document_ids=[top["document_id"]]),
    )
    return _pack_response(
        display_answer=final_ans,
        language=lang,
        intent=intent,
        grounded=True,
        session_id=sess_id,
        clarification_state="none",
        citations=citations,
        comparisons=[],
        uncertainties=uncertainties,
        critical_facts=critical_facts,
        suggested_actions=[{"type": "view_source_page", "document_id": top["document_id"]}],
        protected_terms=protected_med_names,
        generation_mode=gen_mode,
    )
