#!/usr/bin/env python3
"""Run a synthetic transcript-to-follow-up and teach-back adapter example."""
from datetime import date

from medras_intelligence import (
    Chunk, EvidenceFilters, ExpectedInstruction, SourceRef, generate_grounded_answer, verify_teachback,
)

patient_id = "SYNTHETIC-DEMO-001"
doc_id = "synthetic-discharge"
followup = SourceRef(
    doc_id, 1, "line-3", "Follow-up: 15 Dec 2026 at 10:00 Asia/Kolkata",
    patient_id, "SYNTHETIC discharge record", .99,
)
question = "Ennoda next appointment eppo?"
answer = generate_grounded_answer(question, [Chunk(followup, "appointment", date(2026, 11, 29))],
                                  "ta", filters=EvidenceFilters(patient_id))
print(answer.answer)
for ref in answer.citations:
    print(f"Source {ref.document_id}, page {ref.page}, span {ref.span_id}")
if answer.appointment and not answer.uncertainties:
    print(f"Read back for confirmation {answer.appointment.on.isoformat()} "
          f"{answer.appointment.at.isoformat(timespec='minutes')} Asia/Kolkata")
    print("The backend still needs explicit confirmation before creating a calendar entry.")

med_source = SourceRef(doc_id, 2, "line-8", "Take Medicine A after breakfast",
                       patient_id, "SYNTHETIC discharge record", .99)
instruction = ExpectedInstruction(med_source, confirmed=True, medication="Medicine A", timing="after_breakfast")
result = verify_teachback(instruction, "Medicine A breakfast munnadi", "ta", transcript_confirmed=True)
print("Teach-back result", result.status)
for field in result.fields:
    print(f"  {field.field} {field.status}; source {field.source_text!r}; patient {field.observed!r}")
