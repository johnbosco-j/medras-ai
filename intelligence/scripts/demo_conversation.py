#!/usr/bin/env python3
"""Run the conversational SDK against synthetic records after installing the package."""
from datetime import date

from medras_intelligence import (
    Chunk, EvidenceFilters, ExpectedInstruction, QueryContext, SourceRef, rank_conversation,
    render_conversation, render_teachback, validate_conversation_text,
)


def source(span, text):
    return SourceRef(f"synthetic-{span}", 1, span, text, "SYNTHETIC-DEMO", confidence=.99)


filters = EvidenceFilters("SYNTHETIC-DEMO")
older = Chunk(source("earlier", "Creatinine 1.34 mg/dL"), "observation", date(2027, 1, 3))
recent = Chunk(source("latest", "Creatinine 1.40 mg/dL"), "observation", date(2027, 3, 19))
query = "அதுக்கு முன்னாடி என்ன?"
context = QueryContext(filters.patient_id, ("creatinine",), recent.source.document_id, recent.recorded_on)
ranked = rank_conversation(query, [older, recent], filters, language="ta-mixed", context=context)
assert ranked.status == "matched" and len(ranked.hits) == 1
evidence = [ranked.hits[0].chunk]
answer = render_conversation(ranked.plan.intent, evidence, filters=filters, language=ranked.plan.language)
print(answer.display_answer)
print(answer.speakable_answer)
print("Source", answer.citations[0].document_id, answer.citations[0].page)
altered = validate_conversation_text(answer.display_answer.replace("1.34", "134"),
                                     answer.speakable_answer, evidence, filters=filters,
                                     intent=ranked.plan.intent, language=ranked.plan.language)
print("Changed claim", altered.status, ", ".join(altered.violations))

instruction = ExpectedInstruction(source("med", "Take Medicine Q 0.5 mg after breakfast once daily"),
                                  True, "Medicine Q", "0.5 mg", "after_breakfast", "once_daily")
result = render_teachback(instruction, "Medicine Q 0.5 mg breakfast munnadi daily oru murai",
                          "ta-mixed", transcript_confirmed=True)
print("Teach-back", result.assessment.status)
print(result.presentation.speakable_answer)
