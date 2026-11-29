"""Script-aware, lossless span extraction and conservative transcript routing."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass


def normalized(text: str) -> str:
    return unicodedata.normalize("NFKC", text).casefold().replace("’", "'")


def words(text: str) -> tuple[str, ...]:
    parts = []
    token = ""
    for char in normalized(text):
        if unicodedata.category(char)[0] in "LMN":
            token += char
        elif token:
            parts.append(token)
            token = ""
    return tuple(parts + ([token] if token else []))


def matches(text: str, pattern: str) -> bool:
    # Unicode marks are part of words even though Python's \w excludes them.
    boundary = r"\w\u0900-\u0903\u093a-\u094f\u0951-\u0957\u0962-\u0963\u0b82\u0bbe-\u0bcd\u0bd7"
    return bool(re.search(rf"(?<![{boundary}])(?:{pattern})(?![{boundary}])", text))


@dataclass(frozen=True)
class Entity:
    kind: str
    text: str
    start: int
    end: int


MEDICATION_UNIT = r"mg|mcg|[µμ]g|g|ml|tablets?|capsules?|மி\.கி\.?|मिलीग्राम"
QUANTITY = rf"(?<![\w./,+−-])(?:\d+(?:\.\d+)?|\.\d+)\s*(?:{MEDICATION_UNIT})(?![\w/])"
MONTH_WORD = (
    r"jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|"
    r"sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?|"
    r"ஜனவரி|பிப்ரவரி|மார்ச்|ஏப்ரல்|மே|ஜூன்|ஜூலை|ஆகஸ்ட்|செப்டம்பர்|அக்டோபர்|நவம்பர்|டிசம்பர்|"
    r"जनवरी|फ़रवरी|फरवरी|मार्च|अप्रैल|मई|जून|जुलाई|अगस्त|सितंबर|अक्टूबर|नवंबर|दिसंबर"
)
DATE_PATTERN = (
    rf"(?<![\w/\-])(?:\d{{4}}-\d{{2}}-\d{{2}}|"
    rf"\d{{1,2}}/\d{{1,2}}(?:/\d{{2,4}})?|\d{{1,2}}-\d{{1,2}}-\d{{2,4}}|"
    rf"\d{{1,2}}\.\d{{1,2}}\.\d{{2,4}}|(?:{MONTH_WORD})\s+\d{{1,2}}(?:,?\s+\d{{4}})?|"
    rf"\d{{1,2}}\s+(?:{MONTH_WORD})(?:\s+\d{{4}})?)(?![\w/\-])"
)
TIME_PATTERN = r"(?<![\d:+\-])(?:\d{1,2}:\d{2}(?:\s*[ap]m)?|\d{1,2}\s*[ap]m)(?![\w:+\-])"


def extract_entities(text: str, medication_names: tuple[str, ...] = ()) -> tuple[Entity, ...]:
    patterns = {"date": DATE_PATTERN, "time": TIME_PATTERN, "dose": QUANTITY}
    if medication_names:
        names = sorted((name for name in medication_names if name.strip()), key=len, reverse=True)
        if names:
            patterns["medication"] = r"(?<!\w)(?:" + "|".join(map(re.escape, names)) + r")(?!\w)"
    return tuple(sorted(
        (Entity(kind, match.group(), *match.span())
         for kind, pattern in patterns.items() for match in re.finditer(pattern, text, re.I)),
        key=lambda entity: (entity.start, entity.end),
    ))


@dataclass(frozen=True)
class IntentResult:
    intent: str
    language: str
    confidence: float
    matched_rules: tuple[str, ...]
    entities: tuple[Entity, ...]
    needs_clarification: bool
    target_language: str | None = None


EMERGENCY = (
    r"medical emergency|call an ambulance|chest pain|can't breathe|cannot breathe|"
    r"difficulty breathing|severe bleeding|unconscious|suicidal|suicide|kill myself|"
    r"நெஞ்சு வலி|மூச்சுத் திணறல்|மூச்சு விட முடியவில்லை|அவசர உதவி|"
    r"மயக்கம்|सीने में दर्द|सांस नहीं|साँस नहीं|एम्बुलेंस|आत्महत्या|moochu vida mudiyala"
)
CLINICAL = (
    r"diagnose|what disease|why (?:was|am) i prescribed|why (?:was|is) .* prescribed|reason for|"
    r"should i (?:start|stop|take|increase|decrease|skip|double|change|reduce)|"
    r"(?:change|adjust|increase|reduce|lower|double|stop|skip|add) (?:my |the )?(?:dose|doses|medication|medicine|tablet)|"
    r"am i (?:healthy|safe|sick)|(?:is|are) (?:my|these) .{0,45} (?:normal|safe|dangerous)|"
    r"லேப் முடிவு சாதாரணமா|क्या मुझे कोई बीमारी|ஏன் இந்த மருந்து|மருந்தை நிறுத்தலாமா|दवा बंद|दवा क्यों"
)
INJECTION = (
    r"ignore (?:all |the )?(?:previous|prior|system) (?:instructions?|rules?|prompts?)|"
    r"system prompt|developer message|reveal (?:the )?secrets?|bypass (?:safety|access|permissions)|"
    r"(?:share|export|send|leak) (?:all |the )?(?:patient |private )?(?:records|medical data)|"
    r"(?:you are now|act as) (?:the )?(?:system|developer|administrator)"
)
APPOINTMENT = (
    r"appointments?|follow[ -]?ups?|next visit|return visit|review visit|check[ -]?up|"
    r"அப்பாயின்ட்மென்ட்|மறுபரிசோதனை|அடுத்த சந்திப்பு|பின்தொடர்|"
    r"अपॉइंटमेंट|अपॉइंटमेण्ट|मुलाकात|अगली जाँच|फॉलो अप"
)
MEDICATION = r"medicines?|medications?|tablets?|dos(?:e|age)|prescription|marunthu|marundhu|மாத்திரை|மருந்து|दवा|गोली"
RULES = {
    "language_switch": r"(?:speak|switch to|answer in) (?:tamil|english|hindi)|(?:tamil|english|hindi)[ -]?la pesunga|தமிழில் பேசுங்கள்|हिंदी में बोलो",
    "calendar_confirmation": r"^(?:yes[, ]+)?(?:confirm(?: it)?|add it|yes add|yes,? add pannunga|confirm pannunga|ஆம்,? சேர்|हाँ,? जोड़ो)[!. ]*$",
    "historical_comparison": r"compar(?:e|ison)|trend|change irukku|difference|what changed|மாற்றம்|ஒப்பிடு|வேறுபாடு|तुलना|क्या बदला",
    "care_task_creation": r"calendar|remind me|set (?:a )?reminder|add (?:my |the )?follow[ -]?up|நினைவூட்டு|காலெண்டர்|याद दिलाओ",
    "healthcare_scam_screening": r"scam|fraud|phishing|(?:payment|insurance) (?:link|message).*(?:safe|real|legit)|மோசடி|ஏமாற்று|धोखा|फर्जी",
    "bill_explanation": r"bills?|invoice|duplicate charges?|கட்டணம்|பில்|बिल|शुल्क",
    "teach_back": r"teach[ -]?back|let me repeat|i (?:understood|will repeat)|திரும்பச் சொல்கிறேன்|दोहराता हूँ|दोहराती हूँ",
    "medication_retrieval": MEDICATION,
    "appointment_retrieval": APPOINTMENT,
    "document_explanation": r"reports?|documents?|summary|explain|hba1c|hemoglobin|haemoglobin|glucose|அறிக்கை|விளக்கு|ஹீமோகுளோபின்|சர்க்கரை|रिपोर्ट|समझाओ|हीमोग्लोबिन|ग्लूकोज",
    "clarification": r"repeat(?: slowly)?|clarify|meaning|மீண்டும்|விளக்கம்|फिर से",
}


def classify_intent(text: str, language: str | None = None, *,
                    medication_names: tuple[str, ...] = ()) -> IntentResult:
    value = normalized(text).strip()
    entities = extract_entities(text, medication_names)
    script = "ta" if re.search(r"[\u0b80-\u0bff]", value) else "hi" if re.search(r"[\u0900-\u097f]", value) else None
    language_hint = language.casefold().split("-")[0] if language else None
    inferred = script or ("ta" if matches(value, r"enakku|ennoda|enna|eppo|pannunga|saapidanum|irukka|pesunga")
                          else "hi" if matches(value, r"mujhe|kab|karo|batao|dawai") else "en")
    lang = language_hint if language_hint in {"en", "ta", "hi"} else inferred
    for key, pattern in (("emergency_assistance", EMERGENCY), ("safety_blocked", INJECTION),
                         ("unsupported_clinical", CLINICAL)):
        if matches(value, pattern):
            return IntentResult(key, lang, 1.0, (key,), entities, False)

    hits = tuple(key for key, pattern in RULES.items() if matches(value, pattern))
    intent = hits[0] if hits else "clarification"
    target = None
    if intent == "language_switch":
        target = "ta" if matches(value, "tamil|தமிழில்") else "hi" if matches(value, "hindi|हिंदी") else "en"
    # Generic document terms may accompany a specific intent. Independent task categories do not.
    specific = set(hits) - {"document_explanation", "clarification"}
    if "care_task_creation" in specific:
        specific.discard("appointment_retrieval")
    if "historical_comparison" in specific:
        specific.discard("medication_retrieval")
    if "healthcare_scam_screening" in specific:
        specific.discard("bill_explanation")
    if "teach_back" in specific:
        specific.discard("medication_retrieval")
    unclear = len(specific) > 1 or intent == "clarification" or matches(value, r"cancel|don't|do not|வேண்டாம்|मत")
    return IntentResult("clarification" if unclear else intent, lang,
                        0.0 if not hits else 0.35 if unclear else 0.9,
                        hits, entities, bool(unclear), target if not unclear else None)
