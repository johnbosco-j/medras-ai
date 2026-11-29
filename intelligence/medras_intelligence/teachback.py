"""Verify constrained restatements against confirmed clinician-provided evidence."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Literal, Sequence

from .evidence import Chunk, SourceRef, safe_chunk
from .medical import canonical_unit, decimal_number
from .extraction import normalize_clock
from .nlp import QUANTITY, TIME_PATTERN, normalized, words

Status = Literal["correct", "partially_correct", "incorrect", "ambiguous",
                 "professional_clarification_required"]
TIMINGS = {
    "before_breakfast": r"before (?:my )?breakfast|prior to breakfast|kaalai unavukku mun|breakfast(?: ku| ukku)? munnadi|breakfast(?: ku| ukku)? munnaadi|காலை உணவுக்கு முன்|नाश्ते से पहले",
    "after_breakfast": r"after (?:(?:my|the) )?(?:breakfast|morning meal)|following breakfast|post breakfast|kaalai unavukku pin|breakfast(?: ku| ukku)? apram|breakfast kapparam|breakfast(?: ku| ukku)? appuram|காலை உணவுக்குப் பின்|காலை உணவுக்குப் பிறகு|காலை உணவுக்கு பின்|नाश्ते के बाद",
    "before_food": r"before (?:food|meals?)|saapadukku munnadi|சாப்பாட்டுக்கு முன்|खाने से पहले",
    "after_food": r"after (?:food|meals?)|saapadukku apram|சாப்பாட்டுக்குப் பிறகு|சாப்பாட்டுக்குப் பின்|खाने के बाद",
    "at_bedtime": r"at bedtime|before sleep|thoongurathukku munnadi|தூங்குவதற்கு முன்|सोने से पहले",
}
FREQUENCIES = {
    "once_daily": r"once (?:a day|daily|each day|every day|per day)|(?:one|1) time (?:a day|daily|each day|per day)|every day once|daily oru murai|தினமும் ஒரு முறை|दिन में एक बार",
    "twice_daily": r"twice (?:a day|daily|each day|per day)|(?:two|2) times (?:a day|daily|each day|per day)|daily rendu murai|தினமும் இரண்டு முறை|दिन में दो बार",
    "three_times_daily": r"(?:three|3) times (?:a day|daily|each day|per day)|தினமும் மூன்று முறை|दिन में तीन बार",
}
FILLER = frozenset("""
i will i'll ill take taking shall have my the a of it to use consume yes okay at நேரம் बजे
naan eduppen eduthupen sapiduven saapiduven edukkanum saapidanum enakku
நான் எடுத்துக்கொள்வேன் எடுப்பேன் எடுத்துக்கொள்ள வேண்டும் எனக்கு சாப்பிடுவேன்
मैं लूँगा लूंगा लूंगी लूँगी लेना है मुझे
""".split())
WORD_COUNTS = {
    "one": "1", "two": "2", "three": "3", "half": "0.5", "oru": "1", "rendu": "2",
    "ஒரு": "1", "இரண்டு": "2", "அரை": "0.5", "एक": "1", "दो": "2", "आधी": "0.5",
}
UNCERTAIN = re.compile(r"\[(?:inaudible|unclear|unknown)\]|\(unclear\)|\?+|\.\.\.|…", re.I)


NEGATED = re.compile(
    r"(?<!\w)(?:do not|don't|won't|will not|never|not|skip|maatten|maaten|vendam|"
    r"வேண்டாம்|எடுக்கமாட்டேன்|மாட்டேன்|मत|नहीं)(?!\w)", re.I
)


@dataclass(frozen=True)
class ExpectedInstruction:
    source: SourceRef
    confirmed: bool
    medication: str | None = None
    dose: str | None = None
    timing: str | None = None
    frequency: str | None = None
    clock: str | None = None


@dataclass(frozen=True)
class FieldCheck:
    field: str
    status: Literal["matched", "missing", "mismatch", "ambiguous"]
    expected: str
    source_text: str
    observed: tuple[str, ...] = ()


@dataclass(frozen=True)
class TeachbackResult:
    status: Status
    fields: tuple[FieldCheck, ...]
    sources: tuple[SourceRef, ...]
    reason: str | None = None


@dataclass(frozen=True)
class _Mention:
    value: str
    text: str
    start: int
    end: int


def _mentions(text: str, expected: ExpectedInstruction) -> dict[str, list[_Mention]]:
    value = normalized(text)
    # Match on original text to keep output spans exactly as printed.
    value = text if len(value) != len(text) else value
    found: dict[str, list[_Mention]] = {}
    for field, patterns in (("timing", TIMINGS), ("frequency", FREQUENCIES),
                            ("medication", {normalized(expected.medication): re.escape(normalized(expected.medication))}
                             if expected.medication else {})):
        found[field] = [
            _Mention(key, text[match.start():match.end()], *match.span())
            for key, pattern in patterns.items()
            for match in re.finditer(r"(?<!\w)(?:" + pattern + r")(?!\w)", value, re.I)
        ]
    found["clock"] = [
        _Mention(time.isoformat(timespec="minutes"), text[match.start():match.end()], *match.span())
        for match in re.finditer(TIME_PATTERN, value, re.I)
        if (time := normalize_clock(match.group())) is not None
    ]
    found["dose"] = []
    for pattern in (QUANTITY, r"(?<!\w)(?:" + "|".join(WORD_COUNTS) + r")\s+(?:tablets?|capsules?)(?!\w)"):
        for match in re.finditer(pattern, value, re.I):
            exact = text[match.start():match.end()]
            token = unicodedata.normalize("NFKC", exact)
            amount_match = re.match(r"(?:\d+(?:\.\d+)?|\.\d+)", token)
            if amount_match:
                amount, unit = amount_match.group(), token[amount_match.end():].strip()
            else:
                amount, unit = token.split(maxsplit=1)
                amount = WORD_COUNTS.get(normalized(amount), amount)
            if unit.casefold() in ("tablet", "tablets", "capsule", "capsules"):
                unit = unit.casefold().removesuffix("s")
            unit = {"மி.கி": "mg", "மி.கி.": "mg", "मिलीग्राम": "mg"}.get(unit, unit)
            unit = canonical_unit(unit)
            if unit not in {"mg", "µg", "g", "mL", "tablet", "capsule"}:
                continue
            try:
                parsed = f"{decimal_number(amount).normalize()} {unit}"
            except ValueError:
                continue
            found["dose"].append(_Mention(parsed, text[match.start():match.end()], *match.span()))
    return found


def _remaining_words(text: str, mentions: dict[str, list[_Mention]]) -> set[str]:
    chars = list(text)
    for values in mentions.values():
        for item in values:
            chars[item.start:item.end] = " " * (item.end - item.start)
    return set(words("".join(chars).replace("'", ""))) - FILLER


def _expected_values(instruction: ExpectedInstruction) -> dict[str, str]:
    result = {field: value for field in ("timing", "frequency")
              if (value := getattr(instruction, field))}
    if (instruction.timing and instruction.timing not in TIMINGS
            or instruction.frequency and instruction.frequency not in FREQUENCIES):
        raise ValueError("unknown timing or frequency code")
    if instruction.medication:
        result["medication"] = normalized(instruction.medication)
    if instruction.clock:
        if not re.fullmatch(TIME_PATTERN, instruction.clock, re.I) or not (clock := normalize_clock(instruction.clock)):
            raise ValueError("clock must be one supported time with minutes or AM/PM")
        result["clock"] = clock.isoformat(timespec="minutes")
    if instruction.dose:
        parsed = _mentions(instruction.dose, instruction)["dose"]
        if len(parsed) != 1 or parsed[0].text != instruction.dose:
            raise ValueError("dose must be one supported amount and unit")
        result["dose"] = parsed[0].value
    return result


def _verified_instruction(instruction: ExpectedInstruction, expected: dict[str, str],
                          mentions: dict[str, list[_Mention]]) -> bool:
    source = instruction.source
    return bool(instruction.confirmed and expected
                and source.confidence is not None and source.confidence >= 0.75
                and safe_chunk(Chunk(source)) and not UNCERTAIN.search(source.snippet)
                and not _remaining_words(source.snippet, mentions)
                and all([item.value for item in values] == ([expected[field]] if field in expected else [])
                        for field, values in mentions.items()))


def verify_teachback(instruction: ExpectedInstruction, response: str, language: str | None = None, *,
                     transcript_confidence: float | None = None, transcript_confirmed: bool = False,
                     related: Sequence[ExpectedInstruction] = ()) -> TeachbackResult:
    """Review uncertain speech or conflicting prescriptions before evaluating agreement."""
    source = instruction.source
    if transcript_confidence is not None and not 0 <= transcript_confidence <= 1:
        raise ValueError("transcript_confidence must be in [0, 1]")
    expected = _expected_values(instruction)
    source_mentions = _mentions(source.snippet, instruction)
    if not _verified_instruction(instruction, expected, source_mentions):
        return TeachbackResult("professional_clarification_required", (), (source,),
                               "source_instruction_not_verifiable")
    for other in related:
        if other.source.patient_id != source.patient_id:
            raise ValueError("related instructions must be patient-scoped")
        if (instruction.medication and normalized(other.medication or "") == normalized(instruction.medication)
                and compare_medication_instructions(instruction, other).status != "same"):
            return TeachbackResult("professional_clarification_required", (), (source, other.source),
                                   "related_instructions_require_review")

    if (not response.strip() or UNCERTAIN.search(response)
            or transcript_confidence is not None and transcript_confidence < 0.85
            or transcript_confidence is None and not transcript_confirmed):
        return TeachbackResult("ambiguous", (), (source,), "transcript_requires_confirmation")
    observed = _mentions(response, instruction)
    fields = []
    for field, value in expected.items():
        actual = {mention.value for mention in observed[field]}
        status = ("missing" if not actual else "matched" if actual == {value}
                  else "mismatch" if len(actual) == 1 else "ambiguous")
        if len(observed[field]) > 1:
            status = "ambiguous"
        fields.append(FieldCheck(field, status, getattr(instruction, field),
                                 source_mentions[field][0].text, tuple(m.text for m in observed[field])))

    if NEGATED.search(normalized(response)):
        return TeachbackResult("ambiguous", tuple(fields), (source,), "negated_restatement")
    statuses = {check.status for check in fields}
    if ("ambiguous" in statuses or _remaining_words(response, observed)
            or any(items for field, items in observed.items() if field not in expected)):
        return TeachbackResult("ambiguous", tuple(fields), (source,), "unclear_or_additional_instruction")
    if "mismatch" in statuses:
        return TeachbackResult("incorrect", tuple(fields), (source,))
    if statuses == {"matched"}:
        return TeachbackResult("correct", tuple(fields), (source,))
    if "matched" in statuses:
        return TeachbackResult("partially_correct", tuple(fields), (source,))
    return TeachbackResult("ambiguous", tuple(fields), (source,), "no_verified_fields")


@dataclass(frozen=True)
class InstructionComparison:
    status: Literal["same", "conflict", "documented_change", "review"]
    differences: tuple[str, ...]
    sources: tuple[SourceRef, ...]


def compare_medication_instructions(previous: ExpectedInstruction, current: ExpectedInstruction, *,
                                    explicitly_supersedes: bool = False) -> InstructionComparison:
    """Surface discrepancies. The caller supplies a verified, explicit supersession link."""
    if previous.source.patient_id != current.source.patient_id:
        raise ValueError("instructions must be patient-scoped")
    sources = (previous.source, current.source)
    if not previous.medication or normalized(previous.medication) != normalized(current.medication or ""):
        return InstructionComparison("review", (), sources)
    old, new = map(_expected_values, (previous, current))
    if not (_verified_instruction(previous, old, _mentions(previous.source.snippet, previous))
            and _verified_instruction(current, new, _mentions(current.source.snippet, current))):
        return InstructionComparison("review", (), sources)
    differences = tuple(sorted(field for field in set(old) | set(new) if old.get(field) != new.get(field)))
    if not differences:
        return InstructionComparison("same" if previous.confirmed and current.confirmed else "review", (), sources)
    reviewed = explicitly_supersedes and previous.confirmed and current.confirmed
    return InstructionComparison("documented_change" if reviewed else "conflict", differences, sources)
