"""Pydantic schemas for MEDRAS AI API."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str = "ok"
    app: str = "MEDRAS AI"
    version: str = "0.2.0"
    demo_mode: bool = True
    database: str = "connected"
    timestamp: str


class ProviderStatusResponse(BaseModel):
    keyless_ready: bool = True
    ocr: Dict[str, Any]
    retrieval: Dict[str, Any]
    speech: Dict[str, Any]
    llm: Dict[str, Any]
    calendar: Dict[str, Any]
    storage: Dict[str, Any] = Field(default_factory=dict)


class AuthSessionRequest(BaseModel):
    profile_id: Optional[str] = Field(default=None, max_length=64)


class AuthSessionResponse(BaseModel):
    profile_id: str
    expires_in_seconds: int


class ProfileOut(BaseModel):
    id: str
    display_name: str
    preferred_language: str
    is_synthetic: bool
    voice_consent_granted: bool
    blood_group: Optional[str] = None
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    allergies: List[str] = Field(default_factory=list)
    conditions: List[str] = Field(default_factory=list)


class ConsentRequest(BaseModel):
    grantee_profile_id: str
    scope: str = "read_docs"
    granted: bool = True


class VoiceConsentRequest(BaseModel):
    preferred_language: str = "en"
    voice_consent_granted: bool = True


class CitationOut(BaseModel):
    document_id: str
    document_title: str
    page: int = 1
    snippet: str
    confidence: float = 0.8
    bbox: Optional[Dict[str, Any]] = None


class ObservationOut(BaseModel):
    id: str
    document_id: str
    page_number: int
    metric_name: str
    canonical_metric: str
    value_numeric: Optional[float] = None
    value_text: str
    unit: Optional[str] = None
    normalized_unit: Optional[str] = None
    qualitative_value: Optional[str] = None
    operator_symbol: Optional[str] = None
    reference_range: Optional[str] = None
    status_flag: str = "unknown"
    observed_date: Optional[str] = None
    report_date: Optional[str] = None
    confidence: float
    needs_review: bool
    extraction_engine: str = "hybrid"
    verification_status: str = "unverified"
    bbox: Optional[Dict[str, Any]] = None
    source_snippet: str


class ObservationVerifyRequest(BaseModel):
    verified_value_text: Optional[str] = Field(default=None, max_length=128)
    verified_unit: Optional[str] = Field(default=None, max_length=64)
    verified_reference_range: Optional[str] = Field(default=None, max_length=128)
    action: str = Field(default="verified", pattern="^(verified|corrected|flagged)$")
    note: Optional[str] = Field(default=None, max_length=500)


class MedicationOut(BaseModel):
    id: str
    document_id: str
    page_number: int
    medication_name: str
    strength: Optional[str] = None
    dosage_instruction: str
    timing_rule: Optional[str] = None
    frequency: Optional[str] = None
    prescribed_date: Optional[str] = None
    confidence: float
    needs_review: bool
    conflict_with_id: Optional[str] = None
    source_snippet: str


class CareTaskOut(BaseModel):
    id: str
    document_id: Optional[str] = None
    page_number: int = 1
    task_type: str
    title: str
    generic_title: str
    description: Optional[str] = None
    scheduled_at: Optional[str] = None
    all_day: bool = False
    timezone: str = "Asia/Kolkata"
    date_ambiguous: bool = False
    ambiguity_prompt: Optional[str] = None
    status: str
    idempotency_key: Optional[str] = None
    google_sync_status: str = "not_requested"
    google_event_id: Optional[str] = None
    source_snippet: str = ""


class DocumentUploadResponse(BaseModel):
    document_id: str
    patient_id: str
    title: str
    document_type: str
    status: str
    processing_stage: str = "READY"
    index_status: str = "indexed"
    page_count: int
    overall_confidence: float
    is_duplicate: bool = False
    injection_detected: bool = False
    injection_flags: List[str] = Field(default_factory=list)
    low_confidence_fields: List[str] = Field(default_factory=list)
    quality_flags: List[str] = Field(default_factory=list)
    quality_suggestions: List[str] = Field(default_factory=list)
    extracted_observations: int = 0
    extracted_medications: int = 0
    proposed_tasks: int = 0
    bill_items: int = 0


class DocumentStatusResponse(BaseModel):
    document_id: str
    patient_id: str
    title: str
    original_filename: str
    document_type: str
    facility: Optional[str] = None
    document_date: Optional[str] = None
    status: str
    processing_stage: str = "READY"
    index_status: str = "indexed"
    extraction_version: str = "2.0"
    page_count: int
    overall_confidence: float
    low_confidence_fields: List[str] = Field(default_factory=list)
    quality_flags: List[str] = Field(default_factory=list)
    quality_suggestions: List[str] = Field(default_factory=list)
    injection_detected: bool = False
    injection_flags: List[str] = Field(default_factory=list)
    pages: List[Dict[str, Any]] = Field(default_factory=list)
    observations: List[ObservationOut] = Field(default_factory=list)
    medications: List[MedicationOut] = Field(default_factory=list)
    tasks: List[CareTaskOut] = Field(default_factory=list)
    extraction_runs: List[Dict[str, Any]] = Field(default_factory=list)


class ComparisonItem(BaseModel):
    canonical_metric: str
    unit: Optional[str] = None
    compatible: bool = True
    note: str = ""
    points: List[Dict[str, Any]] = Field(default_factory=list)
    delta: Optional[float] = None


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    language: Optional[str] = None
    profile_id: Optional[str] = None
    session_id: Optional[str] = None


class QueryResponse(BaseModel):
    answer: str
    speakable_answer: str = ""
    spoken_summary: str
    speech_segments: List[str] = Field(default_factory=list)
    pronunciation_terms: List[str] = Field(default_factory=list)
    language: str
    intent: str
    grounded: bool
    session_id: str = "default"
    clarification_state: str = "none"
    critical_facts: List[Dict[str, Any]] = Field(default_factory=list)
    suggested_actions: List[Dict[str, Any]] = Field(default_factory=list)
    citations: List[CitationOut] = Field(default_factory=list)
    comparisons: List[ComparisonItem] = Field(default_factory=list)
    unresolved_uncertainties: List[str] = Field(default_factory=list)
    action_proposal: Optional[CareTaskOut] = None
    emergency_escalation: bool = False
    generation_mode: str = "deterministic_local"
    safety_notice: str = (
        "MEDRAS explains your uploaded medical documents and coordinates follow-ups. "
        "It does not diagnose conditions, prescribe, or alter treatment."
    )


class CareTaskCreateRequest(BaseModel):
    title: str
    task_type: str = "appointment"
    scheduled_at: Optional[str] = None
    all_day: bool = False
    description: Optional[str] = None
    document_id: Optional[str] = None


class ActionConfirmRequest(BaseModel):
    confirmed: bool
    idempotency_key: str = Field(..., min_length=1, max_length=128)
    title: Optional[str] = None
    scheduled_at: Optional[str] = None
    all_day: Optional[bool] = None
    sync_google: bool = False
    use_generic_title: bool = True


class ActionConfirmResponse(BaseModel):
    task: CareTaskOut
    executed: bool
    idempotent_replay: bool = False
    local_calendar_saved: bool = False
    ics_download_url: Optional[str] = None
    google_sync: Dict[str, Any] = Field(default_factory=dict)
    message: str


class GoogleOAuthCallbackRequest(BaseModel):
    code: str = Field(..., min_length=1)
    redirect_uri: Optional[str] = None


class TeachBackRequest(BaseModel):
    spoken_transcript: str = Field(..., min_length=1, max_length=1000)
    instruction_id: Optional[str] = None
    medication_name: Optional[str] = None
    language: str = "en"
    instruction_confirmed: bool = False
    transcript_confirmed: bool = False
    transcript_confidence: Optional[float] = Field(default=None, ge=0, le=1)


class TeachBackResponse(BaseModel):
    status: str  # matched | mismatch | partial | unclear | professional_review
    instruction_id: Optional[str] = None
    medication_name: Optional[str] = None
    expected_instruction: str
    patient_restatement: str
    mismatches: List[str] = Field(default_factory=list)
    explanation: str
    speakable_explanation: str = ""
    next_prompt: str
    requires_professional_review: bool = False
    citations: List[CitationOut] = Field(default_factory=list)


class SpeechSynthesizeRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=3500)
    language: str = "en"
    model: Optional[str] = None
    speaker: Optional[str] = None
    pace: Optional[float] = Field(default=None, ge=0.5, le=2.0)
    sample_rate: Optional[int] = None
    codec: Optional[str] = None
    protected_terms: List[str] = Field(default_factory=list)


class ShieldScreenRequest(BaseModel):
    message_text: str = Field(..., min_length=1, max_length=4000)
    language: Optional[str] = None
