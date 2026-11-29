"""Public interfaces for the MEDRAS intelligence SDK."""
from .billing import BillAnalysis, BillIssue, BillItem, analyze_bill, compare_bill_totals
from .image_quality import DocumentQuality, assess_document_quality
from .local_llm import LlamaQuoteSelector
from .reach import (
    Facility, Location, NearbyFacility, PassportField, RoutePlan, TravelStop, Visit,
    distance_km, plan_appointments, prepare_emergency_information, rank_healthcare_facilities,
)
from .shield import ShieldResult, screen_healthcare_message
from .specialized import DateCandidate, ModelPrediction, predict_specialized, rank_appointment_date_candidates
from .conversation import (
    ConversationCheck, ConversationResponse, TeachbackConversation, render_conversation, render_teachback,
    segment_speech, validate_conversation_text,
)
from .dialogue import DialogueRetrieval, QueryContext, QueryPlan, normalize_conversation_query, rank_conversation
from .evidence import Chunk, EvidenceFilters, RankedEvidence, SourceRef, rank_evidence
from .extraction import Appointment, DateResult, extract_appointment, normalize_date
from .grounding import GroundedAnswer, generate_grounded_answer
from .medical import (
    ClaimCheck, Observation, ObservationComparison, compare_observations, observation_chunk, supports_observation,
    units_compatible, validate_medical_claims,
)
from .nlp import Entity, IntentResult, classify_intent, extract_entities
from .teachback import (
    ExpectedInstruction, FieldCheck, InstructionComparison, TeachbackResult,
    compare_medication_instructions, verify_teachback,
)

__all__ = [
    "BillAnalysis", "BillIssue", "BillItem", "DateCandidate", "DocumentQuality", "Facility",
    "LlamaQuoteSelector", "Location", "ModelPrediction", "NearbyFacility", "PassportField",
    "RoutePlan", "ShieldResult", "TravelStop", "Visit", "analyze_bill", "assess_document_quality",
    "compare_bill_totals", "distance_km", "plan_appointments", "predict_specialized",
    "prepare_emergency_information", "rank_appointment_date_candidates",
    "rank_healthcare_facilities", "screen_healthcare_message",
    "DialogueRetrieval", "QueryContext", "QueryPlan", "normalize_conversation_query", "rank_conversation",
    "ConversationCheck", "ConversationResponse", "render_conversation", "segment_speech",
    "TeachbackConversation", "render_teachback", "validate_conversation_text",
    "Appointment", "Chunk", "ClaimCheck", "DateResult", "Entity", "EvidenceFilters",
    "ExpectedInstruction", "FieldCheck", "GroundedAnswer", "InstructionComparison",
    "IntentResult", "Observation", "ObservationComparison", "RankedEvidence", "SourceRef",
    "TeachbackResult", "classify_intent", "compare_medication_instructions",
    "compare_observations", "extract_appointment", "extract_entities", "generate_grounded_answer",
    "normalize_date", "observation_chunk", "rank_evidence", "supports_observation", "units_compatible",
    "validate_medical_claims", "verify_teachback",
]
