#!/usr/bin/env python3
"""Train all compact supervised baselines with fixed, independently authored splits."""
from __future__ import annotations

import csv
import hashlib
import json
import math
import sys
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from medras_intelligence.nlp import words
from medras_intelligence.specialized import TASKS, features, score_model

LANGUAGES = ("en", "ta", "hi", "ta-Latn")
SPLITS = ("train", "validation", "test")
DATES = {"train": "2026-12-05", "validation": "17 January 2027", "test": "22/03/2027"}


def build_splits() -> dict[str, list[dict]]:
    splits = {split: [] for split in SPLITS}
    with (ROOT / "datasets/families.tsv").open(encoding="utf-8", newline="") as handle:
        for index, family in enumerate(csv.DictReader(handle, delimiter="\t"), start=1):
            task, label, split = (family[key] for key in ("task", "label", "split"))
            if task not in TASKS or split not in SPLITS or not all(family.get(lang) for lang in LANGUAGES):
                raise ValueError(f"invalid family at line {index + 1}")
            for language in LANGUAGES:
                text = family[language]
                if task == "date_candidate":
                    if text.count("{date}") != 1:
                        raise ValueError("date examples require exactly one candidate marker")
                    text = text.replace("{date}", DATES[split])
                splits[split].append({"family": f"F{index:03d}", "task": task, "label": label,
                                      "language": language, "text": text, "split": split})

    audit_disjoint(splits)
    return splits


def audit_disjoint(splits: dict[str, list[dict]]) -> None:
    # Normalize punctuation/date values before screening near-duplicates across splits.
    earlier = []
    for split in SPLITS:
        current = []
        for row in splits[split]:
            key = " ".join(words(row["text"].replace(DATES[split], "datetoken")))
            for other, other_key in earlier:
                same_task = row["task"] == other["task"]
                similar = (same_task and min(len(key), len(other_key)) >= 10
                           and SequenceMatcher(None, key, other_key).ratio() >= 0.90)
                if row["family"] == other["family"] or key == other_key and same_task or similar:
                    raise ValueError(f"cross-split overlap: {row['family']} {key!r} and {other['family']} {other_key!r}")
            current.append((row, key))
        earlier.extend(current)


def fit(rows: list[dict], task: str, char_max: int, alpha: float) -> dict:
    documents = Counter(row["label"] for row in rows)
    class_counts = defaultdict(Counter)
    vocabulary = set()
    for row in rows:
        vector = features(row["text"], char_max, task)
        vocabulary.update(vector)
        class_counts[row["label"]].update(vector)
    classes = {}
    for label, counts in sorted(class_counts.items()):
        prior = math.log(documents[label] / len(rows))
        offset = math.log(alpha / (sum(counts.values()) + alpha * len(vocabulary)))
        classes[label] = [round(prior, 7), round(offset, 7),
                          {feature: round(math.log1p(count / alpha), 7) for feature, count in sorted(counts.items())}]
    return {"version": 1, "algorithm": "multinomial_nb", "alpha": alpha, "char_max": char_max,
            "vocabulary": sorted(vocabulary), "classes": classes}


def main() -> None:
    splits = build_splits()
    for split, rows in splits.items():
        target = ROOT / "datasets" / (split + ".jsonl")
        target.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")

    for task in sorted(TASKS):
        train = [row for row in splits["train"] if row["task"] == task]
        validation = [row for row in splits["validation"] if row["task"] == task]
        augmented_grid = (fit(train, task, char_max, alpha)
                          for char_max in (2, 3, 4) for alpha in (0.5, 1.0, 2.0))
        def score(model: dict) -> tuple[int, int]:
            return (sum(score_model(row["text"], model, task).label == row["label"] for row in validation),
                    -len(model["vocabulary"]))
        model = max(augmented_grid, key=score)
        assert set(model["classes"]) == {row["label"] for row in validation}
        target = ROOT / "medras_intelligence/models" / (task + ".json")
        model["validation_correct"], _ = score(model)
        model["train_sha256"] = hashlib.sha256(
            json.dumps(train, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
        target.write_text(json.dumps(model, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n",
                          encoding="utf-8")
        print(f"{task}: {len(train)} train, {len(validation)} validation, "
              f"{model['validation_correct']} correct (validation), {target.stat().st_size} bytes")


if __name__ == "__main__":
    main()
