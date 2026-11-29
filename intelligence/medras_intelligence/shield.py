"""Local healthcare-message screening with transparent indicators and an advisory model."""
from __future__ import annotations

import re
from dataclasses import dataclass

from .nlp import matches, normalized
from .specialized import predict_specialized

RULES = {
    "credential_request": (
        r"(?:send|share|enter|give|provide).{0,30}(?:otp|(?:upi |bank )?pin|password)|"
        r"(?:otp|(?:upi |bank )?pin|password).{0,24}(?:share|enter|send|anuppu|kodunga)|"
        r"(?:otp|pin|கடவுச்சொல்).{0,18}(?:பகிருங்கள்|உள்ளிடுங்கள்|அனுப்புங்கள்)|"
        r"(?:ओटीपी|पिन|पासवर्ड).{0,16}(?:भेजें|भेजो|डालें|बताएँ)"
    ),
    "private_payment_destination": r"personal (?:upi|wallet)|private wallet|தனிப்பட்ட (?:upi|பணப்பைக்கு)|निजी (?:यूपीआई|वॉलेट)",
    "pay_or_lose_service": (
        r"(?:transfer|pay|deposit|பணம் அனுப்பு|भुगतान).{0,55}(?:immediately|today|now|expires|cancel|keep your slot)|"
        r"(?:cancel|suspend|ரத்தாகும்|रद्द होगी).{0,65}(?:pay|transfer|பணம்|पैसे)"
    ),
    "threat_or_deadline": r"cancelled unless|canceled unless|policy is suspended|expires today|இணைப்பை திறக்காவிட்டால்|नहीं खोली तो",
}
URL = re.compile(r"(?i)\b(?:https?://|www\.)[^\s<>]+")
NEGATION = r"do not|don't|never|no (?:payment|otp|pin|password).{0,20}(?:required|needed)|vendam|வேண்டாம்|தேவையில்லை|नहीं चाहिए|जरूरी नहीं|ज़रूरी नहीं"


@dataclass(frozen=True)
class ShieldResult:
    status: str
    indicators: tuple[str, ...]
    model_suspicion: float
    guidance: tuple[str, ...]


def screen_healthcare_message(message: str, language: str | None = None) -> ShieldResult:
    if not message.strip():
        return ShieldResult("uncertain", (), 0.0, ())
    if len(message) > 20_000:
        raise ValueError("message must fit within 20,000 characters")
    text = normalized(message)
    clauses = re.split(r"[.!?;\n]+", text)
    indicators = tuple(key for key, pattern in RULES.items() if any(
        matches(clause, pattern) and (key != "credential_request" or not matches(clause, NEGATION))
        for clause in clauses
    ))
    if URL.search(text):
        indicators += ("link_present_unverified",)
    prediction = predict_specialized(message, "shield")
    suspicion = prediction.scores.get("suspicious", 0.0)
    strong = {"credential_request", "private_payment_destination", "pay_or_lose_service", "threat_or_deadline"}
    if strong.intersection(indicators):
        status = "review"
    elif indicators or suspicion >= 0.65 or not prediction.known_features:
        status = "uncertain"
    else:
        status = "no_indicators"
    guidance = (
        "Verify through the facility or insurer's established contact channel or app.",
        "Keep payment and authentication credentials private while you verify the message.",
    )
    return ShieldResult(status, indicators, suspicion, guidance)
