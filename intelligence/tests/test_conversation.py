from dataclasses import replace
from datetime import date
from pathlib import Path
import sys
import unittest

from medras_intelligence import (
    Chunk, EvidenceFilters, QueryContext, SourceRef, predict_specialized, rank_conversation,
    render_conversation, segment_speech, validate_conversation_text,
)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from benchmark_dialogue import evaluate


def reading(text, *, span="v1", on=None, patient="test", needs_review=False):
    return Chunk(SourceRef("test-report", 1, span, text, patient, confidence=.99),
                 "observation", on, needs_review=needs_review)


class ConversationTests(unittest.TestCase):
    def test_evaluation_fixtures(self):
        for case in evaluate(ROOT / "datasets/conversation_eval.json"):
            with self.subTest(case=case["id"], group=case["group"]):
                self.assertTrue(case["passed"], case["checks"])

    def test_sentence_boundaries_preserve_medical_phrases(self):
        text = "Dr. Rao recorded Med. Q at 08:05. Creatinine was 1.40 mg/dL. No fever."
        self.assertEqual(segment_speech(text, ("Med. Q",)), (
            "Dr. Rao recorded Med. Q at 08:05.",
            "Creatinine was 1.40 mg/dL.",
            "No fever.",
        ))
        self.assertEqual(segment_speech("நேரம் குறிப்பிடல. दोबारा देखिए।"), (
            "நேரம் குறிப்பிடல.",
            "दोबारा देखिए।",
        ))

    def test_forged_segments_are_rejected_even_when_other_channels_match(self):
        evidence = [reading("Creatinine 1.04 mg/dL")]
        filters = EvidenceFilters("test")
        answer = render_conversation("record_qa", evidence, filters=filters)
        verdict = validate_conversation_text(answer.answer, answer.speakable_answer, evidence,
                                             intent="record_qa", filters=filters,
                                             speech_segments=("Creatinine is fourteen.",))
        self.assertEqual(verdict.violations, ("segments_not_evidence_preserving",))
        self.assertEqual(verdict.status, "clarification")

    def test_foreign_unverified_and_contested_evidence(self):
        authorized = reading("Creatinine 1.04 mg/dL")
        foreign = reading("Creatinine 9 mg/dL", patient="foreign")
        filters = EvidenceFilters("test")
        answer = render_conversation("record_qa", [authorized, foreign], filters=filters)
        self.assertEqual(answer.citations, (authorized.source,))
        self.assertNotIn("9 mg/dL", answer.answer)
        flagged = replace(authorized, injection_flagged=True)
        result = render_conversation("record_qa", [flagged], filters=filters)
        self.assertEqual(result.status, "clarification")
        self.assertEqual(result.citations, ())
        second = reading("Creatinine 1.40 mg/dL", span="conflict")
        result = render_conversation("record_qa", [authorized, second], filters=filters)
        self.assertEqual(result.status, "clarification")
        self.assertNotIn("1.40", result.speakable_answer)

    def test_latest_and_context_cannot_expand_scope(self):
        trusted = reading("Creatinine 1.04 mg/dL", on=date(2027, 1, 1))
        new = reading("Creatinine 1.14 mg/dL", span="v2", on=date(2027, 2, 1), needs_review=True)
        result = rank_conversation("What's my latest creatinine?", [trusted, new], EvidenceFilters("test"))
        self.assertEqual(result.reason, "evidence_requires_review")
        context = QueryContext("test", ("creatinine",), "test-report", date(2027, 2, 1))
        ret = rank_conversation("that report", [trusted], EvidenceFilters("test", document_ids=frozenset({"different"})),
                                context=context)
        self.assertEqual(ret.reason, "document_outside_scope")

    def test_health_measurement_aliases_stay_distinct(self):
        chunks = [reading("Haemoglobin 11.8 g/dL"),
                  reading("Glycated haemoglobin 6.3%", span="a1c"),
                  reading("Blood glucose 120 mg/dL", span="glucose")]
        result = rank_conversation("Show me the HbA1c value", chunks, EvidenceFilters("test"))
        self.assertEqual([hit.chunk.source.span_id for hit in result.hits], ["a1c"])

    def test_specialized_focus_model_has_real_artifact(self):
        result = predict_specialized("clinic follow-up date eppo", "query_focus")
        self.assertGreater(result.known_features, 0)
        self.assertEqual(set(result.scores), {"appointment", "laboratory", "medication", "other"})
        self.assertAlmostEqual(sum(result.scores.values()), 1.0)
