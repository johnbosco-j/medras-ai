"""
Document lifecycle orchestration and database persistence pipeline for MEDRAS AI.

Manages lifecycle transitions:
UPLOADED -> PROCESSING -> EXTRACTED -> INDEXING -> READY | PARTIAL | REVIEW_REQUIRED | FAILED

Provides shared persistence and safe reprocessing without overwriting existing
user-verified VerificationRecord corrections.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.care_task import CareTask
from app.models.document import Document, DocumentPage, DocumentSpan
from app.models.extraction import ExtractionRun, VerificationRecord
from app.models.observation import BillLineItem, MedicationInstruction, Observation
from app.services.document.ingestor import IngestedDocumentBundle, ingest_document_file
from app.services.retrieval.conversation import session_memory


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _check_med_conflict(new_med: Dict[str, Any], existing_meds: List[MedicationInstruction]) -> Optional[str]:
    new_name = new_med["medication_name"].lower().strip()
    new_timing = (new_med.get("timing_rule") or "").lower()
    for ex in existing_meds:
        if ex.medication_name.lower().strip() == new_name:
            ex_timing = (ex.timing_rule or "").lower()
            if new_timing and ex_timing and new_timing != ex_timing:
                return ex.id
            if ex.dosage_instruction.lower() != new_med["dosage_instruction"].lower():
                return ex.id
    return None


async def _persist_bundle_children(
    db: AsyncSession,
    *,
    doc_id: str,
    patient_id: str,
    run_id: str,
    bundle: IngestedDocumentBundle,
    verified_obs_overrides: Optional[Dict[Tuple[int, str], VerificationRecord]] = None,
) -> None:
    """Persist pages, spans, observations, medications, tasks, and bill items for an ingested bundle."""
    for p in bundle.pages:
        db.add(
            DocumentPage(
                id=f"pg-{uuid.uuid4().hex[:12]}",
                document_id=doc_id,
                patient_id=patient_id,
                page_number=p["page_number"],
                raw_text=p["raw_text"],
                ocr_engine=p["ocr_engine"],
                confidence=p["confidence"],
                preview_image_path=p["preview_image_path"],
                width=int(p.get("width", 0)),
                height=int(p.get("height", 0)),
                has_embedded_text=bool(p.get("has_embedded_text", False)),
                has_images=bool(p.get("has_images", False)),
                is_mixed_page=bool(p.get("is_mixed_page", False)),
                ocr_details_json=json.dumps(
                    {
                        "lines": p.get("lines", []),
                        "tables": p.get("tables", []),
                        "details": p.get("ocr_details", {}),
                    }
                ),
            )
        )

    for sp in bundle.spans:
        db.add(
            DocumentSpan(
                id=f"sp-{uuid.uuid4().hex[:12]}",
                document_id=doc_id,
                patient_id=patient_id,
                page_number=sp["page_number"],
                span_type=sp["span_type"],
                text=sp["text"],
                char_start=sp["char_start"],
                char_end=sp["char_end"],
                confidence=sp["confidence"],
                bbox_json=sp.get("bbox_json"),
            )
        )

    for obs in bundle.observations:
        obs_payload = dict(obs)
        obs_payload["extraction_run_id"] = run_id

        # Preserve prior user-verified value if document was reprocessed
        override = (
            verified_obs_overrides.get((obs_payload["page_number"], obs_payload["canonical_metric"]))
            if verified_obs_overrides
            else None
        )
        if override is not None:
            obs_payload["value_text"] = override.verified_value_text
            try:
                obs_payload["value_numeric"] = float(override.verified_value_text)
            except (TypeError, ValueError):
                pass
            if override.verified_unit:
                obs_payload["unit"] = override.verified_unit
                obs_payload["normalized_unit"] = override.verified_unit
            if override.verified_reference_range:
                obs_payload["reference_range"] = override.verified_reference_range
            obs_payload["verification_status"] = "verified"
            obs_payload["needs_review"] = False

        new_obs_id = f"obs-{uuid.uuid4().hex[:12]}"
        if override is not None:
            override.observation_id = new_obs_id

        db.add(
            Observation(
                id=new_obs_id,
                patient_id=patient_id,
                document_id=doc_id,
                **obs_payload,
            )
        )

    existing_meds = (
        await db.execute(select(MedicationInstruction).where(MedicationInstruction.patient_id == patient_id))
    ).scalars().all()
    for med in bundle.medications:
        conflict_id = _check_med_conflict(med, existing_meds)
        med_row = MedicationInstruction(
            id=f"med-{uuid.uuid4().hex[:12]}",
            patient_id=patient_id,
            document_id=doc_id,
            conflict_with_id=conflict_id,
            **med,
        )
        db.add(med_row)
        existing_meds.append(med_row)

    for task in bundle.tasks:
        db.add(
            CareTask(
                id=f"tsk-{uuid.uuid4().hex[:12]}",
                patient_id=patient_id,
                document_id=doc_id,
                status="proposed",
                **task,
            )
        )

    for bill in bundle.bill_items:
        db.add(
            BillLineItem(
                id=f"bil-{uuid.uuid4().hex[:12]}",
                patient_id=patient_id,
                document_id=doc_id,
                **bill,
            )
        )


async def create_and_ingest_document(
    db: AsyncSession,
    *,
    doc_id: str,
    patient_id: str,
    original_filename: str,
    safe_filename: str,
    mime_type: str,
    file_size_bytes: int,
    sha256_hash: str,
    saved_path: Path,
    previews_dir: Path,
    is_synthetic: bool = True,
) -> IngestedDocumentBundle:
    """
    Create Document & ExtractionRun with explicit lifecycle stages, ingest file,
    and persist extracted artifacts into SQLite/PostgreSQL.
    """
    run_id = f"run-{uuid.uuid4().hex[:12]}"
    started_at = _utcnow()

    # Extraction can take several seconds. Finish it before acquiring SQLite's writer lock.
    bundle = ingest_document_file(doc_id, saved_path, mime_type, safe_filename, previews_dir)

    doc_row = Document(
        id=doc_id,
        patient_id=patient_id,
        original_filename=original_filename,
        safe_filename=safe_filename,
        mime_type=mime_type,
        file_size_bytes=file_size_bytes,
        sha256_hash=sha256_hash,
        file_path=str(saved_path),
        document_type="unknown",
        title="Processing Medical Document",
        status="processing",
        processing_stage="PROCESSING",
        index_status="pending",
        extraction_version="2.0",
        is_synthetic=is_synthetic,
    )
    db.add(doc_row)
    await db.flush()

    doc_row.document_type = bundle.document_type
    doc_row.title = bundle.title
    doc_row.facility = bundle.facility
    doc_row.document_date = bundle.document_date
    doc_row.page_count = bundle.page_count
    doc_row.status = bundle.status
    doc_row.processing_stage = bundle.processing_stage
    doc_row.index_status = bundle.index_status
    doc_row.extraction_version = bundle.extraction_version
    doc_row.overall_confidence = bundle.overall_confidence
    doc_row.low_confidence_fields_json = json.dumps(bundle.low_confidence_fields)
    doc_row.quality_flags_json = json.dumps(bundle.quality_flags)
    doc_row.quality_suggestions_json = json.dumps(bundle.quality_suggestions)
    doc_row.injection_detected = bundle.injection_detected
    doc_row.injection_flags_json = json.dumps(bundle.injection_flags)

    engines = sorted({str(p.get("ocr_engine", "hybrid")) for p in bundle.pages})
    db.add(
        ExtractionRun(
            id=run_id,
            document_id=doc_id,
            patient_id=patient_id,
            run_version=bundle.extraction_version,
            engine_summary=", ".join(engines) or "hybrid",
            status=bundle.status,
            processing_stage=bundle.processing_stage,
            pages_processed=bundle.page_count,
            observations_extracted=len(bundle.observations),
            overall_confidence=bundle.overall_confidence,
            notes_json=json.dumps(
                {
                    "quality_flags": bundle.quality_flags,
                    "low_confidence_count": len(bundle.low_confidence_fields),
                }
            ),
            started_at=started_at,
            completed_at=_utcnow(),
        )
    )

    await _persist_bundle_children(
        db,
        doc_id=doc_id,
        patient_id=patient_id,
        run_id=run_id,
        bundle=bundle,
    )
    session_memory.clear_session(patient_id)
    return bundle


async def reprocess_existing_document(
    db: AsyncSession,
    doc: Document,
    previews_dir: Path,
) -> IngestedDocumentBundle:
    """
    Re-run Document Intelligence 2.0 on an existing stored file cleanly without
    deleting prior ExtractionRuns or VerificationRecords.
    """
    file_path = Path(doc.file_path)
    if not file_path.is_file():
        raise FileNotFoundError(f"Original uploaded file not found for {doc.id}")

    # Collect existing user-verified corrections keyed by (page_number, canonical_metric)
    prior_obs = {
        o.id: o
        for o in (await db.execute(select(Observation).where(Observation.document_id == doc.id))).scalars().all()
    }
    ver_rows = (
        await db.execute(
            select(VerificationRecord)
            .where(VerificationRecord.document_id == doc.id)
            .order_by(VerificationRecord.created_at.asc())
        )
    ).scalars().all()
    verified_overrides: Dict[tuple, VerificationRecord] = {}
    for vr in ver_rows:
        if vr.observation_id and vr.observation_id in prior_obs and vr.action in {"verified", "corrected"}:
            po = prior_obs[vr.observation_id]
            verified_overrides[(po.page_number, po.canonical_metric)] = vr

    run_id = f"run-{uuid.uuid4().hex[:12]}"
    started_at = _utcnow()
    bundle = ingest_document_file(doc.id, file_path, doc.mime_type, doc.safe_filename, previews_dir)

    # Clear derived unconfirmed artifacts before inserting refreshed run output
    await db.execute(delete(DocumentSpan).where(DocumentSpan.document_id == doc.id))
    await db.execute(delete(DocumentPage).where(DocumentPage.document_id == doc.id))
    await db.execute(delete(Observation).where(Observation.document_id == doc.id))
    await db.execute(delete(MedicationInstruction).where(MedicationInstruction.document_id == doc.id))
    await db.execute(delete(BillLineItem).where(BillLineItem.document_id == doc.id))
    await db.execute(
        delete(CareTask).where(
            CareTask.document_id == doc.id,
            CareTask.status.not_in(("confirmed", "synced", "completed")),
        )
    )

    doc.document_type = bundle.document_type
    doc.title = bundle.title
    doc.facility = bundle.facility
    doc.document_date = bundle.document_date
    doc.page_count = bundle.page_count
    doc.status = bundle.status
    doc.processing_stage = bundle.processing_stage
    doc.index_status = bundle.index_status
    doc.extraction_version = bundle.extraction_version
    doc.overall_confidence = bundle.overall_confidence
    doc.low_confidence_fields_json = json.dumps(bundle.low_confidence_fields)
    doc.quality_flags_json = json.dumps(bundle.quality_flags)
    doc.quality_suggestions_json = json.dumps(bundle.quality_suggestions)
    doc.injection_detected = bundle.injection_detected
    doc.injection_flags_json = json.dumps(bundle.injection_flags)

    engines = sorted({str(p.get("ocr_engine", "hybrid")) for p in bundle.pages})
    db.add(
        ExtractionRun(
            id=run_id,
            document_id=doc.id,
            patient_id=doc.patient_id,
            run_version=bundle.extraction_version,
            engine_summary=", ".join(engines) or "hybrid",
            status=bundle.status,
            processing_stage=bundle.processing_stage,
            pages_processed=bundle.page_count,
            observations_extracted=len(bundle.observations),
            overall_confidence=bundle.overall_confidence,
            notes_json=json.dumps({"reprocessed": True, "preserved_verifications": len(verified_overrides)}),
            started_at=started_at,
            completed_at=_utcnow(),
        )
    )

    await _persist_bundle_children(
        db,
        doc_id=doc.id,
        patient_id=doc.patient_id,
        run_id=run_id,
        bundle=bundle,
        verified_obs_overrides=verified_overrides,
    )
    session_memory.clear_session(doc.patient_id)
    return bundle
