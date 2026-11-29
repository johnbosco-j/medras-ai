"""
Personal Health Knowledge Graph & Timeline builder.
Connects Patient -> Documents -> Observations / Medications / CareTasks / BillItems.
"""
from __future__ import annotations

import json
from typing import Any, Dict, List

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.care_task import CareTask
from app.models.document import Document
from app.models.observation import BillLineItem, MedicationInstruction, Observation
from app.models.patient import PatientProfile


async def build_health_graph(db: AsyncSession, patient_id: str) -> Dict[str, Any]:
    profile = (
        await db.execute(select(PatientProfile).where(PatientProfile.id == patient_id))
    ).scalar_one_or_none()
    docs = (await db.execute(select(Document).where(Document.patient_id == patient_id))).scalars().all()
    obs = (await db.execute(select(Observation).where(Observation.patient_id == patient_id))).scalars().all()
    meds = (await db.execute(select(MedicationInstruction).where(MedicationInstruction.patient_id == patient_id))).scalars().all()
    tasks = (await db.execute(select(CareTask).where(CareTask.patient_id == patient_id))).scalars().all()
    bills = (await db.execute(select(BillLineItem).where(BillLineItem.patient_id == patient_id))).scalars().all()

    nodes: List[Dict[str, Any]] = []
    edges: List[Dict[str, Any]] = []

    if profile:
        nodes.append(
            {
                "id": f"patient:{profile.id}",
                "kind": "patient",
                "label": profile.display_name,
                "meta": {"language": profile.preferred_language, "synthetic": profile.is_synthetic},
            }
        )
        for idx, cond in enumerate(json.loads(profile.conditions_json or "[]")):
            cid = f"cond:{idx}"
            nodes.append({"id": cid, "kind": "condition", "label": cond, "meta": {"recorded": True}})
            edges.append({"source": f"patient:{profile.id}", "target": cid, "relation": "recorded_condition"})

    for d in docs:
        did = f"doc:{d.id}"
        nodes.append(
            {
                "id": did,
                "kind": "document",
                "label": d.title,
                "meta": {"type": d.document_type, "date": d.document_date, "confidence": d.overall_confidence},
            }
        )
        edges.append({"source": f"patient:{patient_id}", "target": did, "relation": "uploaded_record"})

    for o in obs:
        oid = f"obs:{o.id}"
        nodes.append(
            {
                "id": oid,
                "kind": "observation",
                "label": f"{o.metric_name}: {o.value_text} {o.unit or ''}".strip(),
                "meta": {"date": o.observed_date, "status": o.status_flag, "page": o.page_number},
            }
        )
        edges.append({"source": f"doc:{o.document_id}", "target": oid, "relation": "evidenced_by"})

    for m in meds:
        mid = f"med:{m.id}"
        nodes.append(
            {
                "id": mid,
                "kind": "medication",
                "label": f"{m.medication_name} {m.strength or ''}".strip(),
                "meta": {"timing": m.timing_rule, "conflict": bool(m.conflict_with_id), "page": m.page_number},
            }
        )
        edges.append({"source": f"doc:{m.document_id}", "target": mid, "relation": "instructed_in"})
        if m.conflict_with_id:
            edges.append({"source": mid, "target": f"med:{m.conflict_with_id}", "relation": "conflicts_with"})

    for t in tasks:
        tid = f"task:{t.id}"
        nodes.append(
            {
                "id": tid,
                "kind": "care_task",
                "label": t.title,
                "meta": {"status": t.status, "scheduled_at": t.scheduled_at, "timezone": t.timezone},
            }
        )
        if t.document_id:
            edges.append({"source": f"doc:{t.document_id}", "target": tid, "relation": "proposed_action"})
        else:
            edges.append({"source": f"patient:{patient_id}", "target": tid, "relation": "care_task"})

    for b in bills:
        bid = f"bill:{b.id}"
        nodes.append(
            {
                "id": bid,
                "kind": "expense",
                "label": f"{b.description}: {b.line_total}",
                "meta": {"mismatch": b.arithmetic_mismatch, "duplicate": b.is_duplicate_candidate},
            }
        )
        edges.append({"source": f"doc:{b.document_id}", "target": bid, "relation": "billed_item"})

    return {"patient_id": patient_id, "nodes": nodes, "edges": edges}


async def build_timeline(db: AsyncSession, patient_id: str) -> List[Dict[str, Any]]:
    docs = (await db.execute(select(Document).where(Document.patient_id == patient_id))).scalars().all()
    doc_map = {d.id: d for d in docs}
    obs = (await db.execute(select(Observation).where(Observation.patient_id == patient_id))).scalars().all()
    meds = (await db.execute(select(MedicationInstruction).where(MedicationInstruction.patient_id == patient_id))).scalars().all()
    tasks = (await db.execute(select(CareTask).where(CareTask.patient_id == patient_id))).scalars().all()

    events: List[Dict[str, Any]] = []
    for d in docs:
        events.append(
            {
                "id": d.id,
                "date": d.document_date or d.created_at.strftime("%Y-%m-%d"),
                "kind": "document",
                "title": d.title,
                "subtitle": f"{d.document_type} ({d.page_count} page{'s' if d.page_count != 1 else ''})",
                "document_id": d.id,
                "page": 1,
            }
        )
    for o in obs:
        events.append(
            {
                "id": o.id,
                "date": o.observed_date or "unknown",
                "kind": "observation",
                "title": f"{o.metric_name}: {o.value_text} {o.unit or ''}".strip(),
                "subtitle": f"Status: {o.status_flag} · Ref: {o.reference_range or 'N/A'}",
                "document_id": o.document_id,
                "page": o.page_number,
            }
        )
    for m in meds:
        events.append(
            {
                "id": m.id,
                "date": m.prescribed_date or "unknown",
                "kind": "medication",
                "title": f"{m.medication_name} {m.strength or ''}".strip(),
                "subtitle": m.dosage_instruction,
                "document_id": m.document_id,
                "page": m.page_number,
            }
        )
    for t in tasks:
        events.append(
            {
                "id": t.id,
                "date": (t.scheduled_at or "")[:10] or "unknown",
                "kind": "care_task",
                "title": t.title,
                "subtitle": f"Status: {t.status} · TZ: {t.timezone}",
                "document_id": t.document_id,
                "page": t.page_number,
                "document_title": doc_map[t.document_id].title if t.document_id in doc_map else None,
            }
        )

    events.sort(key=lambda e: e["date"], reverse=True)
    return events
