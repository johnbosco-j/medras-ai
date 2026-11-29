"""Sparse character-gram and word multinomial model inference using JSON weights."""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from importlib.resources import files
from pathlib import Path

from .nlp import extract_entities, words

TASKS = frozenset({"intent", "document", "care", "ambiguity", "date_candidate", "shield", "query_focus"})


def features(text: str, char_max: int, task: str) -> frozenset[str]:
    if task == "date_candidate":
        for entity in reversed(extract_entities(text)):
            if entity.kind == "date":
                text = text[:entity.start] + " datetoken " + text[entity.end:]
    value = re.sub(r"https?://\S+|www\.\S+", " urltoken ", text, flags=re.I)
    tokens = words(re.sub(r"\d+", " numbertoken ", value))
    bounded = " ".join(tokens)
    padded = "^" + bounded + "$"
    return frozenset({"w:" + word for word in tokens} | {
        f"c:{padded[index:index+n]}" for n in range(2, char_max + 1)
        for index in range(len(padded) - n + 1)
    })


@dataclass(frozen=True)
class ModelPrediction:
    label: str
    confidence: float
    scores: dict[str, float]
    known_features: int


@lru_cache(maxsize=len(TASKS))
def _model(task: str) -> dict:
    if task not in TASKS:
        raise ValueError(f"unknown model task {task!r}")
    path = files("medras_intelligence").joinpath("models", task + ".json")
    return json.loads(path.read_text(encoding="utf-8"))


def score_model(text: str, model: dict, task: str) -> ModelPrediction:
    active = features(text, model["char_max"], task).intersection(model["vocabulary"])
    if not active:
        return ModelPrediction("unknown", 0.0, {}, 0)
    active = sorted(active)
    classes = model["classes"]
    # Feature counts are binary per input, but fit counts accumulate across training rows.
    scores = {}
    for label, parameters in classes.items():
        base, offset, weights = parameters
        score = base + offset * len(active)
        score += sum(weights.get(feature, 0.0) for feature in active)
        scores[label] = score
    largest = max(scores.values())
    # The temperature dampens overconfident small-data posteriors; confidence is uncalibrated.
    temperature = max(1.0, math.sqrt(len(active)))
    relative = {label: math.exp((value - largest) / temperature) for label, value in scores.items()}
    normalizer = sum(relative.values())
    probabilities = {label: value / normalizer for label, value in relative.items()}
    top = max(probabilities, key=probabilities.__getitem__)
    return ModelPrediction(top, probabilities[top], probabilities, len(active))


def predict_specialized(text: str, task: str) -> ModelPrediction:
    if len(text) > 20_000:
        raise ValueError("specialized model input must fit within 20,000 characters")
    return score_model(text, _model(task), task)


@dataclass(frozen=True)
class DateCandidate:
    text: str
    start: int
    end: int
    appointment_score: float


def rank_appointment_date_candidates(text: str) -> tuple[DateCandidate, ...]:
    """Rank exact date spans using masked local context; never normalizes or confirms a date."""
    if len(text) > 20_000:
        raise ValueError("date ranking input must fit within 20,000 characters")
    result = []
    for entity in extract_entities(text):
        if entity.kind != "date":
            continue
        left = max(text.rfind("\n", 0, entity.start) + 1, entity.start - 80)
        right = text.find("\n", entity.end)
        right = min(len(text) if right < 0 else right, entity.end + 40)
        context = text[left:entity.start] + " datetoken " + text[entity.end:right]
        prediction = predict_specialized(context, "date_candidate")
        result.append(DateCandidate(entity.text, entity.start, entity.end,
                                    prediction.scores.get("appointment_date", 0.0)))
    return tuple(sorted(result, key=lambda candidate: (-candidate.appointment_score, candidate.start)))
