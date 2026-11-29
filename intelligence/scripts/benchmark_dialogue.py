#!/usr/bin/env python3
"""Run held-out synthetic dialogue and fidelity cases without network or model weights."""
from __future__ import annotations

import json
import platform
import sys
from collections import Counter
from dataclasses import replace
from datetime import date
from pathlib import Path
from statistics import median
from time import perf_counter_ns

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from medras_intelligence import (
    Chunk, EvidenceFilters, ExpectedInstruction, QueryContext, SourceRef, rank_conversation,
    render_conversation, render_teachback, validate_conversation_text,
)

PATIENT = "SYNTHETIC-DIALOGUE"
FILTERS = EvidenceFilters(PATIENT)


def chunk(text, span, *, kind="observation", document="synthetic", on=None, patient=PATIENT, confirmed=False):
    return Chunk(SourceRef(document, 1, span, text, patient, confidence=.99), kind, on, confirmed=confirmed)


def evaluate(case_file: Path) -> list[dict]:
    cases = json.loads(case_file.read_text(encoding="utf-8"))
    results = []

    def record(group, case, checks, start):
        results.append({"id": case["id"], "group": group, "language": case["language"],
                        "checks": checks, "passed": all(checks.values()),
                        "ms": (perf_counter_ns() - start) / 1e6})

    for case in cases["presentation"]:
        start = perf_counter_ns()
        evidence = [chunk(case["source"], case["id"], kind=case["kind"], confirmed=case.get("confirmed", False))]
        kwargs = {"language": case["language"], "filters": FILTERS, "medication_names": tuple(case.get("names", []))}
        answer = render_conversation(case["intent"], evidence, **kwargs)
        checks = {"status": answer.status == case["status"], "reason": answer.reason == case.get("reason"),
                  "display": answer.answer == case.get("display", answer.answer),
                  "speech": answer.speakable_answer == case.get("speech", answer.speakable_answer),
                  "provenance": (answer.status != "answered" or answer.citations == (evidence[0].source,)),
                  "exact_anchors": all(case["source"][value.start:value.end] == value.text
                                       for value in answer.critical_facts)}
        check = validate_conversation_text(answer.answer, answer.speakable_answer, evidence,
                                           intent=case["intent"], speech_segments=answer.speech_segments, **kwargs)
        checks["canonical_render_accepted"] = check.accepted and check.status == answer.status
        record("presentation", case, checks, start)
        for index, (channel, original, replacement) in enumerate(case.get("mutations", ())):
            start = perf_counter_ns()
            display, speech = answer.answer, answer.speakable_answer
            if channel == "display":
                actual_present = original in display
                display = display.replace(original, replacement)
            else:
                actual_present = original in speech
                speech = speech.replace(original, replacement)
            validation = validate_conversation_text(display, speech, evidence, intent=case["intent"], **kwargs)
            record("fidelity_mutation", dict(case, id=f"{case['id']}-{index}"),
                   {"mutation_applied": actual_present, "rejected": not validation.accepted,
                    "routes_to_review": validation.status == "clarification"}, start)

    evidence = [
        chunk("Creatinine 1.3 mg/dL", "kidney-old", on=date(2027, 2, 20), document="old"),
        chunk("Creatinine 1.4 mg/dL", "kidney-new", on=date(2027, 5, 3), document="new"),
        chunk("Creatinine 6.4 mg/dL", "foreign", on=date(2027, 5, 10), patient="foreign"),
        chunk("Fasting blood glucose 92 mg/dL", "fast"),
        chunk("Postprandial blood glucose 120 mg/dL", "post"),
        chunk("Glucose 92 mg/dL (not fasting)", "not-fasting"),
        chunk("Follow-up: 25 October 2027 at 10:24 Asia/Kolkata", "appointment", kind="appointment"),
        chunk("Take Medicine Q 0.5 mg after breakfast", "med", kind="medication_instruction", confirmed=True),
        chunk("Take Medicine Q XR 1 mg before breakfast", "med2", kind="medication_instruction", confirmed=True),
    ]
    context = QueryContext(PATIENT, ("creatinine",), "new", date(2027, 5, 3))
    for case in cases["retrieval"]:
        start = perf_counter_ns()
        focus = {"same": context, "foreign": replace(context, patient_id="foreign")}.get(case.get("context"))
        result = rank_conversation(case["question"], evidence, FILTERS, language=case["language"],
                                  context=focus, known_medications=tuple(case.get("names", ())))
        record("retrieval", case, {
            "status": result.status == case["status"], "reason": result.reason == case.get("reason"),
            "exact_source_ids": {hit.chunk.source.span_id for hit in result.hits} == set(case.get("spans", ())),
        }, start)

    for case in cases["teachback"]:
        start = perf_counter_ns()
        source = ("Take Medicine Q 0.5 mg at " + case["clock"] if "clock" in case
                  else "Take Medicine Q 0.5 mg after breakfast once daily")
        instruction = ExpectedInstruction(chunk(source, case["id"]).source, True, "Medicine Q", "0.5 mg",
                                         "after_breakfast" if "clock" not in case else None,
                                         "once_daily" if "clock" not in case else None, case.get("clock"))
        conflict = replace(instruction, timing="before_breakfast",
                           source=chunk(source.replace("after", "before"), "conflict").source)
        result = render_teachback(instruction, case["response"], case["language"],
                                 transcript_confidence=case.get("confidence", .99),
                                 related=(conflict,) if case.get("conflict") else ())
        record("teachback", case, {
            "status": case["status"] == result.assessment.status,
            "reason": case.get("reason") == result.assessment.reason,
            "citation": instruction.source in result.presentation.citations,
            "source_explanation": ((source in result.presentation.display_answer)
                                   == (case["status"] in {"correct", "partially_correct", "incorrect"})),
        }, start)
    return results


def main() -> None:
    cases = evaluate(ROOT / "datasets/conversation_eval.json")
    groups = Counter(case["group"] for case in cases)
    rows = []
    for group in sorted(groups):
        selected = [case for case in cases if case["group"] == group]
        rows.append({"group": group, "pass": sum(case["passed"] for case in selected), "n": len(selected),
                     "median_ms": round(median(case["ms"] for case in selected), 4)})
    report = {"synthetic": True, "platform": platform.platform(), "python": platform.python_version(),
              "groups": rows, "cases": cases}
    (ROOT / "benchmarks/conversation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                                        encoding="utf-8")
    lines = ["# Conversational SDK benchmark", "", "Synthetic text fixtures. No live TTS or clinical evaluation.",
             "", "| Group | Passed | Median ms |", "| --- | ---: | ---: |"]
    lines.extend(f"| {row['group']} | {row['pass']}/{row['n']} | {row['median_ms']:.4f} |" for row in rows)
    lines.append("")
    (ROOT / "benchmarks/CONVERSATION.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    for case in cases:
        if not case["passed"]:
            print(case["id"], [key for key, value in case["checks"].items() if not value])
    if any(not case["passed"] for case in cases):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
