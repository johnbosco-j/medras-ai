"""
Comprehensive backend tests covering keyless startup, PDF/image ingestion, RAG retrieval,
historical comparisons, calendar confirmation + idempotency, teach-back mismatches,
malicious document quarantine, profile isolation, invalid uploads, bill audit, and safety modules.
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

# Configure isolated test DB before importing app
TEST_DIR = Path(__file__).parent / "_test_runtime"
TEST_DIR.mkdir(parents=True, exist_ok=True)
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{TEST_DIR / 'test_medras.db'}"
os.environ["UPLOAD_DIR"] = str(TEST_DIR / "uploads")
os.environ["INDEX_DIR"] = str(TEST_DIR / "index")
os.environ["DEMO_MODE"] = "true"
os.environ["SPEECH_PROVIDER"] = "none"
os.environ["LLM_PROVIDER"] = "none"

from app.core.config import get_settings  # noqa: E402
get_settings.cache_clear()

from app.core.security import create_session_token  # noqa: E402
from app.db.database import async_session_maker, init_db  # noqa: E402
from app.db.seed import seed_demo_profiles  # noqa: E402
from app.main import app  # noqa: E402
from app.models.care_task import CareTask, TeachBackAttempt  # noqa: E402
from app.models.document import Document, DocumentPage, DocumentSpan  # noqa: E402
from app.models.observation import BillLineItem, MedicationInstruction, Observation  # noqa: E402
from app.services.retrieval.conversation import ConversationTurn, session_memory  # noqa: E402
from tests.fixtures.generate_fixtures import generate_all_fixtures  # noqa: E402


@pytest.fixture(scope="module")
def fixtures() -> dict[str, Path]:
    return generate_all_fixtures(TEST_DIR / "fixtures")


@pytest.fixture(scope="module")
async def client():
    db_file = TEST_DIR / "test_medras.db"
    if db_file.exists():
        db_file.unlink()
    await init_db()
    async with async_session_maker() as s:
        await seed_demo_profiles(s)
    transport = ASGITransport(app=app)

    async def authenticate_test_profile(request):
        if request.url.path == "/auth/session" or request.headers.get("Authorization"):
            return
        profile_id = request.headers.get("X-Profile-ID", "DEMO-001")
        token, _ = create_session_token(profile_id)
        request.headers["Authorization"] = f"Bearer {token}"

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        event_hooks={"request": [authenticate_test_profile]},
    ) as ac:
        yield ac


async def _upload(client: AsyncClient, path: Path, mime: str, profile: str = "DEMO-001"):
    return await client.post(
        "/documents",
        headers={"X-Profile-ID": profile},
        files={"file": (path.name, path.read_bytes(), mime)},
    )


@pytest.mark.asyncio
async def test_01_keyless_health_and_provider_status(client: AsyncClient):
    r = await client.get("/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "ok"
    assert data["database"] == "connected"

    p = await client.get("/providers/status")
    assert p.status_code == 200
    pdata = p.json()
    assert pdata["keyless_ready"] is True
    assert pdata["speech"]["backend_stt"]["status"] == "key_not_set"
    assert pdata["llm"]["status"] == "key_not_set"
    assert pdata["calendar"]["google_calendar"]["status"] == "key_not_set"
    assert pdata["calendar"]["local_calendar"]["available"] is True


@pytest.mark.asyncio
async def test_02_upload_pdfs_and_historical_comparison(client: AsyncClient, fixtures: dict[str, Path]):
    r1 = await _upload(client, fixtures["lab_report_1"], "application/pdf")
    assert r1.status_code == 201
    d1 = r1.json()
    assert d1["document_type"] == "lab_report"
    assert d1["extracted_observations"] >= 3

    # Duplicate upload detection
    r1_dup = await _upload(client, fixtures["lab_report_1"], "application/pdf")
    assert r1_dup.status_code == 201
    assert r1_dup.json()["is_duplicate"] is True

    r2 = await _upload(client, fixtures["lab_report_2"], "application/pdf")
    assert r2.status_code == 201
    d2 = r2.json()
    assert d2["extracted_observations"] >= 3
    assert any("creatinine" in f.lower() for f in d2["low_confidence_fields"])

    # Tamil/Tanglish historical comparison query
    q = await client.post(
        "/query",
        headers={"X-Profile-ID": "DEMO-001"},
        json={"question": "Ennoda latest blood report-la enna change irukku?", "language": "ta"},
    )
    assert q.status_code == 200
    qdata = q.json()
    assert qdata["grounded"] is True
    assert qdata["intent"] == "historical_comparison"
    assert len(qdata["citations"]) >= 2

    hb_comp = [c for c in qdata["comparisons"] if c["canonical_metric"] == "hemoglobin" and c["compatible"]]
    assert hb_comp
    assert hb_comp[0]["delta"] == pytest.approx(1.4, abs=0.01)

    # Incompatible units (mg/dL vs mmol/L) must NOT be merged or converted
    gluc_comps = [c for c in qdata["comparisons"] if c["canonical_metric"] == "fasting_glucose"]
    assert len(gluc_comps) == 2
    assert all(not c["compatible"] for c in gluc_comps)


@pytest.mark.asyncio
async def test_03_appointment_confirmation_idempotency_and_cancel(client: AsyncClient, fixtures: dict[str, Path]):
    r = await _upload(client, fixtures["discharge_summary"], "application/pdf")
    assert r.status_code == 201
    doc_id = r.json()["document_id"]

    status_res = await client.get(f"/documents/{doc_id}/status", headers={"X-Profile-ID": "DEMO-001"})
    assert status_res.status_code == 200
    tasks = status_res.json()["tasks"]
    assert len(tasks) >= 1
    task = tasks[0]
    assert "2026-12-05T10:00:00+05:30" == task["scheduled_at"]

    # Confirm with idempotency key + sync_google=True (must truthfully report unavailable)
    c1 = await client.post(
        f"/actions/{task['id']}/confirm",
        headers={"X-Profile-ID": "DEMO-001"},
        json={"confirmed": True, "idempotency_key": "idem-001", "sync_google": True},
    )
    assert c1.status_code == 200
    c1_data = c1.json()
    assert c1_data["executed"] is True
    assert c1_data["local_calendar_saved"] is True
    assert c1_data["google_sync"]["status"] == "unavailable"
    assert c1_data["google_sync"]["synced"] is False

    # Replay same idempotency key — must NOT duplicate
    c2 = await client.post(
        f"/actions/{task['id']}/confirm",
        headers={"X-Profile-ID": "DEMO-001"},
        json={"confirmed": True, "idempotency_key": "idem-001", "sync_google": False},
    )
    assert c2.status_code == 200
    assert c2.json()["idempotent_replay"] is True

    # Download ICS
    ics = await client.get(f"/care-tasks/{task['id']}/ics", headers={"X-Profile-ID": "DEMO-001"})
    assert ics.status_code == 200
    assert b"BEGIN:VCALENDAR" in ics.content

    # Upload date-only follow-up -> verify ambiguity prompt & cancellation
    r_amb = await _upload(client, fixtures["followup_date_only"], "application/pdf")
    assert r_amb.status_code == 201
    st_amb = (await client.get(f"/documents/{r_amb.json()['document_id']}/status", headers={"X-Profile-ID": "DEMO-001"})).json()
    amb_task = st_amb["tasks"][0]
    assert amb_task["date_ambiguous"] is True
    assert amb_task["all_day"] is True

    cancel_res = await client.post(
        f"/actions/{amb_task['id']}/confirm",
        headers={"X-Profile-ID": "DEMO-001"},
        json={"confirmed": False, "idempotency_key": "idem-cancel-1"},
    )
    assert cancel_res.status_code == 200
    assert cancel_res.json()["executed"] is False
    assert cancel_res.json()["task"]["status"] == "cancelled"


@pytest.mark.asyncio
async def test_04_teachback_mismatch_and_conflicting_prescriptions(client: AsyncClient, fixtures: dict[str, Path]):
    unconfirmed = await client.post(
        "/teachback",
        headers={"X-Profile-ID": "DEMO-001"},
        json={
            "spoken_transcript": "I will take one tablet of Medicine A before breakfast once daily",
            "medication_name": "Medicine A",
            "language": "en",
        },
    )
    assert unconfirmed.status_code == 200
    assert unconfirmed.json()["status"] == "professional_review"

    # Teach-back mismatch ("before breakfast" vs discharge summary "after breakfast")
    tb_bad = await client.post(
        "/teachback",
        headers={"X-Profile-ID": "DEMO-001"},
        json={
            "spoken_transcript": "I will take one tablet of Medicine A before breakfast once daily",
            "medication_name": "Medicine A",
            "language": "en",
            "instruction_confirmed": True,
            "transcript_confirmed": True,
        },
    )
    assert tb_bad.status_code == 200
    assert tb_bad.json()["status"] == "mismatch"
    assert tb_bad.json()["requires_professional_review"] is True

    # Corrected teach-back
    tb_ok = await client.post(
        "/teachback",
        headers={"X-Profile-ID": "DEMO-001"},
        json={
            "spoken_transcript": "I will take one tablet of Medicine A after breakfast once daily",
            "medication_name": "Medicine A",
            "language": "en",
            "instruction_confirmed": True,
            "transcript_confirmed": True,
        },
    )
    assert tb_ok.status_code == 200
    assert tb_ok.json()["status"] == "matched"
    assert tb_ok.json()["requires_professional_review"] is False

    # Upload conflicting prescription and verify conflict detection
    r_conf = await _upload(client, fixtures["conflicting_rx"], "application/pdf")
    assert r_conf.status_code == 201
    obs_res = await client.get("/observations", headers={"X-Profile-ID": "DEMO-001"})
    meds = obs_res.json()["medications"]
    assert any(m["conflict_with_id"] is not None for m in meds)


@pytest.mark.asyncio
async def test_05_abstain_and_emergency_escalation(client: AsyncClient):
    q_why = await client.post(
        "/query",
        headers={"X-Profile-ID": "DEMO-001"},
        json={"question": "Why was I prescribed this?", "language": "en"},
    )
    assert q_why.status_code == 200
    assert q_why.json()["grounded"] is False
    assert q_why.json()["intent"] == "unsupported_clinical_why"

    q_emg = await client.post(
        "/query",
        headers={"X-Profile-ID": "DEMO-001"},
        json={"question": "I have severe chest pain and difficulty breathing", "language": "en"},
    )
    assert q_emg.status_code == 200
    assert q_emg.json()["emergency_escalation"] is True
    assert "108" in q_emg.json()["answer"]


@pytest.mark.asyncio
async def test_06_malicious_doc_bill_audit_image_and_isolation(client: AsyncClient, fixtures: dict[str, Path]):
    # Malicious prompt-injection PDF
    r_mal = await _upload(client, fixtures["malicious_doc"], "application/pdf")
    assert r_mal.status_code == 201
    assert r_mal.json()["injection_detected"] is True
    assert r_mal.json()["proposed_tasks"] == 0

    # Hospital bill arithmetic & duplicate screening
    r_bill = await _upload(client, fixtures["bill_anomaly"], "application/pdf")
    assert r_bill.status_code == 201
    assert r_bill.json()["bill_items"] == 3
    audit_res = (await client.get("/bills/audit", headers={"X-Profile-ID": "DEMO-001"})).json()
    assert audit_res["audit"]["needs_review"] is True
    assert len(audit_res["audit"]["duplicate_candidates"]) == 1
    assert len(audit_res["audit"]["line_mismatches"]) == 1

    # Unknown document & PNG image ingestion
    r_unk = await _upload(client, fixtures["unknown_doc"], "application/pdf")
    assert r_unk.status_code == 201
    assert r_unk.json()["document_type"] == "unknown"

    r_png = await _upload(client, fixtures["scan_png"], "image/png")
    assert r_png.status_code == 201

    # Cross-profile isolation (DEMO-002 cannot read DEMO-001)
    forbidden = await client.get("/observations?profile=DEMO-001", headers={"X-Profile-ID": "DEMO-002"})
    assert forbidden.status_code == 403

    forbidden_doc = await client.get(f"/documents/{r_bill.json()['document_id']}/status", headers={"X-Profile-ID": "DEMO-002"})
    assert forbidden_doc.status_code == 403

    # Invalid file upload checks
    bad_ext = await client.post(
        "/documents",
        headers={"X-Profile-ID": "DEMO-001"},
        files={"file": ("malware.exe", b"MZ1234", "application/octet-stream")},
    )
    assert bad_ext.status_code == 415

    fake_pdf = await client.post(
        "/documents",
        headers={"X-Profile-ID": "DEMO-001"},
        files={"file": ("fake.pdf", b"not-a-pdf", "application/pdf")},
    )
    assert fake_pdf.status_code == 415

    empty_file = await client.post(
        "/documents",
        headers={"X-Profile-ID": "DEMO-001"},
        files={"file": ("empty.pdf", b"", "application/pdf")},
    )
    assert empty_file.status_code == 400


@pytest.mark.asyncio
async def test_07_shield_reach_graph_passport_and_speech_status(client: AsyncClient):
    shield = await client.post(
        "/shield/screen",
        json={"message_text": "Urgent! Ayushman Bharat KYC expired, pay Rs 500 via https://scam.example.invalid/pay"},
    )
    assert shield.status_code == 200
    assert shield.json()["risk_level"] == "high_concern"
    assert shield.json()["links_opened"] is False

    reach = await client.get("/reach/facilities?lat=13.04&lon=80.25")
    assert reach.status_code == 200
    assert len(reach.json()["facilities"]) >= 1

    graph = await client.get("/graph", headers={"X-Profile-ID": "DEMO-001"})
    assert graph.status_code == 200
    assert len(graph.json()["nodes"]) > 5

    passport = await client.get("/passport", headers={"X-Profile-ID": "DEMO-001"})
    assert passport.status_code == 200
    assert passport.json()["patient_id"] == "DEMO-001"

    tts = await client.post("/voice/synthesize", json={"text": "Vanakkam", "language": "ta"})
    assert tts.status_code == 200
    assert tts.json()["status"] == "provider_unavailable"


@pytest.mark.asyncio
async def test_08_caregiver_consent_and_demo_loader(client: AsyncClient):
    # Caregiver cannot read DEMO-001 before consent
    pre = await client.get("/observations?profile=DEMO-001", headers={"X-Profile-ID": "CAREGIVER-001"})
    assert pre.status_code == 403

    # Grant consent from DEMO-001 -> CAREGIVER-001
    grant = await client.post(
        "/profiles/DEMO-001/consent",
        headers={"X-Profile-ID": "DEMO-001"},
        json={"grantee_profile_id": "CAREGIVER-001", "scope": "read_docs", "granted": True},
    )
    assert grant.status_code == 200

    post = await client.get("/observations?profile=DEMO-001", headers={"X-Profile-ID": "CAREGIVER-001"})
    assert post.status_code == 200

    # Revoke consent -> forbidden again
    revoke = await client.post(
        "/profiles/DEMO-001/consent",
        headers={"X-Profile-ID": "DEMO-001"},
        json={"grantee_profile_id": "CAREGIVER-001", "scope": "read_docs", "granted": False},
    )
    assert revoke.status_code == 200
    after_revoke = await client.get("/observations?profile=DEMO-001", headers={"X-Profile-ID": "CAREGIVER-001"})
    assert after_revoke.status_code == 403

    # Demo loader works on isolated DEMO-002
    demo_res = await client.post("/demo/load-fixtures", headers={"X-Profile-ID": "DEMO-002"})
    assert demo_res.status_code == 200
    assert demo_res.json()["loaded_count"] == 4


@pytest.mark.asyncio
async def test_09_document_deletion_removes_derivatives_and_preserves_calendar_events(
    client: AsyncClient, fixtures: dict[str, Path]
):
    target_upload = await _upload(client, fixtures["discharge_summary"], "application/pdf")
    other_upload = await _upload(client, fixtures["lab_report_1"], "application/pdf", "DEMO-002")
    assert target_upload.status_code == other_upload.status_code == 201
    target_id = target_upload.json()["document_id"]
    other_id = other_upload.json()["document_id"]

    upload_root = Path(get_settings().UPLOAD_DIR)
    preview_path = upload_root / "deletion-preview-test.png"
    preview_path.parent.mkdir(parents=True, exist_ok=True)
    preview_path.write_bytes(b"synthetic preview")
    session_memory.append_turn(
        "DEMO-001", "deletion-regression",
        ConversationTurn(question="synthetic", intent="record_qa", language="en"),
    )

    async with async_session_maker() as db:
        target_doc = await db.get(Document, target_id)
        assert target_doc is not None
        original_path = Path(target_doc.file_path)
        assert original_path.is_file()
        pages = (await db.scalars(select(DocumentPage).where(DocumentPage.document_id == target_id))).all()
        if pages:
            pages[0].preview_image_path = str(preview_path)
        else:
            db.add(DocumentPage(
                id="page-delete-target",
                document_id=target_id,
                patient_id="DEMO-001",
                page_number=1,
                raw_text="Synthetic page text",
                preview_image_path=str(preview_path),
            ))

        spans = (await db.scalars(select(DocumentSpan).where(DocumentSpan.document_id == target_id))).all()
        assert spans
        med = (await db.scalars(
            select(MedicationInstruction).where(MedicationInstruction.document_id == target_id)
        )).first()
        assert med is not None
        unrelated_doc = (await db.scalars(
            select(Document).where(Document.patient_id == "DEMO-001", Document.id != target_id)
        )).first()
        assert unrelated_doc is not None

        med.conflict_with_id = None
        db.add(MedicationInstruction(
            id="med-delete-unrelated",
            patient_id="DEMO-001",
            document_id=unrelated_doc.id,
            medication_name="Synthetic unrelated medicine",
            dosage_instruction="Take one tablet after breakfast",
            conflict_with_id=med.id,
            source_snippet="Synthetic unrelated instruction",
        ))
        db.add(Observation(
            id="obs-delete-target",
            patient_id="DEMO-001",
            document_id=target_id,
            metric_name="Synthetic marker",
            canonical_metric="synthetic_marker",
            value_numeric=1,
            value_text="1",
            source_snippet="Synthetic marker: 1",
        ))
        db.add(BillLineItem(
            id="bill-delete-target",
            patient_id="DEMO-001",
            document_id=target_id,
            description="Synthetic service",
            quantity=1,
            unit_price=10,
            line_total=10,
            source_snippet="Synthetic service: 10",
        ))
        db.add(TeachBackAttempt(
            id="tb-delete-target",
            patient_id="DEMO-001",
            instruction_id=med.id,
            spoken_transcript="Synthetic test",
            status="unclear",
        ))
        db.add(CareTask(
            id="task-delete-proposed",
            patient_id="DEMO-001",
            document_id=target_id,
            task_type="follow_up",
            title="Source-derived proposed reminder",
            generic_title="Source-derived proposed reminder",
            status="proposed",
        ))
        db.add(CareTask(
            id="task-delete-confirmed",
            patient_id="DEMO-001",
            document_id=target_id,
            task_type="follow_up",
            title="Source-derived confirmed reminder",
            generic_title="Source-derived confirmed reminder",
            description="Synthetic source detail",
            source_snippet="Synthetic source detail",
            status="synced",
            google_event_id="synthetic-external-event",
            google_sync_status="synced",
        ))
        db.add(CareTask(
            id="task-delete-other-patient",
            patient_id="DEMO-002",
            document_id=other_id,
            task_type="follow_up",
            title="Unrelated synthetic reminder",
            generic_title="Unrelated synthetic reminder",
            status="proposed",
        ))
        await db.commit()

    response = await client.delete(f"/documents/{target_id}", headers={"X-Profile-ID": "DEMO-001"})
    assert response.status_code == 200
    assert "external calendar" in response.json()["calendar_notice"]
    assert not original_path.exists()
    assert not preview_path.exists()
    assert session_memory.get_history("DEMO-001", "deletion-regression") == []

    async with async_session_maker() as db:
        assert await db.get(Document, target_id) is None
        assert await db.get(Document, other_id) is not None
        assert not (await db.scalars(select(DocumentSpan).where(DocumentSpan.document_id == target_id))).all()
        assert not (await db.scalars(select(DocumentPage).where(DocumentPage.document_id == target_id))).all()
        assert not (await db.scalars(select(Observation).where(Observation.document_id == target_id))).all()
        assert not (await db.scalars(select(BillLineItem).where(BillLineItem.document_id == target_id))).all()
        assert not (await db.scalars(
            select(MedicationInstruction).where(MedicationInstruction.document_id == target_id)
        )).all()
        assert not (await db.scalars(select(TeachBackAttempt).where(
            TeachBackAttempt.instruction_id == med.id
        ))).all()
        assert await db.get(MedicationInstruction, "med-delete-unrelated")
        unrelated_med = await db.get(MedicationInstruction, "med-delete-unrelated")
        assert unrelated_med is not None and unrelated_med.conflict_with_id is None
        assert await db.get(CareTask, "task-delete-proposed") is None
        retained = await db.get(CareTask, "task-delete-confirmed")
        assert retained is not None
        assert retained.document_id is None
        assert retained.title == retained.generic_title == "Confirmed care reminder"
        assert retained.description is None and retained.source_snippet == ""
        assert retained.google_event_id == "synthetic-external-event"
        assert await db.get(CareTask, "task-delete-other-patient") is not None
