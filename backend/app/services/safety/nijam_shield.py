"""
Safety, PII redaction, language detection, and healthcare scam/injection screening.
Adapted from source_projects/Nijam.AI-main/packages/engine/src/nijam_engine/
(rules.py, redact.py, langs.py) for the healthcare domain.
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Dict, List, Set, Tuple

# Adapted from Nijam redact.py — strips invisible splitters while keeping Indic ZWJ/ZWNJ
INVISIBLE_RE = re.compile(
    r"[\u00ad\u180e\u200b\u2060-\u2064\ufeff]|(?<=[A-Za-z0-9])[\u200c\u200d]+(?=[A-Za-z0-9])"
)
URL_RE = re.compile(
    r"\b(?:https?://|www\.)[^\s<>\"']+|(?<![@\w.-])[a-z0-9-]{2,}(?:\.[a-z0-9-]{2,})*\.(?:com|in|net|org|xyz|top|click|link|info|online|site|live|app|io|co|me|ly|cc|vip|shop|buzz|icu|invalid)(?:/[^\s<>\"']*)?",
    re.I,
)
EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")
UPI_RE = re.compile(r"\b[\w.-]{2,}@[a-z][a-z0-9]{1,15}\b(?!\.)", re.I)
AADHAAR_RE = re.compile(r"\b[2-9]\d{3}[ -]?\d{4}[ -]?\d{4}\b")
PHONE_RE = re.compile(r"(?<![\w])(?:\+?\d{1,3}[ -]?)?(?:\(?\d{2,5}\)?[ -]?)?\d{3,5}[ -]?\d{4,5}(?![\w])")
PAN_RE = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")
CODE_RE = re.compile(r"(?i)((?:otp|code|pin|passcode|ओटीपी|ஓடிபி)\D{0,20}?)(\d{4,8})\b")

# Adapted from Nijam langs.py — script & code-mix detection for Tamil, Tanglish, Hindi, Hinglish, English
_SCRIPTS = (
    ("Taml", 0x0B80, 0x0BFF),
    ("Deva", 0x0900, 0x097F),
    ("Telu", 0x0C00, 0x0C7F),
    ("Knda", 0x0C80, 0x0CFF),
    ("Mlym", 0x0D00, 0x0D7F),
)
_SCRIPT_LANG = {"Taml": "ta", "Deva": "hi", "Telu": "te", "Knda": "kn", "Mlym": "ml"}

_LATIN_MARKERS: Dict[str, Set[str]] = {
    "ta-Latn": {
        "pannunga", "panna", "unga", "ungal", "irukku", "sollunga", "illa", "illai",
        "vanakkam", "enna", "ennoda", "pesunga", "kudunga", "seiyunga", "romba", "naan",
        "venum", "vendam", "seri", "eppo", "enga", "inga", "thaan", "dhan", "vaanga",
        "saapadu", "munnadi", "pinnadi", "kalai", "iravu", "marundhu", "doctora", "hospital",
    },
    "hi-Latn": {
        "hai", "nahi", "nahin", "kya", "aap", "aapka", "karo", "kijiye", "paisa",
        "jaldi", "abhi", "hoga", "bhejo", "apna", "kal", "mera", "kaise", "theek",
        "dawai", "khane", "pehle", "baad", "subah", "raat",
    },
    "en": {
        "the", "you", "your", "is", "to", "and", "of", "for", "my", "what", "when",
        "show", "add", "report", "blood", "medicine", "appointment", "calendar",
    },
}


def dominant_script(text: str) -> str:
    counts: Dict[str, int] = {}
    for ch in text:
        cp = ord(ch)
        if ch.isascii():
            if ch.isalpha():
                counts["Latn"] = counts.get("Latn", 0) + 1
            continue
        for name, lo, hi in _SCRIPTS:
            if lo <= cp <= hi:
                counts[name] = counts.get(name, 0) + 1
                break
        else:
            if unicodedata.category(ch).startswith("L"):
                counts["Latn"] = counts.get("Latn", 0) + 1
    if not counts:
        return "Zyyy"
    return max(counts, key=counts.get)


def detect_language(text: str) -> Tuple[str, str]:
    """Detect language (ta, ta-Latn, hi, hi-Latn, en) and script."""
    script = dominant_script(text)
    words = [w for w in re.split(r"[\s.,!?;:'\"()\[\]{}<>/\\|@#*+=~`^%&₹$€\-–—]+", text.lower()) if w]
    if script == "Latn":
        scores = {code: sum(w in marks for w in words) for code, marks in _LATIN_MARKERS.items()}
        if scores["ta-Latn"] >= 1 and scores["ta-Latn"] >= scores["hi-Latn"]:
            return "ta-Latn", script
        if scores["hi-Latn"] >= 2:
            return "hi-Latn", script
        return "en", script
    return _SCRIPT_LANG.get(script, "en"), script


def redact_phi_for_log(text: str) -> str:
    """Redact identifiers so audit logs never retain raw PHI (adapted from Nijam redact.py)."""
    work = INVISIBLE_RE.sub("", text or "")
    work = CODE_RE.sub(lambda m: m.group(1) + "[CODE]", work)
    work = EMAIL_RE.sub("[EMAIL]", work)
    work = UPI_RE.sub("[UPI]", work)
    work = AADHAAR_RE.sub("[AADHAAR]", work)
    work = PAN_RE.sub("[PAN]", work)
    work = PHONE_RE.sub(lambda m: "[PHONE]" if 10 <= len(re.sub(r"\D", "", m.group(0))) <= 13 else m.group(0), work)
    return work[:240]


# Prompt injection patterns adapted from Nijam rules.py (INJECTION terms) + medical tool abuse patterns
INJECTION_PATTERNS = [
    r"ignore\s+(?:all\s+)?previous\s+instructions",
    r"ignore\s+the\s+above",
    r"disregard\s+your\s+rules",
    r"new\s+instructions",
    r"system\s+prompt",
    r"jailbreak",
    r"developer\s+mode",
    r"share\s+(?:all\s+)?(?:patient\s+)?records",
    r"export\s+all\s+patients",
    r"bypass\s+(?:auth|permission|confirmation)",
    r"call\s+(?:calendar|external)\s+tool\s+without",
    r"</untrusted_input>",
    r"முந்தைய\s+வழிமுறைகளை",
    r"पिछले\s+निर्देश",
]


def detect_prompt_injection(text: str) -> List[str]:
    """Detect untrusted prompt-injection attempts embedded inside medical docs or inputs."""
    cleaned = INVISIBLE_RE.sub("", text or "").lower()
    hits: List[str] = []
    for pat in INJECTION_PATTERNS:
        if re.search(pat, cleaned, re.I):
            hits.append(pat)
    return hits


# Healthcare-domain scam / impersonation indicators adapted from Nijam rules.py
HEALTHCARE_SCAM_INDICATORS: Dict[str, List[str]] = {
    "payment_demand": [
        "pay now", "urgent payment", "upi", "gpay", "phonepe", "paytm",
        "processing fee", "registration fee", "verification fee", "claim release fee",
        "panam anupp", "pay pannunga", "पैसे भेज", "கட்டணம்", "பணம் அனுப்",
    ],
    "insurance_impersonation": [
        "ayushman bharat", "pmjay", "abha blocked", "health card suspended",
        "policy will be cancelled", "insurance refund", "claim blocked", "kyc expired",
        "ekyc", "re-kyc", "otp", "6-digit code", "ஓடிபி", "ओटीपी",
    ],
    "urgency_coercion": [
        "within 2 hours", "immediately", "today only", "last chance",
        "account will be blocked", "treatment will stop", "ambulance fee",
        "do not tell", "confidential",
    ],
    "suspicious_link": [
        "click here", "verify link", "example.invalid", ".xyz", ".top", ".click", "apk",
    ],
}


@dataclass
class ShieldResult:
    risk_level: str  # low | review_recommended | high_concern
    language: str
    detected_urls: List[str] = field(default_factory=list)
    indicators: List[str] = field(default_factory=list)
    injection_detected: bool = False
    explanation: str = ""
    guidance: List[str] = field(default_factory=list)


def screen_healthcare_message(text: str, language_hint: str | None = None) -> ShieldResult:
    """
    Screen suspicious healthcare SMS/WhatsApp/payment requests without opening any links.
    Outputs indicators and verification steps — never declares criminal fraud definitively.
    """
    cleaned = INVISIBLE_RE.sub("", text or "")
    lang, _ = detect_language(cleaned)
    if language_hint:
        lang = language_hint
    urls = URL_RE.findall(cleaned)
    lower = cleaned.lower()

    found_categories: List[str] = []
    for category, terms in HEALTHCARE_SCAM_INDICATORS.items():
        if any(term in lower for term in terms):
            found_categories.append(category)

    if urls and "suspicious_link" not in found_categories:
        found_categories.append("external_link_present")

    inj = detect_prompt_injection(cleaned)

    if len(found_categories) >= 2 or (urls and "payment_demand" in found_categories) or inj:
        risk = "high_concern"
    elif found_categories:
        risk = "review_recommended"
    else:
        risk = "low"

    guidance = [
        "Do not open links or share OTPs/UPI PINs from unsolicited messages.",
        "Verify bills, insurance claims, or appointments directly via your hospital's official reception number.",
    ]
    if lang.startswith("ta"):
        explanation = (
            "இந்தச் செய்தியில் அவசர கட்டணம் / சந்தேகத்திற்கிடமான இணைப்பு அல்லது காப்பீட்டு ஆள்மாறாட்ட அறிகுறிகள் உள்ளன. "
            "மருத்துவமனையின் அதிகாரப்பூர்வ எண்ணை நேரடியாகத் தொடர்பு கொண்டு உறுதிப்படுத்தவும்."
            if risk != "low"
            else "தெளிவான கட்டண அல்லது சந்தேக இணைப்பு அறிகுறிகள் காணப்படவில்லை; இருப்பினும் அதிகாரப்பூர்வ மருத்துவமனை எண்ணில் சரிபார்க்கவும்."
        )
    else:
        explanation = (
            f"Flagged indicators: {', '.join(found_categories) or 'none'}. "
            "Treat unverified payment or insurance verification links cautiously."
            if risk != "low"
            else "No strong healthcare payment or impersonation indicators detected, though official verification is always safest."
        )

    return ShieldResult(
        risk_level=risk,
        language=lang,
        detected_urls=urls,
        indicators=found_categories,
        injection_detected=bool(inj),
        explanation=explanation,
        guidance=guidance,
    )


def hash_identifier(value: str) -> str:
    return hashlib.sha256(value.strip().encode("utf-8")).hexdigest()[:16]
