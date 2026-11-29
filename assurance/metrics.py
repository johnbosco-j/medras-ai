"""Small deterministic metrics used by independent OCR/retrieval checks."""
from __future__ import annotations

import re
from collections.abc import Iterable


def _normalize_ocr(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.casefold()))


def edit_distance(reference: str, actual: str) -> int:
    if len(reference) < len(actual):
        reference, actual = actual, reference
    previous = list(range(len(actual) + 1))
    for row, expected_char in enumerate(reference, 1):
        current = [row]
        for column, actual_char in enumerate(actual, 1):
            current.append(
                min(
                    current[-1] + 1,
                    previous[column] + 1,
                    previous[column - 1] + (expected_char != actual_char),
                )
            )
        previous = current
    return previous[-1]


def ocr_error_counts(reference: str, actual: str) -> dict[str, int | float]:
    """Case-insensitive CER/WER after removing punctuation and collapsing whitespace."""
    expected = _normalize_ocr(reference)
    observed = _normalize_ocr(actual)
    expected_words = expected.split()
    observed_words = observed.split()
    char_errors = edit_distance(expected, observed)
    word_errors = edit_distance(" ".join(expected_words), " ".join(observed_words))
    return {
        "character_errors": char_errors,
        "reference_characters": len(expected),
        "cer": char_errors / len(expected) if expected else 0.0,
        "word_errors": word_errors,
        "reference_words": len(expected_words),
        "wer": word_errors / len(expected_words) if expected_words else 0.0,
    }


def precision_recall(tp: int, fp: int, fn: int) -> dict[str, int | float]:
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return {
        "true_positives": tp,
        "false_positives": fp,
        "false_negatives": fn,
        "precision": precision,
        "recall": recall,
        "f1": 2 * precision * recall / (precision + recall) if precision + recall else 0.0,
    }


def accuracy(correct: int, total: int) -> dict[str, int | float]:
    return {"correct": correct, "expected": total, "accuracy": correct / total if total else 0.0}


def sum_ocr_errors(rows: Iterable[dict[str, int | float]]) -> dict[str, int | float]:
    totals = {
        "character_errors": 0,
        "reference_characters": 0,
        "word_errors": 0,
        "reference_words": 0,
    }
    for row in rows:
        for key in totals:
            totals[key] += int(row[key])
    return {
        **totals,
        "cer": totals["character_errors"] / totals["reference_characters"]
        if totals["reference_characters"]
        else 0.0,
        "wer": totals["word_errors"] / totals["reference_words"] if totals["reference_words"] else 0.0,
    }
