"""Unified API routes implementing contracts/API_CONTRACT.md."""
from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import (
    SESSION_COOKIE,
    authorize_patient_access,
    create_session_token,
    demo_membership,
    get_actor_profile_id,
    record_audit_event,
    sanitize_filename,
    selected_profile,
    validate_upload_bytes,
    verify_session_token,
)
from app.db.database import get_db
from app.models.audit import AuditEvent
from app.models.care_task import CareTask
from app.models.document import Document, DocumentPage, DocumentSpan
from app.models.extraction import ExtractionRun, VerificationRecord
from app.models.observation import BillLineItem, MedicationInstruction, Observation
from app.models.patient import ConsentGrant, PatientProfile
from app.schemas.common import (
    ActionConfirmRequest,
    ActionConfirmResponse,
    AuthSessionRequest,
    AuthSessionResponse,
    CareTaskCreateRequest,
    CareTaskOut,
    ConsentRequest,
    DocumentStatusResponse,
    DocumentUploadResponse,
    GoogleOAuthCallbackRequest,
    HealthResponse,
    ObservationVerifyRequest,
    ProfileOut,
    ProviderStatusResponse,
    QueryRequest,
    QueryResponse,
    ShieldScreenRequest,
    SpeechSynthesizeRequest,
    TeachBackRequest,
    TeachBackResponse,
    VoiceConsentRequest,
)
from app.services.calendar.calendar_service import (
    build_google_auth_url,
    build_ics_bytes,
    confirm_care_action,
    exchange_google_oauth_code,
    get_google_access_token,
    is_google_calendar_configured,
)
from app.services.document.deletion import remove_document
from app.services.document.ingestor import (
    _compute_status_flag,
    compute_sha256,
    is_tesseract_available,
)
from app.services.document.vision_adapter import get_vision_provider_status
from app.services.document.pipeline import (
    create_and_ingest_document,
    reprocess_existing_document,
)
from app.services.document.preprocessing import ocr_engine_capabilities
from app.services.health_graph.graph import build_health_graph, build_timeline
from app.services.health_graph.safer_reach import find_nearest_facilities
from app.services.retrieval.rag import compare_observations_compatible, run_grounded_query
from app.services.safety.bill_audit import audit_bill_items
from app.services.safety.nijam_shield import screen_healthcare_message
from app.services.speech.speech_service import (
    get_speech_provider_status,
    stream_speech_chunks,
    synthesize_speech_text,
    transcribe_audio_bytes,
)
from app.services.teachback.teachback_service import evaluate_teachback

router = APIRouter()


@router.get("/health", response_model=HealthResponse, tags=["system"])
async def health(db: AsyncSession = Depends(get_db)) -> HealthResponse:
    settings = get_settings()
    db_state = "connected"
    try:
        await db.execute(text("SELECT 1"))
    except Exception:
        db_state = "error"
    return HealthResponse(
        status="ok" if db_state == "connected" else "degraded",
        app=settings.APP_NAME,
        version=settings.APP_VERSION,
        demo_mode=settings.DEMO_MODE,
        database=db_state,
        timestamp=datetime.now(ZoneInfo(settings.DEFAULT_TIMEZONE)).isoformat(),
    )


@router.get("/providers/status", response_model=ProviderStatusResponse, tags=["system"])
async def providers_status() -> ProviderStatusResponse:
    settings = get_settings()
    tess_ok = is_tesseract_available()
    llm_configured = bool(
        (settings.LLM_PROVIDER == "openai" and settings.OPENAI_API_KEY)
        or (settings.LLM_PROVIDER == "google" and settings.GOOGLE_API_KEY)
        or (settings.LOCAL_LLM_ENABLED and settings.LOCAL_LLM_MODEL)
    )
    gcal_ok = is_google_calendar_configured()
    ocr_caps = ocr_engine_capabilities()
    return ProviderStatusResponse(
        keyless_ready=True,
        ocr={
            "available": True,
            "engines": ["pdfplumber", "pdfium", "tesseract"] if tess_ok else ["pdfplumber", "pdfium"],
            "tesseract_installed": tess_ok,
            "tesseract_lang": settings.TESSERACT_LANG,
            "capabilities": ocr_caps,
            "vision": get_vision_provider_status(),
        },
        retrieval={
            "mode": "hybrid_terminology_sql_and_bm25",
            "available": True,
        },
        speech=get_speech_provider_status(),
        llm={
            "provider": settings.LLM_PROVIDER,
            "configured": llm_configured,
            "status": "available" if llm_configured else "key_not_set",
            "local_llm_enabled": settings.LOCAL_LLM_ENABLED,
        },
        calendar={
            "local_calendar": {"available": True, "timezone": settings.DEFAULT_TIMEZONE},
            "ics_export": {"available": True},
            "google_calendar": {
                "configured": gcal_ok,
                "status": "configured_oauth_pending" if gcal_ok else "key_not_set",
            },
        },
        storage={
            "database_backend": "sqlite" if settings.DATABASE_URL.startswith("sqlite") else "postgresql",
            "upload_dir": settings.UPLOAD_DIR,
            "cloud_note": "Deploy backend with durable persistent volume/object storage and managed PostgreSQL; avoid ephemeral serverless filesystems (e.g. Vercel /tmp) for patient files or SQLite.",
        },
    )


@router.post("/auth/session", response_model=AuthSessionResponse, tags=["auth"])
async def issue_auth_session(
    body: AuthSessionRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> AuthSessionResponse:
    """Create a fresh private synthetic workspace or reuse its authenticated cookie."""
    settings = get_settings()
    if not settings.DEMO_MODE or body.profile_id:
        raise HTTPException(403, "Only a new isolated synthetic session can be issued here.")
    previous = request.cookies.get(SESSION_COOKIE)
    if previous:
        try:
            profile_id = verify_session_token(previous)
        except HTTPException:
            profile_id = ""
        if len(demo_membership(profile_id)) == 3 and await db.get(PatientProfile, profile_id):
            return AuthSessionResponse(profile_id=profile_id, expires_in_seconds=0)
    profile_id = "demo-" + uuid.uuid4().hex
    for member, (name, lang) in zip(demo_membership(profile_id), (
        ("Demo Patient · Synthetic", "ta"), ("Demo Patient Two · Synthetic", "en"),
        ("Demo Family Caregiver · Synthetic", "en"),
    )):
        db.add(PatientProfile(id=member, display_name=name, preferred_language=lang,
                              is_synthetic=True, voice_consent_granted=False))
    await db.commit()
    token, ttl = create_session_token(profile_id)
    response.set_cookie(SESSION_COOKIE, token, max_age=ttl, httponly=True,
                        secure=settings.APP_ENV == "production", samesite="strict", path="/")
    return AuthSessionResponse(profile_id=profile_id, expires_in_seconds=ttl)


@router.get("/profiles", response_model=List[ProfileOut], tags=["profiles"])
async def list_profiles(
    actor_id: str = Depends(get_actor_profile_id),
    db: AsyncSession = Depends(get_db),
) -> List[ProfileOut]:
    rows = (await db.execute(select(PatientProfile).where(
        PatientProfile.id.in_(demo_membership(actor_id))))).scalars().all()
    settings = get_settings()
    out: List[ProfileOut] = []
    for p in rows:
        if settings.DEMO_MODE and not p.is_synthetic:
            continue
        out.append(
            ProfileOut(
                id=p.id,
                display_name=p.display_name,
                preferred_language=p.preferred_language,
                is_synthetic=p.is_synthetic,
                voice_consent_granted=p.voice_consent_granted,
                blood_group=p.blood_group,
                emergency_contact_name=p.emergency_contact_name,
                emergency_contact_phone=p.emergency_contact_phone,
                allergies=json.loads(p.allergies_json or "[]"),
                conditions=json.loads(p.conditions_json or "[]"),
            )
        )
    return out


@router.post("/profiles/{profile_id}/voice-consent", response_model=ProfileOut, tags=["profiles"])
async def update_voice_consent(
    profile_id: str,
    body: VoiceConsentRequest,
    actor_id: str = Depends(get_actor_profile_id),
    db: AsyncSession = Depends(get_db),
) -> ProfileOut:
    profile_id = selected_profile(actor_id, profile_id)
    await authorize_patient_access(db, actor_id, profile_id, "read_docs")
    prof = (await db.execute(select(PatientProfile).where(PatientProfile.id == profile_id))).scalar_one()
    if actor_id != profile_id:
        raise HTTPException(403, "Voice consent must be set by the profile owner.")
    prof.preferred_language = body.preferred_language
    prof.voice_consent_granted = body.voice_consent_granted
    await record_audit_event(
        db, profile_id, actor_id, "voice_consent_update", "patient_profile", profile_id, "allow",
        f"lang={body.preferred_language},consent={body.voice_consent_granted}"
    )
    await db.commit()
    await db.refresh(prof)
    return ProfileOut(
        id=prof.id,
        display_name=prof.display_name,
        preferred_language=prof.preferred_language,
        is_synthetic=prof.is_synthetic,
        voice_consent_granted=prof.voice_consent_granted,
        blood_group=prof.blood_group,
        emergency_contact_name=prof.emergency_contact_name,
        emergency_contact_phone=prof.emergency_contact_phone,
        allergies=json.loads(prof.allergies_json or "[]"),
        conditions=json.loads(prof.conditions_json or "[]"),
    )


@router.post("/profiles/{profile_id}/consent", tags=["profiles"])
async def set_caregiver_consent(
    profile_id: str,
    body: ConsentRequest,
    actor_id: str = Depends(get_actor_profile_id),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    profile_id = selected_profile(actor_id, profile_id)
    if len(demo_membership(actor_id)) > 1:
        grantee = selected_profile(actor_id, body.grantee_profile_id)
        if grantee not in demo_membership(actor_id) or grantee == actor_id:
            raise HTTPException(403, "Caregiver must be another member of this synthetic session.")
        body.grantee_profile_id = grantee
    if actor_id != profile_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the patient profile owner can manage consent.")
    existing = (
        await db.execute(
            select(ConsentGrant).where(
                ConsentGrant.patient_id == profile_id,
                ConsentGrant.grantee_profile_id == body.grantee_profile_id,
                ConsentGrant.scope == body.scope,
            )
        )
    ).scalar_one_or_none()
    if existing:
        existing.active = body.granted
    else:
        db.add(
            ConsentGrant(
                id=f"cns-{uuid.uuid4().hex[:10]}",
                patient_id=profile_id,
                grantee_profile_id=body.grantee_profile_id,
                scope=body.scope,
                active=body.granted,
            )
        )
    await record_audit_event(
        db, profile_id, actor_id, "caregiver_consent", "consent_grant", body.grantee_profile_id, "allow",
        f"scope={body.scope},granted={body.granted}"
    )
    await db.commit()
    return {"patient_id": profile_id, "grantee_profile_id": body.grantee_profile_id, "scope": body.scope, "granted": body.granted}


@router.get("/profiles/{profile_id}/consent", tags=["profiles"])
async def list_caregiver_consents(
    profile_id: str,
    actor_id: str = Depends(get_actor_profile_id),
    db: AsyncSession = Depends(get_db),
) -> List[Dict[str, Any]]:
    profile_id = selected_profile(actor_id, profile_id)
    await authorize_patient_access(db, actor_id, profile_id, "read_docs")
    grants = (
        await db.execute(select(ConsentGrant).where(ConsentGrant.patient_id == profile_id))
    ).scalars().all()
    return [
        {
            "id": g.id,
            "grantee_profile_id": g.grantee_profile_id,
            "scope": g.scope,
            "active": g.active,
            "updated_at": g.updated_at.isoformat(),
        }
        for g in grants
    ]


@router.post("/documents", response_model=DocumentUploadResponse, status_code=status.HTTP_201_CREATED, tags=["documents"])
async def upload_document(
    file: UploadFile = File(...),
    profile_id: Optional[str] = Form(default=None),
    actor_id: str = Depends(get_actor_profile_id),
    db: AsyncSession = Depends(get_db),
) -> DocumentUploadResponse:
    target_patient = selected_profile(actor_id, profile_id)
    if target_patient != actor_id:
        raise HTTPException(403, "Uploads require the selected profile's ownership.")
    await authorize_patient_access(db, actor_id, target_patient, "read_docs")
    settings = get_settings()
    if settings.PUBLIC_DEMO:
        raise HTTPException(403, "Use the synthetic fixture loader in the public demo.")
    payload = await file.read(settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024 + 1)
    mime_type = validate_upload_bytes(file.filename or "upload.pdf", file.content_type, payload)
    sha256_hash = compute_sha256(payload)

    # Check duplicate within same patient only
    dup = (
        await db.execute(
            select(Document).where(
                Document.patient_id == target_patient,
                Document.sha256_hash == sha256_hash,
            )
        )
    ).scalar_one_or_none()
    if dup is not None:
        return DocumentUploadResponse(
            document_id=dup.id,
            patient_id=dup.patient_id,
            title=dup.title,
            document_type=dup.document_type,
            status=dup.status,
            page_count=dup.page_count,
            overall_confidence=dup.overall_confidence,
            is_duplicate=True,
            injection_detected=dup.injection_detected,
            injection_flags=json.loads(dup.injection_flags_json or "[]"),
            low_confidence_fields=json.loads(dup.low_confidence_fields_json or "[]"),
        )

    settings = get_settings()
    doc_id = f"doc-{uuid.uuid4().hex[:12]}"
    safe_name = sanitize_filename(file.filename or "document.pdf")
    patient_dir = Path(settings.UPLOAD_DIR) / target_patient
    patient_dir.mkdir(parents=True, exist_ok=True)
    saved_path = patient_dir / f"{doc_id}_{safe_name}"
    saved_path.write_bytes(payload)

    previews_dir = patient_dir / "previews"
    bundle = await create_and_ingest_document(
        db,
        doc_id=doc_id,
        patient_id=target_patient,
        original_filename=file.filename or safe_name,
        safe_filename=safe_name,
        mime_type=mime_type,
        file_size_bytes=len(payload),
        sha256_hash=sha256_hash,
        saved_path=saved_path,
        previews_dir=previews_dir,
        is_synthetic=True,
    )

    await record_audit_event(
        db, target_patient, actor_id, "document_upload", "document", doc_id, "allow",
        f"type={bundle.document_type},pages={bundle.page_count},stage={bundle.processing_stage},injection={bundle.injection_detected}"
    )
    await db.commit()

    return DocumentUploadResponse(
        document_id=doc_id,
        patient_id=target_patient,
        title=bundle.title,
        document_type=bundle.document_type,
        status=bundle.status,
        processing_stage=bundle.processing_stage,
        index_status=bundle.index_status,
        page_count=bundle.page_count,
        overall_confidence=bundle.overall_confidence,
        is_duplicate=False,
        injection_detected=bundle.injection_detected,
        injection_flags=bundle.injection_flags,
        low_confidence_fields=bundle.low_confidence_fields,
        quality_flags=bundle.quality_flags,
        quality_suggestions=bundle.quality_suggestions,
        extracted_observations=len(bundle.observations),
        extracted_medications=len(bundle.medications),
        proposed_tasks=len(bundle.tasks),
        bill_items=len(bundle.bill_items),
    )


def _safe_json_obj(raw: Optional[str]) -> Optional[Dict[str, Any]]:
    if not raw:
        return None
    try:
        val = json.loads(raw)
        return val if isinstance(val, dict) else None
    except Exception:
        return None


def _serialize_observation(o: Observation) -> Dict[str, Any]:
    return {
        "id": o.id,
        "document_id": o.document_id,
        "page_number": o.page_number,
        "metric_name": o.metric_name,
        "canonical_metric": o.canonical_metric,
        "value_numeric": o.value_numeric,
        "value_text": o.value_text,
        "unit": o.unit,
        "normalized_unit": getattr(o, "normalized_unit", None),
        "qualitative_value": getattr(o, "qualitative_value", None),
        "operator_symbol": getattr(o, "operator_symbol", None),
        "reference_range": o.reference_range,
        "status_flag": o.status_flag,
        "observed_date": o.observed_date,
        "report_date": getattr(o, "report_date", None),
        "confidence": o.confidence,
        "needs_review": o.needs_review,
        "extraction_engine": getattr(o, "extraction_engine", "hybrid"),
        "verification_status": getattr(o, "verification_status", "unverified"),
        "bbox": _safe_json_obj(getattr(o, "bbox_json", None)),
        "source_snippet": o.source_snippet,
    }


@router.get("/documents", tags=["documents"])
async def list_documents(
    profile: Optional[str] = Query(default=None),
    actor_id: str = Depends(get_actor_profile_id),
    db: AsyncSession = Depends(get_db),
) -> List[Dict[str, Any]]:
    target = selected_profile(actor_id, profile)
    await authorize_patient_access(db, actor_id, target, "read_docs")
    docs = (
        await db.execute(
            select(Document).where(Document.patient_id == target).order_by(Document.created_at.desc())
        )
    ).scalars().all()
    return [
        {
            "document_id": d.id,
            "patient_id": d.patient_id,
            "title": d.title,
            "original_filename": d.original_filename,
            "document_type": d.document_type,
            "facility": d.facility,
            "document_date": d.document_date,
            "page_count": d.page_count,
            "status": d.status,
            "processing_stage": getattr(d, "processing_stage", "READY"),
            "index_status": getattr(d, "index_status", "indexed"),
            "overall_confidence": d.overall_confidence,
            "injection_detected": d.injection_detected,
            "created_at": d.created_at.isoformat(),
        }
        for d in docs
    ]


@router.get("/documents/{document_id}/status", response_model=DocumentStatusResponse, tags=["documents"])
async def get_document_status(
    document_id: str,
    actor_id: str = Depends(get_actor_profile_id),
    db: AsyncSession = Depends(get_db),
) -> DocumentStatusResponse:
    doc = (await db.execute(select(Document).where(Document.id == document_id))).scalar_one_or_none()
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    await authorize_patient_access(db, actor_id, doc.patient_id, "read_docs")

    pages = (
        await db.execute(
            select(DocumentPage).where(DocumentPage.document_id == document_id).order_by(DocumentPage.page_number)
        )
    ).scalars().all()
    obs = (await db.execute(select(Observation).where(Observation.document_id == document_id))).scalars().all()
    meds = (await db.execute(select(MedicationInstruction).where(MedicationInstruction.document_id == document_id))).scalars().all()
    tasks = (await db.execute(select(CareTask).where(CareTask.document_id == document_id))).scalars().all()
    runs = (
        await db.execute(
            select(ExtractionRun).where(ExtractionRun.document_id == document_id).order_by(ExtractionRun.started_at.desc())
        )
    ).scalars().all()

    return DocumentStatusResponse(
        document_id=doc.id,
        patient_id=doc.patient_id,
        title=doc.title,
        original_filename=doc.original_filename,
        document_type=doc.document_type,
        facility=doc.facility,
        document_date=doc.document_date,
        status=doc.status,
        processing_stage=getattr(doc, "processing_stage", "READY"),
        index_status=getattr(doc, "index_status", "indexed"),
        extraction_version=getattr(doc, "extraction_version", "2.0"),
        page_count=doc.page_count,
        overall_confidence=doc.overall_confidence,
        low_confidence_fields=json.loads(doc.low_confidence_fields_json or "[]"),
        quality_flags=json.loads(getattr(doc, "quality_flags_json", "[]") or "[]"),
        quality_suggestions=json.loads(getattr(doc, "quality_suggestions_json", "[]") or "[]"),
        injection_detected=doc.injection_detected,
        injection_flags=json.loads(doc.injection_flags_json or "[]"),
        pages=[
            {
                "page_number": p.page_number,
                "raw_text": p.raw_text,
                "ocr_engine": p.ocr_engine,
                "confidence": p.confidence,
                "preview_url": f"/documents/{doc.id}/pages/{p.page_number}/preview",
                "width": getattr(p, "width", 0),
                "height": getattr(p, "height", 0),
                "has_embedded_text": getattr(p, "has_embedded_text", False),
                "has_images": getattr(p, "has_images", False),
                "is_mixed_page": getattr(p, "is_mixed_page", False),
                "ocr_details": _safe_json_obj(getattr(p, "ocr_details_json", None)) or {},
            }
            for p in pages
        ],
        observations=[_serialize_observation(o) for o in obs],
        medications=[
            {
                "id": m.id,
                "document_id": m.document_id,
                "page_number": m.page_number,
                "medication_name": m.medication_name,
                "strength": m.strength,
                "dosage_instruction": m.dosage_instruction,
                "timing_rule": m.timing_rule,
                "frequency": m.frequency,
                "prescribed_date": m.prescribed_date,
                "confidence": m.confidence,
                "needs_review": m.needs_review,
                "conflict_with_id": m.conflict_with_id,
                "source_snippet": m.source_snippet,
            }
            for m in meds
        ],
        tasks=[
            {
                "id": t.id,
                "document_id": t.document_id,
                "page_number": t.page_number,
                "task_type": t.task_type,
                "title": t.title,
                "generic_title": t.generic_title,
                "description": t.description,
                "scheduled_at": t.scheduled_at,
                "all_day": t.all_day,
                "timezone": t.timezone,
                "date_ambiguous": t.date_ambiguous,
                "ambiguity_prompt": t.ambiguity_prompt,
                "status": t.status,
                "idempotency_key": t.idempotency_key,
                "google_sync_status": t.google_sync_status,
                "google_event_id": t.google_event_id,
                "source_snippet": t.source_snippet,
            }
            for t in tasks
        ],
        extraction_runs=[
            {
                "id": r.id,
                "run_version": r.run_version,
                "engine_summary": r.engine_summary,
                "status": r.status,
                "processing_stage": r.processing_stage,
                "pages_processed": r.pages_processed,
                "observations_extracted": r.observations_extracted,
                "overall_confidence": r.overall_confidence,
                "started_at": r.started_at.isoformat() if r.started_at else None,
                "completed_at": r.completed_at.isoformat() if r.completed_at else None,
            }
            for r in runs
        ],
    )


@router.get("/documents/{document_id}/source", tags=["documents"])
async def download_document_source(
    document_id: str,
    actor_id: str = Depends(get_actor_profile_id),
    db: AsyncSession = Depends(get_db),
) -> FileResponse:
    doc = (await db.execute(select(Document).where(Document.id == document_id))).scalar_one_or_none()
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    await authorize_patient_access(db, actor_id, doc.patient_id, "read_docs")
    p = Path(doc.file_path)
    if not p.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source file missing from storage.")
    return FileResponse(path=str(p), media_type=doc.mime_type, filename=doc.safe_filename)


@router.get("/documents/{document_id}/pages/{page_number}/preview", tags=["documents"])
async def get_document_page_preview(
    document_id: str,
    page_number: int,
    actor_id: str = Depends(get_actor_profile_id),
    db: AsyncSession = Depends(get_db),
) -> FileResponse:
    doc = (await db.execute(select(Document).where(Document.id == document_id))).scalar_one_or_none()
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    await authorize_patient_access(db, actor_id, doc.patient_id, "read_docs")
    page = (
        await db.execute(
            select(DocumentPage).where(
                DocumentPage.document_id == document_id,
                DocumentPage.page_number == page_number,
            )
        )
    ).scalar_one_or_none()
    if page is None or not page.preview_image_path or not Path(page.preview_image_path).exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Page preview not available.")
    return FileResponse(path=page.preview_image_path, media_type="image/png")


@router.delete("/documents/{document_id}", tags=["documents"])
async def delete_document(
    document_id: str,
    actor_id: str = Depends(get_actor_profile_id),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    doc = (await db.execute(select(Document).where(Document.id == document_id))).scalar_one_or_none()
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    if actor_id != doc.patient_id:
        raise HTTPException(403, "Only the profile owner may delete this document.")
    await authorize_patient_access(db, actor_id, doc.patient_id, "read_docs")
    try:
        await remove_document(db, doc, actor_id)
    except (OSError, ValueError) as exc:
        raise HTTPException(500, "Document deletion could not safely complete.") from exc
    return {"deleted": True, "document_id": document_id,
            "calendar_notice": "Confirmed local reminders were detached. Previously exported events remain in the external calendar."}


@router.get("/documents/{document_id}/observations", tags=["documents"])
async def get_document_observations(
    document_id: str,
    actor_id: str = Depends(get_actor_profile_id),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    doc = (await db.execute(select(Document).where(Document.id == document_id))).scalar_one_or_none()
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    await authorize_patient_access(db, actor_id, doc.patient_id, "read_docs")
    obs = (
        await db.execute(
            select(Observation).where(Observation.document_id == document_id).order_by(Observation.page_number)
        )
    ).scalars().all()
    ver_rows = (
        await db.execute(
            select(VerificationRecord)
            .where(VerificationRecord.document_id == document_id)
            .order_by(VerificationRecord.created_at.desc())
        )
    ).scalars().all()
    return {
        "document_id": doc.id,
        "patient_id": doc.patient_id,
        "status": doc.status,
        "processing_stage": getattr(doc, "processing_stage", "READY"),
        "overall_confidence": doc.overall_confidence,
        "observations": [_serialize_observation(o) for o in obs],
        "verifications": [
            {
                "id": v.id,
                "observation_id": v.observation_id,
                "action": v.action,
                "original_value_text": v.original_value_text,
                "verified_value_text": v.verified_value_text,
                "verified_by": v.verified_by,
                "note": v.note,
                "created_at": v.created_at.isoformat(),
            }
            for v in ver_rows
        ],
    }


@router.get("/documents/{document_id}/text", tags=["documents"])
async def get_document_text(
    document_id: str,
    actor_id: str = Depends(get_actor_profile_id),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    doc = (await db.execute(select(Document).where(Document.id == document_id))).scalar_one_or_none()
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    await authorize_patient_access(db, actor_id, doc.patient_id, "read_docs")
    pages = (
        await db.execute(
            select(DocumentPage).where(DocumentPage.document_id == document_id).order_by(DocumentPage.page_number)
        )
    ).scalars().all()
    return {
        "document_id": doc.id,
        "title": doc.title,
        "page_count": doc.page_count,
        "full_text": "\n\n".join(p.raw_text for p in pages if p.raw_text),
        "pages": [
            {
                "page_number": p.page_number,
                "raw_text": p.raw_text,
                "ocr_engine": p.ocr_engine,
                "confidence": p.confidence,
                "is_mixed_page": getattr(p, "is_mixed_page", False),
                "ocr_details": _safe_json_obj(getattr(p, "ocr_details_json", None)) or {},
            }
            for p in pages
        ],
    }


@router.post("/documents/{document_id}/reprocess", tags=["documents"])
async def reprocess_document_endpoint(
    document_id: str,
    actor_id: str = Depends(get_actor_profile_id),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    doc = (await db.execute(select(Document).where(Document.id == document_id))).scalar_one_or_none()
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    if actor_id != doc.patient_id:
        raise HTTPException(status_code=403, detail="Only the profile owner may reprocess this document.")
    await authorize_patient_access(db, actor_id, doc.patient_id, "read_docs")

    settings = get_settings()
    previews_dir = Path(settings.UPLOAD_DIR) / doc.patient_id / "previews"
    try:
        bundle = await reprocess_existing_document(db, doc, previews_dir)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    await record_audit_event(
        db, doc.patient_id, actor_id, "document_reprocess", "document", doc.id, "allow",
        f"stage={bundle.processing_stage},observations={len(bundle.observations)}"
    )
    await db.commit()
    return {
        "document_id": doc.id,
        "status": doc.status,
        "processing_stage": bundle.processing_stage,
        "index_status": bundle.index_status,
        "extraction_version": bundle.extraction_version,
        "overall_confidence": bundle.overall_confidence,
        "extracted_observations": len(bundle.observations),
        "extracted_medications": len(bundle.medications),
        "proposed_tasks": len(bundle.tasks),
        "low_confidence_fields": bundle.low_confidence_fields,
    }


@router.post("/observations/{observation_id}/verify", tags=["observations"])
async def verify_observation_endpoint(
    observation_id: str,
    body: ObservationVerifyRequest,
    actor_id: str = Depends(get_actor_profile_id),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    obs = (await db.execute(select(Observation).where(Observation.id == observation_id))).scalar_one_or_none()
    if obs is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Observation not found.")
    if actor_id != obs.patient_id:
        raise HTTPException(status_code=403, detail="Only the profile owner may verify extracted observations.")
    await authorize_patient_access(db, actor_id, obs.patient_id, "read_docs")

    orig_val = obs.value_text
    orig_unit = obs.unit
    orig_ref = obs.reference_range

    new_val = (body.verified_value_text or obs.value_text).strip()
    new_unit = body.verified_unit.strip() if body.verified_unit is not None else obs.unit
    new_ref = body.verified_reference_range.strip() if body.verified_reference_range is not None else obs.reference_range

    vr = VerificationRecord(
        id=f"ver-{uuid.uuid4().hex[:12]}",
        patient_id=obs.patient_id,
        document_id=obs.document_id,
        observation_id=obs.id,
        entity_type="observation",
        entity_id=obs.id,
        verified_by=actor_id,
        action=body.action,
        original_value_text=orig_val,
        verified_value_text=new_val,
        original_unit=orig_unit,
        verified_unit=new_unit,
        original_reference_range=orig_ref,
        verified_reference_range=new_ref,
        note=body.note,
    )
    db.add(vr)

    if body.action in {"verified", "corrected"}:
        obs.value_text = new_val
        try:
            obs.value_numeric = float(new_val)
        except ValueError:
            pass
        obs.unit = new_unit
        if new_unit:
            obs.normalized_unit = new_unit
        obs.reference_range = new_ref
        obs.status_flag = _compute_status_flag(
            obs.value_numeric,
            getattr(obs, "operator_symbol", None),
            getattr(obs, "qualitative_value", None),
            obs.reference_range,
        )
        obs.verification_status = body.action
        obs.needs_review = False
        obs.confidence = max(float(obs.confidence or 0.0), 0.99)
    else:
        obs.verification_status = "flagged"
        obs.needs_review = True

    await record_audit_event(
        db,
        obs.patient_id,
        actor_id,
        "observation_verify",
        "observation",
        obs.id,
        "allow",
        f"action={body.action},metric={obs.canonical_metric}",
    )
    await db.commit()
    return {
        "verification_id": vr.id,
        "observation": _serialize_observation(obs),
        "preserved_source_snippet": obs.source_snippet,
    }


@router.get("/search/status", tags=["documents"])
async def get_search_index_status(
    profile: Optional[str] = Query(default=None),
    actor_id: str = Depends(get_actor_profile_id),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    target = selected_profile(actor_id, profile)
    await authorize_patient_access(db, actor_id, target, "read_docs")
    docs = (await db.execute(select(Document).where(Document.patient_id == target))).scalars().all()
    spans = (await db.execute(select(DocumentSpan).where(DocumentSpan.patient_id == target))).scalars().all()
    obs = (await db.execute(select(Observation).where(Observation.patient_id == target))).scalars().all()
    return {
        "patient_id": target,
        "document_count": len(docs),
        "indexed_documents": sum(1 for d in docs if getattr(d, "index_status", "indexed") == "indexed"),
        "span_count": len(spans),
        "observation_count": len(obs),
        "unverified_observations": sum(1 for o in obs if o.needs_review),
        "stages": {
            stage: sum(1 for d in docs if getattr(d, "processing_stage", "READY") == stage)
            for stage in sorted({getattr(d, "processing_stage", "READY") for d in docs})
        },
    }



@router.get("/observations", tags=["observations"])
async def get_observations(
    profile: Optional[str] = Query(default=None),
    actor_id: str = Depends(get_actor_profile_id),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    target = selected_profile(actor_id, profile)
    await authorize_patient_access(db, actor_id, target, "read_docs")
    obs = (await db.execute(select(Observation).where(Observation.patient_id == target))).scalars().all()
    meds = (await db.execute(select(MedicationInstruction).where(MedicationInstruction.patient_id == target))).scalars().all()
    comparisons = await compare_observations_compatible(db, target)
    return {
        "patient_id": target,
        "observations": [_serialize_observation(o) for o in obs],
        "medications": [
            {
                "id": m.id,
                "document_id": m.document_id,
                "page_number": m.page_number,
                "medication_name": m.medication_name,
                "strength": m.strength,
                "dosage_instruction": m.dosage_instruction,
                "timing_rule": m.timing_rule,
                "prescribed_date": m.prescribed_date,
                "conflict_with_id": m.conflict_with_id,
                "source_snippet": m.source_snippet,
            }
            for m in meds
        ],
        "comparisons": comparisons,
    }


@router.get("/observations/compare", tags=["observations"])
async def compare_observations(
    profile: Optional[str] = Query(default=None),
    metric: Optional[str] = Query(default=None, max_length=128),
    actor_id: str = Depends(get_actor_profile_id),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    target = selected_profile(actor_id, profile)
    await authorize_patient_access(db, actor_id, target, "read_docs")
    comparisons = await compare_observations_compatible(
        db, target, metric_filter=metric
    )
    return {"patient_id": target, "comparisons": comparisons}


@router.get("/timeline", tags=["graph"])
async def get_timeline(
    profile: Optional[str] = Query(default=None),
    actor_id: str = Depends(get_actor_profile_id),
    db: AsyncSession = Depends(get_db),
) -> List[Dict[str, Any]]:
    target = selected_profile(actor_id, profile)
    await authorize_patient_access(db, actor_id, target, "read_docs")
    return await build_timeline(db, target)


@router.get("/graph", tags=["graph"])
async def get_health_graph(
    profile: Optional[str] = Query(default=None),
    actor_id: str = Depends(get_actor_profile_id),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    target = selected_profile(actor_id, profile)
    await authorize_patient_access(db, actor_id, target, "read_docs")
    return await build_health_graph(db, target)


@router.post("/query", response_model=QueryResponse, tags=["rag"])
async def query_records(
    body: QueryRequest,
    actor_id: str = Depends(get_actor_profile_id),
    db: AsyncSession = Depends(get_db),
) -> QueryResponse:
    target = selected_profile(actor_id, body.profile_id)
    await authorize_patient_access(db, actor_id, target, "read_docs")
    public_session_id = body.session_id or "default"
    res = await run_grounded_query(
        db,
        target,
        body.question,
        body.language,
        session_id=actor_id + ":" + public_session_id,
    )
    await record_audit_event(
        db, target, actor_id, "rag_query", "patient_profile", target, "allow",
        f"intent={res['intent']},grounded={res['grounded']},mode={res.get('generation_mode', 'deterministic')}"
    )
    await db.commit()
    res["session_id"] = public_session_id
    return QueryResponse(**res)


@router.get("/care-tasks", response_model=List[CareTaskOut], tags=["calendar"])
async def list_care_tasks(
    profile: Optional[str] = Query(default=None),
    actor_id: str = Depends(get_actor_profile_id),
    db: AsyncSession = Depends(get_db),
) -> List[CareTaskOut]:
    target = selected_profile(actor_id, profile)
    await authorize_patient_access(db, actor_id, target, "read_docs")
    tasks = (
        await db.execute(select(CareTask).where(CareTask.patient_id == target).order_by(CareTask.created_at.desc()))
    ).scalars().all()
    return [
        CareTaskOut(
            id=t.id,
            document_id=t.document_id,
            page_number=t.page_number,
            task_type=t.task_type,
            title=t.title,
            generic_title=t.generic_title,
            description=t.description,
            scheduled_at=t.scheduled_at,
            all_day=t.all_day,
            timezone=t.timezone,
            date_ambiguous=t.date_ambiguous,
            ambiguity_prompt=t.ambiguity_prompt,
            status=t.status,
            idempotency_key=t.idempotency_key,
            google_sync_status=t.google_sync_status,
            google_event_id=t.google_event_id,
            source_snippet=t.source_snippet,
        )
        for t in tasks
    ]


@router.post("/care-tasks", response_model=CareTaskOut, status_code=status.HTTP_201_CREATED, tags=["calendar"])
async def create_care_task(
    body: CareTaskCreateRequest,
    actor_id: str = Depends(get_actor_profile_id),
    db: AsyncSession = Depends(get_db),
) -> CareTaskOut:
    t = CareTask(
        id=f"tsk-{uuid.uuid4().hex[:12]}",
        patient_id=actor_id,
        document_id=body.document_id,
        task_type=body.task_type,
        title=body.title,
        generic_title="Scheduled Healthcare Follow-up",
        description=body.description,
        scheduled_at=body.scheduled_at,
        all_day=body.all_day,
        timezone="Asia/Kolkata",
        date_ambiguous=body.scheduled_at is None,
        status="proposed",
        source_snippet=body.description or body.title,
    )
    db.add(t)
    await db.commit()
    await db.refresh(t)
    return CareTaskOut(
        id=t.id,
        document_id=t.document_id,
        page_number=t.page_number,
        task_type=t.task_type,
        title=t.title,
        generic_title=t.generic_title,
        description=t.description,
        scheduled_at=t.scheduled_at,
        all_day=t.all_day,
        timezone=t.timezone,
        date_ambiguous=t.date_ambiguous,
        ambiguity_prompt=t.ambiguity_prompt,
        status=t.status,
        idempotency_key=t.idempotency_key,
        google_sync_status=t.google_sync_status,
        google_event_id=t.google_event_id,
        source_snippet=t.source_snippet,
    )


@router.post("/actions/{action_id}/confirm", response_model=ActionConfirmResponse, tags=["calendar"])
async def confirm_action(
    action_id: str,
    body: ActionConfirmRequest,
    actor_id: str = Depends(get_actor_profile_id),
    db: AsyncSession = Depends(get_db),
) -> ActionConfirmResponse:
    replay = (
        await db.execute(select(CareTask).where(CareTask.idempotency_key == body.idempotency_key))
    ).scalar_one_or_none()
    if replay is not None:
        await authorize_patient_access(db, actor_id, replay.patient_id, "schedule_tasks")
        return await confirm_care_action(db, replay.patient_id, actor_id, action_id, body)
    task = (await db.execute(select(CareTask).where(CareTask.id == action_id))).scalar_one_or_none()
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Care task action not found.")
    await authorize_patient_access(db, actor_id, task.patient_id, "schedule_tasks")
    return await confirm_care_action(db, task.patient_id, actor_id, action_id, body)


@router.get("/calendar/google/auth-url", tags=["calendar"])
async def google_calendar_auth_url(
    actor_id: str = Depends(get_actor_profile_id),
) -> Dict[str, Any]:
    out = build_google_auth_url(state=actor_id)
    out["token_authorized"] = bool(get_google_access_token(actor_id))
    return out


@router.post("/calendar/google/callback", tags=["calendar"])
async def google_calendar_callback(
    body: GoogleOAuthCallbackRequest,
    actor_id: str = Depends(get_actor_profile_id),
) -> Dict[str, Any]:
    return await exchange_google_oauth_code(actor_id, body.code, body.redirect_uri)


@router.get("/care-tasks/{task_id}/ics", tags=["calendar"])
async def download_ics(
    task_id: str,
    generic: bool = Query(default=True),
    actor_id: str = Depends(get_actor_profile_id),
    db: AsyncSession = Depends(get_db),
) -> Response:
    task = (await db.execute(select(CareTask).where(CareTask.id == task_id))).scalar_one_or_none()
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Care task not found.")
    await authorize_patient_access(db, actor_id, task.patient_id, "read_docs")
    ics_bytes = build_ics_bytes(task, use_generic_title=generic)
    return Response(
        content=ics_bytes,
        media_type="text/calendar",
        headers={"Content-Disposition": f'attachment; filename="medras-{task.id}.ics"'},
    )


@router.post("/teachback", response_model=TeachBackResponse, tags=["teachback"])
async def verify_teachback(
    body: TeachBackRequest,
    actor_id: str = Depends(get_actor_profile_id),
    db: AsyncSession = Depends(get_db),
) -> TeachBackResponse:
    return await evaluate_teachback(db, actor_id, body)


@router.post("/voice/transcribe", tags=["speech"])
async def voice_transcribe(
    file: UploadFile = File(...),
    language: str = Form(default="ta-IN"),
    mode: Optional[str] = Form(default=None),
    actor_id: str = Depends(get_actor_profile_id),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    profile = await db.get(PatientProfile, actor_id)
    if profile is None or not profile.voice_consent_granted:
        raise HTTPException(403, "Enable voice transcription consent before sending audio.")
    audio_bytes = await file.read(5 * 1024 * 1024 + 1)
    if len(audio_bytes) > 5 * 1024 * 1024:
        raise HTTPException(413, "Audio exceeds the 5 MiB limit.")
    return await transcribe_audio_bytes(
        audio_bytes,
        file.filename or "audio.wav",
        language,
        mode=mode,
    )


@router.post("/voice/synthesize", tags=["speech"])
async def voice_synthesize(
    body: SpeechSynthesizeRequest, actor_id: str = Depends(get_actor_profile_id),
) -> Dict[str, Any]:
    return await synthesize_speech_text(
        body.text,
        language=body.language,
        model=body.model,
        speaker=body.speaker,
        pace=body.pace,
        sample_rate=body.sample_rate,
        codec=body.codec,
        protected_terms=body.protected_terms,
    )


@router.post("/voice/synthesize/stream", tags=["speech"])
async def voice_synthesize_stream(
    body: SpeechSynthesizeRequest, actor_id: str = Depends(get_actor_profile_id),
):
    settings = get_settings()
    if not settings.SARVAM_API_KEY or settings.SPEECH_PROVIDER.lower() != "sarvam":
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "status": "provider_unavailable",
                "provider": settings.SPEECH_PROVIDER,
                "message": "Streaming neural TTS requires SARVAM_API_KEY and SPEECH_PROVIDER=sarvam. Use browser speechSynthesis fallback.",
            },
        )
    codec = (body.codec or settings.SARVAM_TTS_CODEC or "mp3").lower()
    media_type = "audio/wav" if codec == "wav" else "audio/mpeg"
    return StreamingResponse(
        stream_speech_chunks(
            body.text,
            language=body.language,
            model=body.model,
            speaker=body.speaker,
            pace=body.pace,
            sample_rate=body.sample_rate,
            codec=codec,
            protected_terms=body.protected_terms,
        ),
        media_type=media_type,
        headers={"X-Speech-Provider": "sarvam", "X-Speech-Model": body.model or settings.SARVAM_TTS_MODEL},
    )


@router.post("/shield/screen", tags=["safety"])
async def shield_screen(body: ShieldScreenRequest) -> Dict[str, Any]:
    res = screen_healthcare_message(body.message_text, body.language)
    return {
        "risk_level": res.risk_level,
        "language": res.language,
        "detected_urls": res.detected_urls,
        "indicators": res.indicators,
        "injection_detected": res.injection_detected,
        "explanation": res.explanation,
        "guidance": res.guidance,
        "links_opened": False,
    }


@router.get("/bills/audit", tags=["safety"])
async def bills_audit(
    profile: Optional[str] = Query(default=None),
    actor_id: str = Depends(get_actor_profile_id),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    target = selected_profile(actor_id, profile)
    await authorize_patient_access(db, actor_id, target, "read_docs")
    items = (await db.execute(select(BillLineItem).where(BillLineItem.patient_id == target))).scalars().all()
    if not items:
        return {"items": [], "audit": {"needs_review": False, "notice": "No medical bill items uploaded yet."}}
    stated = items[0].stated_document_total
    audit = audit_bill_items(
        [
            {
                "description": i.description,
                "quantity": i.quantity,
                "unit_price": i.unit_price,
                "line_total": i.line_total,
            }
            for i in items
        ],
        stated,
    )
    return {
        "items": [
            {
                "id": i.id,
                "document_id": i.document_id,
                "page_number": i.page_number,
                "description": i.description,
                "quantity": i.quantity,
                "unit_price": i.unit_price,
                "line_total": i.line_total,
                "is_duplicate_candidate": i.is_duplicate_candidate,
                "arithmetic_mismatch": i.arithmetic_mismatch,
            }
            for i in items
        ],
        "audit": audit,
    }


@router.get("/passport", tags=["reach"])
async def emergency_passport(
    profile: Optional[str] = Query(default=None),
    actor_id: str = Depends(get_actor_profile_id),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    target = selected_profile(actor_id, profile)
    await authorize_patient_access(db, actor_id, target, "read_docs")
    prof = (await db.execute(select(PatientProfile).where(PatientProfile.id == target))).scalar_one()
    meds = (await db.execute(select(MedicationInstruction).where(MedicationInstruction.patient_id == target))).scalars().all()
    return {
        "patient_id": prof.id,
        "display_name": prof.display_name,
        "is_synthetic": prof.is_synthetic,
        "blood_group": prof.blood_group or "Not recorded",
        "allergies": json.loads(prof.allergies_json or "[]"),
        "recorded_conditions": json.loads(prof.conditions_json or "[]"),
        "active_medications": [
            {
                "medication_name": m.medication_name,
                "strength": m.strength,
                "instruction": m.dosage_instruction,
                "prescribed_date": m.prescribed_date,
                "document_id": m.document_id,
                "page": m.page_number,
            }
            for m in meds
        ],
        "emergency_contact": {
            "name": prof.emergency_contact_name,
            "phone": prof.emergency_contact_phone,
        },
        "generated_at": datetime.now(ZoneInfo("Asia/Kolkata")).isoformat(),
        "emergency_notice": "For urgent care in India, call 108 or 112. MEDRAS does not dispatch ambulances or diagnose.",
    }


@router.get("/reach/facilities", tags=["reach"])
async def reach_facilities(
    lat: float = Query(default=13.04),
    lon: float = Query(default=80.25),
    limit: int = Query(default=4, ge=1, le=10),
) -> Dict[str, Any]:
    return find_nearest_facilities(lat=lat, lon=lon, limit=limit)


@router.get("/audit-log", tags=["safety"])
async def get_audit_log(
    actor_id: str = Depends(get_actor_profile_id),
    db: AsyncSession = Depends(get_db),
) -> List[Dict[str, Any]]:
    rows = (
        await db.execute(
            select(AuditEvent)
            .where(AuditEvent.patient_id == actor_id)
            .order_by(AuditEvent.created_at.desc())
            .limit(50)
        )
    ).scalars().all()
    return [
        {
            "id": r.id,
            "action": r.action,
            "resource_type": r.resource_type,
            "resource_id": r.resource_id,
            "outcome": r.outcome,
            "details_redacted": r.details_redacted,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/demo/load-fixtures", tags=["demo"])
async def load_demo_fixtures(
    actor_id: str = Depends(get_actor_profile_id),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Generate and ingest synthetic DEMO-001 PDFs through the real ingestion pipeline."""
    settings = get_settings()
    if not settings.DEMO_MODE:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Disabled outside DEMO_MODE.")

    from io import BytesIO
    from reportlab.pdfgen import canvas

    target_patient = actor_id
    await authorize_patient_access(db, actor_id, target_patient, "read_docs")

    sample_specs = [
        (
            "synthetic_lab_report_1.pdf",
            "Sample City Diagnostics Lab Report",
            [
                f"Patient ID: {target_patient} (Synthetic)",
                "Facility: Sample City Diagnostics Lab",
                "Reported: 15 Oct 2026",
                "Hemoglobin: 11.2 g/dL (Ref: 12.0 - 15.5)",
                "HbA1c: 7.8 % (Ref: 4.0 - 5.6)",
                "Fasting Glucose: 142 mg/dL (Ref: 70 - 100)",
            ],
        ),
        (
            "synthetic_lab_report_2.pdf",
            "Sample City Diagnostics Lab Report (Follow-up)",
            [
                f"Patient ID: {target_patient} (Synthetic)",
                "Facility: Sample City Diagnostics Lab",
                "Reported: 20 Nov 2026",
                "Hemoglobin: 12.6 g/dL (Ref: 12.0 - 15.5)",
                "HbA1c: 6.9 % (Ref: 4.0 - 5.6)",
                "Fasting Glucose: 7.1 mmol/L",
                "Creatinine: MISSING mg/dL",
            ],
        ),
        (
            "synthetic_discharge_summary.pdf",
            "Sample General Hospital Discharge Summary",
            [
                f"Patient ID: {target_patient} (Synthetic)",
                "Facility: Sample General Hospital",
                "Discharged: 22 Nov 2026",
                "Rx: Medicine A 500mg - Take 1 tablet after breakfast once daily",
                "Follow-up appointment on 5 Dec 2026 at 10:00 AM",
            ],
        ),
        (
            "synthetic_hospital_bill.pdf",
            "Sample Hospital Itemized Bill",
            [
                f"Patient ID: {target_patient} (Synthetic)",
                "Facility: Sample General Hospital",
                "Issued: 22 Nov 2026",
                "Lab Blood Panel | Qty: 1 | Unit: 600 | Total: 600",
                "Lab Blood Panel | Qty: 1 | Unit: 600 | Total: 600",
                "Consultation Fee | Qty: 1 | Unit: 500 | Total: 700",
                "Grand Total: 2500",
            ],
        ),
    ]

    patient_dir = Path(settings.UPLOAD_DIR) / target_patient
    patient_dir.mkdir(parents=True, exist_ok=True)
    previews_dir = patient_dir / "previews"
    loaded_ids: List[str] = []

    for fname, title, lines in sample_specs:
        output = BytesIO()
        pdf_doc = canvas.Canvas(output, pagesize=(595, 842), invariant=True)
        pdf_doc.setFillColorRGB(.92, .86, .97)
        pdf_doc.rect(36, 778, 523, 36, stroke=False, fill=True)
        pdf_doc.setFillColorRGB(.09, .10, .12)
        pdf_doc.setFont("Helvetica", 9)
        pdf_doc.drawString(48, 792, f"SYNTHETIC TEST FIXTURE - NOT MEDICAL ADVICE ({target_patient})")
        pdf_doc.setFont("Helvetica-Bold", 15)
        pdf_doc.drawString(48, 750, title)
        pdf_doc.setFont("Helvetica", 11)
        for row, line in enumerate(lines):
            pdf_doc.drawString(48, 716 - row * 22, line)
        pdf_doc.save()
        payload = output.getvalue()

        sha = compute_sha256(payload)
        fixture_key = f"synthetic-demo-v1-{fname}"
        dup = (
            await db.execute(
                select(Document).where(
                    Document.patient_id == target_patient,
                    Document.safe_filename == fixture_key,
                    Document.is_synthetic.is_(True),
                )
            )
        ).scalar_one_or_none()
        if dup is not None:
            loaded_ids.append(dup.id)
            continue

        doc_id = f"doc-{uuid.uuid4().hex[:12]}"
        saved_path = patient_dir / f"{doc_id}_{fname}"
        saved_path.write_bytes(payload)
        await create_and_ingest_document(
            db,
            doc_id=doc_id,
            patient_id=target_patient,
            original_filename=fname,
            safe_filename=fixture_key,
            mime_type="application/pdf",
            file_size_bytes=len(payload),
            sha256_hash=sha,
            saved_path=saved_path,
            previews_dir=previews_dir,
            is_synthetic=True,
        )
        loaded_ids.append(doc_id)

    await db.commit()
    return {"loaded_count": len(loaded_ids), "document_ids": loaded_ids, "patient_id": target_patient}
