"""Remove a source and its derivatives, detaching separately confirmed events."""
from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import record_audit_event
from app.models.care_task import CareTask, TeachBackAttempt
from app.models.document import Document, DocumentPage, DocumentSpan
from app.models.extraction import ExtractionRun, VerificationRecord
from app.models.observation import BillLineItem, MedicationInstruction, Observation
from app.services.retrieval.conversation import session_memory

RETAINED_TASK_STATUSES = ("confirmed", "synced", "completed")


async def remove_document(db: AsyncSession, doc: Document, actor_id: str) -> None:
    document_id, patient_id = doc.id, doc.patient_id
    root = Path(get_settings().UPLOAD_DIR).resolve()
    previews = (await db.scalars(select(DocumentPage.preview_image_path)
                                .where(DocumentPage.document_id == document_id))).all()
    paths = {Path(value).resolve() for value in [doc.file_path, *previews] if value}
    if any(not path.is_relative_to(root) or path == root for path in paths):
        raise ValueError("Source file falls outside the managed uploads directory.")

    instruction_ids = select(MedicationInstruction.id).where(MedicationInstruction.document_id == document_id)
    with TemporaryDirectory(prefix=".delete-", dir=root) as staging:
        moved = []
        try:
            for path in paths:
                if path.is_file():
                    staged = Path(staging) / str(len(moved))
                    path.rename(staged)
                    moved.append((path, staged))
            await db.execute(delete(TeachBackAttempt).where(
                TeachBackAttempt.patient_id == patient_id, TeachBackAttempt.instruction_id.in_(instruction_ids)))
            await db.execute(update(MedicationInstruction).where(
                MedicationInstruction.patient_id == patient_id,
                MedicationInstruction.conflict_with_id.in_(instruction_ids)
            ).values(conflict_with_id=None))
            await db.execute(delete(CareTask).where(
                CareTask.document_id == document_id, CareTask.status.not_in(RETAINED_TASK_STATUSES)))
            await db.execute(update(CareTask).where(CareTask.document_id == document_id).values(
                document_id=None,
                page_number=1,
                source_snippet="",
                title="Confirmed care reminder",
                generic_title="Confirmed care reminder",
                description=None,
            ))
            for table in (
                VerificationRecord,
                ExtractionRun,
                DocumentSpan,
                DocumentPage,
                BillLineItem,
                Observation,
                MedicationInstruction,
            ):
                await db.execute(delete(table).where(table.document_id == document_id))
            await db.delete(doc)
            await record_audit_event(db, patient_id, actor_id, "document_delete", "document", document_id,
                                     "allow", "Document and its source-derived rows removed")
            await db.commit()
        except BaseException:
            await db.rollback()
            for path, staged in reversed(moved):
                staged.rename(path)
            raise
    # BM25, timeline and graph are computed from database rows. No external index file is written.
    session_memory.clear_session(patient_id)
