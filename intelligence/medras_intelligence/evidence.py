"""Typed provenance, patient-scoped BM25 and optional caller-supplied vectors."""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from datetime import date
from typing import Sequence

from .nlp import INJECTION, matches, normalized, words


@dataclass(frozen=True)
class SourceRef:
    document_id: str
    page: int
    span_id: str
    snippet: str
    patient_id: str
    document_title: str = ""
    confidence: float | None = None
    start: int | None = None
    end: int | None = None

    def __post_init__(self) -> None:
        if not all((self.document_id.strip(), self.span_id.strip(), self.snippet.strip(), self.patient_id.strip())):
            raise ValueError("source identity and exact snippet are required")
        if isinstance(self.page, bool) or not isinstance(self.page, int) or self.page < 1:
            raise ValueError("source pages are one-based")
        if self.confidence is not None and not 0 <= self.confidence <= 1:
            raise ValueError("source confidence must be in [0, 1]")
        if (self.start is None) != (self.end is None):
            raise ValueError("provide both offsets or neither")
        if self.start is not None and (self.start < 0 or self.end - self.start != len(self.snippet)):
            raise ValueError("offsets must enclose the exact snippet")


@dataclass(frozen=True)
class Chunk:
    source: SourceRef
    kind: str = "chunk"
    recorded_on: date | None = None
    needs_review: bool = False
    injection_flagged: bool = False
    embedding: Sequence[float] | None = None
    confirmed: bool = False


@dataclass(frozen=True)
class EvidenceFilters:
    patient_id: str
    document_ids: frozenset[str] = frozenset()
    kinds: frozenset[str] = frozenset()
    from_date: date | None = None
    through_date: date | None = None
    minimum_coverage: float = 0.5
    minimum_source_confidence: float = 0.75

    def __post_init__(self) -> None:
        if not self.patient_id.strip():
            raise ValueError("patient_id is required")
        if not 0 < self.minimum_coverage <= 1 or not 0 <= self.minimum_source_confidence <= 1:
            raise ValueError("invalid evidence threshold")
        if self.from_date and self.through_date and self.from_date > self.through_date:
            raise ValueError("invalid date range")


@dataclass(frozen=True)
class RankedEvidence:
    chunk: Chunk
    score: float
    coverage: float
    matched_terms: tuple[str, ...]
    sufficient: bool


STOP = frozenset("""
 a an and can could did do does does for from i in is it me my of on or please tell the to was what
 when where which who you about latest next old explain show give report document enakku ennoda
 enna eppo pannunga la saapidanum irukka indha enna pesunga என் என்ன எப்போது எனக்கு சொல்லுங்கள்
 मुझे क्या कब मेरा मेरी बताओ है की के का
""".split())
ALIASES = tuple((key, re.compile(r"(?:^| )(?:" + pattern + r")(?= |$)"))
    for key, pattern in (
        ("appointment", r"appointments?|follow ?ups?|next visit|return visit|review visit|check ?up|அப்பாயின்ட்மென்ட்|மறுபரிசோதனை|அடுத்த சந்திப்பு|பின்தொடர்|अपॉइंटमेंट|अपॉइंटमेण्ट|मुलाकात|अगली जाँच|फॉलो अप"),
        ("medication", r"medicines?|medications?|tablets?|dose|dosage|prescription|marunthu|marundhu|மாத்திரை|மருந்து|दवा|गोली"),
        ("bill", r"bills?|invoice|charges?|பில்|கட்டணம்|बिल|शुल्क"),
        ("report", r"reports?|documents?|அறிக்கை|ரிப்போர்ட்|ரிப்போர்ட்ல|रिपोर्ट"),
        ("hba1c", r"hba1c|hb a1c|haemoglobin a1c|hemoglobin a1c|glycated haemoglobin|glycated hemoglobin|एचबीए1सी"),
        ("hemoglobin", r"ha?emoglobin|hgb|ஹீமோகுளோபின்|हीमोग्लोबिन"),
        ("glucose", r"blood glucose|blood sugar|glucose|இரத்தச் சர்க்கரை|சர்க்கரை|ரத்த சக்கரை|sakkarai|sarkkarai|रक्त शर्करा|ग्लूकोज|शुगर"),
        ("creatinine", r"creatinine|கிரியாட்டினின்|கிரியேட்டினின்|kiriyattinin|क्रिएटिनिन|क्रियेटिनिन"),
        ("fasting", r"fasting|வெறும் வயிறு|verum vayiru|खाली पेट"),
        ("postprandial", r"postprandial|post prandial|after food|after meals|சாப்பாட்டுக்குப் பிறகு|saapta apram|खाने के बाद"),
        ("breakfast", r"breakfast|காலை உணவு|kaalai unavu|नाश्ता"),
        ("blood", r"blood|இரத்த|ரத்தம்|खून"),
    ))

def terms(text: str, *, query: bool = False) -> tuple[str, ...]:
    value = " ".join(words(text))
    # Follow-up and hyphenated clinical terms are canonicalized after tokenization.
    for target, pattern in ALIASES:
        value = pattern.sub(" " + target, value)
    ignored = STOP - {"report"} if query else frozenset()
    return tuple(token for token in value.split() if token not in ignored)


def safe_chunk(chunk: Chunk) -> bool:
    return (not chunk.needs_review and not chunk.injection_flagged
            and not matches(normalized(chunk.source.snippet), INJECTION))


def _unit_vector(vector: Sequence[float] | None) -> tuple[float, ...]:
    if vector is None:
        return ()
    if len(vector) == 0 or not all(math.isfinite(value) for value in vector):
        raise ValueError("embedding must contain finite values")
    length = math.hypot(*vector) if len(vector) <= 32 else math.sqrt(sum(value * value for value in vector))
    if not length or not math.isfinite(length):
        raise ValueError("embedding must have a finite nonzero norm")
    return tuple(value / length for value in vector)


def in_scope(chunk: Chunk, filters: EvidenceFilters) -> bool:
    return (chunk.source.patient_id == filters.patient_id
            and (not filters.document_ids or chunk.source.document_id in filters.document_ids)
            and (not filters.kinds or chunk.kind in filters.kinds)
            and (not filters.from_date or chunk.recorded_on is not None and chunk.recorded_on >= filters.from_date)
            and (not filters.through_date or chunk.recorded_on is not None and chunk.recorded_on <= filters.through_date))


def rank_evidence(query: str, chunks: Sequence[Chunk], filters: EvidenceFilters, *,
                  limit: int | None = 8, query_embedding: Sequence[float] | None = None
                  ) -> tuple[RankedEvidence, ...]:
    if limit is not None and limit < 1:
        raise ValueError("limit must be positive")
    vocabulary = set(terms(query, query=True))
    if not vocabulary or matches(normalized(query), INJECTION):
        return ()
    candidates = [chunk for chunk in chunks if in_scope(chunk, filters)]
    if not candidates:
        return ()
    identities = [(c.source.document_id, c.source.span_id) for c in candidates]
    if len(set(identities)) != len(identities):
        raise ValueError("scoped chunks must have unique document/span identities")

    tokens = [Counter(terms(chunk.source.snippet)) for chunk in candidates]
    average_length = sum(sum(counts.values()) for counts in tokens) / len(tokens) or 1
    document_frequency = Counter(word for counts in tokens for word in counts)
    vector = _unit_vector(query_embedding)
    results = []
    for chunk, counts in zip(candidates, tokens):
        matched = tuple(sorted(vocabulary.intersection(counts)))
        coverage = len(matched) / len(vocabulary)
        lexical = sum(
            math.log1p((len(tokens) - document_frequency[word] + 0.5) / (document_frequency[word] + 0.5))
            * 2.5 * counts[word] / (counts[word] + 1.5 * (0.25 + 0.75 * sum(counts.values()) / average_length))
            for word in matched
        )
        similarity = 0.0
        if vector and chunk.embedding is not None:
            embedded = _unit_vector(chunk.embedding)
            if len(vector) != len(embedded):
                raise ValueError("embedding dimensions differ")
            similarity = max(0.0, sum(a * b for a, b in zip(vector, embedded)))
        if not lexical and not similarity:
            continue
        score = lexical / (1 + lexical) + 0.2 * similarity
        confidence = chunk.source.confidence
        sufficient = (coverage >= filters.minimum_coverage and safe_chunk(chunk)
                      and confidence is not None and confidence >= filters.minimum_source_confidence)
        results.append(RankedEvidence(chunk, score, coverage, matched, sufficient))

    results.sort(key=lambda row: (-row.score, row.chunk.source.document_id, row.chunk.source.span_id))
    return tuple(results[:limit])
