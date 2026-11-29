"""Deterministic dialogue from exact, patient-scoped source text."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Literal, Sequence

from .evidence import Chunk, EvidenceFilters, SourceRef, in_scope, safe_chunk
from .extraction import extract_appointment
from .nlp import APPOINTMENT, MEDICATION, Entity, extract_entities, matches, normalized
from .teachback import ExpectedInstruction, TeachbackResult, verify_teachback

ResponseStatus = Literal["answered", "clarification", "abstained"]
CLINICAL_UNITS = {
    "mg/dL": "milligrams per decilitre", "mg/dl": "milligrams per decilitre",
    "g/dL": "grams per decilitre", "g/dl": "grams per decilitre",
    "mmol/L": "millimoles per litre", "mIU/L": "milli-international units per litre",
    "U/L": "units per litre", "mg/L": "milligrams per litre",
}
ANALYTES = (
    r"serum creatinine|creatinine|கிரியாட்டினின்|क्रिएटिनिन|HbA1c|ha?emoglobin|Hgb|"
    r"ஹீமோகுளோபின்|हीमोग्लोबिन|(?:fasting |postprandial )?(?:blood glucose|blood sugar|glucose)|"
    r"இரத்தச் சர்க்கரை|சர்க்கரை|रक्त शर्करा|ग्लूकोज|TSH|total cholesterol|platelets|potassium|sodium"
)
LAB_LINE = re.compile(
    rf"(?:(?i:Lab report)\s*:\s*)?(?P<name>(?i:{ANALYTES}))(?:\s*[:=]\s*|\s+)"
    rf"(?P<value>[+\-−]?(?:\d+(?:\.\d+)?|\.\d+))\s*(?P<unit>{'|'.join(map(re.escape, CLINICAL_UNITS))}|%)\s*\.?"
)
ABBREVIATION = re.compile(r"(?:\b(?:Dr|Mr|Mrs|Ms|St|No|Fig|p|p\.m|a\.m|e\.g|i\.e|Rs)\.|\b[A-Z]\.)$", re.I)
UNSPEAKABLE = re.compile(r"https?://|www\.|[<>]|[\u202a-\u202e\u2066-\u2069]", re.I)
APPOINTMENT_INTENTS = {"appointment_retrieval", "appointment_schedule", "care_task_creation"}
MEDICATION_INTENTS = {"medication_review", "medication_retrieval"}
RECORD_INTENTS = {"record_qa", "document_explanation"}
KIND_GROUPS = (
    (APPOINTMENT_INTENTS, {"appointment", "followup", "follow_up"}),
    (MEDICATION_INTENTS, {"medication", "prescription", "medication_instruction"}),
    (RECORD_INTENTS, {"chunk", "observation", "lab_report", "discharge_summary"}),
)
PHRASES = {
    "en-IN": {
        "lab": "Your report lists {name} at {value} {unit}.",
        "appointment": "Your follow-up is listed for {day}{clock}.",
        "at": " at {clock}",
        "quote": "Here’s the line from your record.",
        "medicine": "Here’s the confirmed instruction from your record.",
        "missing_clock": "The time isn’t listed.",
        "review": "I can’t confirm the details from this record. Can we check the original?",
        "missing": "I couldn’t verify that in the records I have.",
        "decimal": "point", "minus": "minus", "plus": "plus", "zero": "0", "percent": "per cent",
    },
    "ta-IN": {
        "lab": "உங்க ரிப்போர்ட்ல {name} அளவு {value} {unit} என்று இருக்கு.",
        "appointment": "உங்க சந்திப்பு {day}{clock} என்று இருக்கு.",
        "at": ", நேரம் {clock}",
        "quote": "உங்க ஆவணத்துல இந்த வரி இருக்கு.",
        "medicine": "உறுதி செய்த மருந்து வழிமுறை ஆவணத்துல இப்படி இருக்கு.",
        "missing_clock": "நேரம் குறிப்பிடல.",
        "review": "இந்த விவரத்தை உறுதி செய்ய முடியல. அசல் ஆவணத்தைப் பார்க்கலாமா?",
        "missing": "உங்க ஆவணங்கள்ல இதை உறுதி செய்ய முடியல.",
        "decimal": "புள்ளி", "minus": "மைனஸ்", "plus": "பிளஸ்", "zero": "0", "percent": "சதவீதம்",
    },
    "ta-mixed": {
        "lab": "உங்க report-ல {name} result {value} {unit} என்று இருக்கு.",
        "appointment": "உங்க follow-up {day}{clock} என்று இருக்கு.",
        "at": ", time {clock}",
        "quote": "உங்க record-ல இந்த வரி இருக்கு.",
        "medicine": "உறுதி செய்த medicine instruction record-ல இப்படி இருக்கு.",
        "missing_clock": "Time குறிப்பிடல.",
        "review": "இந்த detail-ஐ confirm பண்ண முடியல. Original record-ஐ பார்க்கலாமா?",
        "missing": "உங்க records-ல இதை உறுதி செய்ய முடியல.",
        "decimal": "புள்ளி", "minus": "மைனஸ்", "plus": "பிளஸ்", "zero": "0", "percent": "சதவீதம்",
    },
    "hi-IN": {
        "lab": "आपकी रिपोर्ट में {name} का मान {value} {unit} दर्ज है।",
        "appointment": "आपका फ़ॉलो-अप {day}{clock} के लिए दर्ज है।",
        "at": ", समय {clock}",
        "quote": "आपके रिकॉर्ड में यह लिखा है।",
        "medicine": "दवा के लिए आपके रिकॉर्ड में यह पुष्टि किया हुआ निर्देश है।",
        "missing_clock": "समय दर्ज नहीं है।",
        "review": "इस रिकॉर्ड से मैं इसकी पुष्टि नहीं कर पा रहा हूँ। क्या हम मूल दस्तावेज़ देख सकते हैं?",
        "missing": "आपके रिकॉर्ड में इसकी पुष्टि नहीं हो सकी।",
        "decimal": "दशमलव", "minus": "माइनस", "plus": "प्लस", "zero": "0", "percent": "प्रतिशत",
    },
}


@dataclass(frozen=True)
class ConversationResponse:
    status: ResponseStatus
    language: str
    display_answer: str
    speakable_answer: str
    speech_segments: tuple[str, ...]
    pronunciation_terms: tuple[str, ...] = ()
    citations: tuple[SourceRef, ...] = ()
    critical_facts: tuple[Entity, ...] = ()
    reason: str | None = None

    @property
    def answer(self) -> str:
        return self.display_answer

    @property
    def spoken_summary(self) -> str:
        return self.speakable_answer


@dataclass(frozen=True)
class ConversationCheck:
    accepted: bool
    status: ResponseStatus
    violations: tuple[str, ...]
    citations: tuple[SourceRef, ...]


def response_locale(language: str) -> str:
    lang = language.strip().lower().replace("_", "-")
    if lang in {"ta-mixed", "ta-en", "ta-latn", "tanglish"}:
        return "ta-mixed"
    if lang.split("-")[0] == "ta":
        return "ta-IN"
    if lang.split("-")[0] == "hi":
        return "hi-IN"
    return "en-IN"


def segment_speech(text: str, protected_phrases: Sequence[str] = ()) -> tuple[str, ...]:
    """Split at sentence boundaries and retain complete labels, decimal values and timezones."""
    protected = [(match.start(), match.end())
                 for phrase in protected_phrases if phrase
                 for match in re.finditer(re.escape(phrase), text, flags=re.I)]
    boundaries = set()
    for match in re.finditer(r"[.!?।！？](?=\s|$)|\r?\n", text):
        start, end = match.span()
        if any(left <= start < right for left, right in protected):
            continue
        if match.group() == "." and ABBREVIATION.search(text[max(0, start - 10):end]):
            continue
        boundaries.add(end)
    segments = []
    left = 0
    for right in sorted(boundaries | {len(text)}):
        if value := text[left:right].strip():
            segments.append(value)
        left = right
    return tuple(segments)


def _number_for_speech(value: str, phrases: dict[str, str]) -> str:
    sign = {"−": "minus", "-": "minus", "+": "plus"}.get(value[0])
    magnitude = value[1:] if sign else value
    whole, point, fraction = magnitude.partition(".")
    speech = f"{whole or phrases['zero']} {phrases['decimal']} {' '.join(fraction)}" if point else whole
    return f"{phrases[sign]} {speech}" if sign else speech


def _present(status: ResponseStatus, locale: str, display: str, speech: str | None = None, *,
             reason: str | None = None, citations: tuple[SourceRef, ...] = (),
             facts: tuple[Entity, ...] = (), terms: tuple[str, ...] = ()) -> ConversationResponse:
    spoken = speech if speech is not None else display
    return ConversationResponse(status, locale, display, spoken,
                                segment_speech(spoken, terms + tuple(fact.text for fact in facts)),
                                terms, citations, facts, reason)


def render_conversation(intent: str, evidence: Sequence[Chunk], *, filters: EvidenceFilters,
                        language: str = "en-IN", medication_names: tuple[str, ...] = ()
                        ) -> ConversationResponse:
    """Render one selected claim. Evidence must be explicitly chosen by upstream retrieval."""
    locale = response_locale(language)
    phrases = PHRASES[locale]
    kinds = next((kinds for intents, kinds in KIND_GROUPS if intent in intents), None)
    if kinds is None:
        return _present("abstained", locale, phrases["missing"], reason="unsupported_intent")
    scoped = [chunk for chunk in evidence if in_scope(chunk, filters) and chunk.kind in kinds]
    safe = [chunk for chunk in scoped if safe_chunk(chunk)
            and chunk.source.confidence is not None
            and chunk.source.confidence >= max(.75, filters.minimum_source_confidence)
            and len(chunk.source.snippet) <= 600
            and not UNSPEAKABLE.search(chunk.source.snippet)
            and not any(unicodedata.category(c) in {"Cc", "Cf"} and c not in "\t\n\r"
                        for c in chunk.source.snippet)]
    refs = tuple(chunk.source for chunk in safe)
    if not scoped:
        return _present("abstained", locale, phrases["missing"], reason="no_scoped_evidence")
    if len(scoped) != 1 or len(safe) != 1:
        return _present("clarification", locale, phrases["review"], reason="conflicting_or_unverified_evidence",
                        citations=refs)
    chunk = safe[0]
    source = chunk.source
    quote = source.snippet
    facts = extract_entities(quote, medication_names)
    if intent in APPOINTMENT_INTENTS:
        appointment = extract_appointment(source)
        if appointment.status != "resolved" or appointment.date_entity is None:
            return _present("clarification", locale, phrases["review"], reason="appointment_date_unresolved",
                            citations=refs)
        clock = ""
        if appointment.time_entity:
            raw_clock = quote[appointment.time_entity.start:].strip().removesuffix(".")
            clock = phrases["at"].format(clock=raw_clock)
            if appointment.timezone != "asia/kolkata":
                return _present("clarification", locale, phrases["review"], reason="appointment_timezone_unresolved",
                                citations=refs)
        reminder = "" if clock else " " + phrases["missing_clock"]
        text = phrases["appointment"].format(day=appointment.date_entity.text, clock=clock) + reminder
        return _present("answered", locale, text, citations=refs, facts=facts,
                        reason=None if clock else "appointment_time_missing")
    if intent in MEDICATION_INTENTS:
        names = tuple(dict.fromkeys(fact.text for fact in facts if fact.kind == "medication"))
        if not chunk.confirmed or len(names) != 1 or "\n" in quote.strip():
            return _present("clarification", locale, phrases["review"], reason="medication_source_unresolved",
                            citations=refs)
        # Keep the clinician's original wording, including timing and a possible negative instruction.
        display = f"{phrases['medicine']}\n{quote.strip()}"
        return _present("answered", locale, display, citations=refs, facts=facts, terms=names)

    match = LAB_LINE.fullmatch(quote.strip())
    if not match:
        if (chunk.kind == "observation" or any(e.kind in {"dose", "medication"} for e in facts)
                or matches(normalized(quote), APPOINTMENT + "|" + MEDICATION)):
            return _present("clarification", locale, phrases["review"], reason="unrecognised_critical_format",
                            citations=refs)
        return _present("answered", locale, f"{phrases['quote']}\n{quote.strip()}",
                        citations=refs, facts=facts)
    fields = match.groupdict()
    offset = len(quote) - len(quote.lstrip())
    labs = tuple(Entity(key, fields[key], offset + match.start(key), offset + match.end(key))
                 for key in ("name", "value", "unit"))
    display = phrases["lab"].format(**fields)
    speech = phrases["lab"].format(name=fields["name"], value=_number_for_speech(fields["value"], phrases),
                                   unit=CLINICAL_UNITS.get(fields["unit"], phrases["percent"]))
    return _present("answered", locale, display, speech, citations=refs, facts=labs, terms=(fields["name"],))


def validate_conversation_text(display_answer: str, speakable_answer: str, evidence: Sequence[Chunk], *,
                               intent: str, filters: EvidenceFilters, language: str = "en-IN",
                               medication_names: tuple[str, ...] = (),
                               speech_segments: Sequence[str] | None = None) -> ConversationCheck:
    """Accept only the vetted renderings for the exact source, intent and locale."""
    trusted = render_conversation(intent, evidence, filters=filters, language=language,
                                  medication_names=medication_names)
    violations = []
    if display_answer.strip() != trusted.display_answer:
        violations.append("display_not_evidence_preserving")
    if speakable_answer.strip() != trusted.speakable_answer:
        violations.append("speech_not_evidence_preserving")
    if speech_segments is not None and tuple(speech_segments) != trusted.speech_segments:
        violations.append("segments_not_evidence_preserving")
    status = "clarification" if violations else trusted.status
    return ConversationCheck(not violations, status, tuple(violations), trusted.citations)


TEACHBACK_TEXT = {
    "en-IN": ("That matches the recorded instruction.", "Part of that matches. Let’s check the full instruction.",
              "That detail is different from what the record says.", "Could you say that again?",
              "The instruction needs to be checked with your clinician."),
    "ta-IN": ("நீங்க சொன்னது ஆவணத்துல இருக்கிற மாதிரியே இருக்கு.", "நீங்க சொன்னதுல ஒரு பகுதி சரி. முழு வழிமுறையையும் பார்க்கலாம்.",
              "நீங்க சொன்ன ஒரு விவரம் ஆவணத்துல இருக்கிறதிலிருந்து வேறுபடுது.", "இன்னொரு தடவை சொல்ல முடியுமா?",
              "இந்த வழிமுறையை உங்க மருத்துவரிடம் உறுதி பண்ணிக்கலாம்."),
    "ta-mixed": ("நீங்க சொன்னது record-ல இருக்கிற மாதிரியே இருக்கு.", "ஒரு பகுதி match ஆகுது. முழு instruction-ஐ பார்க்கலாம்.",
                 "ஒரு detail record-ல இருக்கிறதோட match ஆகல.", "இன்னொரு தடவை சொல்ல முடியுமா?",
                 "இந்த instruction-ஐ உங்க மருத்துவரிடம் confirm பண்ணிக்கலாம்."),
    "hi-IN": ("आपने वही बताया जो रिकॉर्ड में लिखा है।", "कुछ बातें सही हैं। चलिए पूरा निर्देश देखते हैं।",
              "आपने जो बताया, उसका एक हिस्सा रिकॉर्ड से अलग है।", "क्या आप फिर से बता सकते हैं?",
              "इस निर्देश की पुष्टि अपने डॉक्टर से करें।"),
}
TEACHBACK_STATUS = ("correct", "partially_correct", "incorrect", "ambiguous",
                    "professional_clarification_required")


@dataclass(frozen=True)
class TeachbackConversation:
    assessment: TeachbackResult
    presentation: ConversationResponse


def render_teachback(instruction: ExpectedInstruction, response: str, language: str = "en-IN", *,
                     transcript_confidence: float | None = None, transcript_confirmed: bool = False,
                     related: Sequence[ExpectedInstruction] = ()) -> TeachbackConversation:
    assessment = verify_teachback(instruction, response, language, transcript_confidence=transcript_confidence,
                                  transcript_confirmed=transcript_confirmed, related=related)
    locale = response_locale(language)
    index = TEACHBACK_STATUS.index(assessment.status)
    summary = TEACHBACK_TEXT[locale][index]
    status: ResponseStatus = "answered" if index < 3 else "clarification"
    terms = ()
    if status == "answered":
        summary += "\n" + instruction.source.snippet.strip()
        terms = (instruction.medication,) if instruction.medication else ()
    presentation = _present(status, locale, summary, reason=assessment.reason,
                            citations=assessment.sources, terms=terms)
    return TeachbackConversation(assessment, presentation)
