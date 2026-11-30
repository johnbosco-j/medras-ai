"""
Tests for Neural Voice (Sarvam Bulbul v4 Flash, Bulbul v3, Saaras v4),
voice normalization pipeline, conversational context, claim validation,
HMAC auth sessions, Google Calendar OAuth, and Codex intelligence SDK integration.
"""
from __future__ import annotations

import base64
import json
import os
from pathlib import Path

import httpx
import pytest
from httpx import ASGITransport, AsyncClient
from PIL import Image

TEST_DIR = Path(__file__).parent / "_test_runtime_v2"
TEST_DIR.mkdir(parents=True, exist_ok=True)
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{TEST_DIR / 'test_v2.db'}"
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
from app.models.care_task import CareTask  # noqa: E402
from app.services.calendar.calendar_service import (  # noqa: E402
    attempt_google_calendar_sync,
    build_google_auth_url,
    exchange_google_oauth_code,
)
from app.services.retrieval.rag import validate_generated_claims  # noqa: E402
from app.services.speech.speech_service import (  # noqa: E402
    resolve_tts_config,
    stream_speech_chunks,
    synthesize_speech_text,
    transcribe_audio_bytes,
)
from app.services.speech.voice_normalizer import build_voice_presentation  # noqa: E402


@pytest.fixture(scope="module")
async def client():
    db_file = TEST_DIR / "test_v2.db"
    if db_file.exists():
        db_file.unlink()
    await init_db()
    async with async_session_maker() as s:
        await seed_demo_profiles(s)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


def test_01_voice_normalization_preserves_meds_and_expands_units():
    raw_en = (
        "**HbA1c**: 6.9% and **Hemoglobin**: 12.6 g/dL, Creatinine 1.1 mg/dL, eGFR 78 mL/min, "
        "ECG & MRI & Ultrasound normal. Follow-up on 2026-12-05T10:00:00+05:30 [Sample Doc, p.1]. "
        "Bill Rs. 2500. Take Medicine A 500mg after breakfast."
    )
    pres = build_voice_presentation(raw_en, language="en", protected_terms=["Medicine A 500mg"])
    assert "**" not in pres.speakable_answer
    assert "[Sample Doc, p.1]" not in pres.speakable_answer
    assert "6.9 percent" in pres.speakable_answer
    assert "12.6 grams per deciliter" in pres.speakable_answer
    assert "1.1 milligrams per deciliter" in pres.speakable_answer
    assert "5 December 2026 at 10:00 AM" in pres.speakable_answer
    assert "2500 rupees" in pres.speakable_answer
    assert "Medicine A 500mg" in pres.speakable_answer  # Never altered!
    assert "H b A 1 c" in pres.speakable_answer
    assert "e G F R" in pres.speakable_answer
    assert "E C G" in pres.speakable_answer
    assert "M R I" in pres.speakable_answer
    assert len(pres.speech_segments) >= 1

    raw_ta = "உங்கள் HbA1c 6.9% ஆகும். 2026-12-05T10:00:00+05:30 அன்று சந்திப்பு. ₹500 கட்டணம். Medicine A 500mg."
    pres_ta = build_voice_presentation(raw_ta, language="ta", protected_terms=["Medicine A 500mg"])
    assert "6.9 சதவீதம்" in pres_ta.speakable_answer
    assert "டிசம்பர் 5, 2026 காலை 10 மணிக்கு" in pres_ta.speakable_answer
    assert "500 ரூபாய்" in pres_ta.speakable_answer
    assert "Medicine A 500mg" in pres_ta.speakable_answer


def test_02_sarvam_parameter_and_speaker_compatibility_validation():
    # Valid v4-flash Tamil & English personas
    cfg_ta = resolve_tts_config(model="bulbul:v4-flash", language="ta")
    assert cfg_ta["speaker"] == "gokul_ta_narration"
    assert cfg_ta["language_code"] == "ta-IN"

    cfg_v3 = resolve_tts_config(model="bulbul:v3", speaker="priya", language="ta", pace=1.0)
    assert cfg_v3["speaker"] == "priya"

    # Cross-version incompatibility must raise ValueError before network call
    with pytest.raises(ValueError):
        resolve_tts_config(model="bulbul:v4-flash", speaker="shubh", language="en")

    with pytest.raises(ValueError):
        resolve_tts_config(model="bulbul:v3", speaker="gokul_ta_narration", language="ta")

    # Out-of-range pace or invalid sample rate / codec rejected
    with pytest.raises(ValueError):
        resolve_tts_config(model="bulbul:v4-flash", pace=2.5)
    with pytest.raises(ValueError):
        resolve_tts_config(model="bulbul:v4-flash", sample_rate=12345)
    with pytest.raises(ValueError):
        resolve_tts_config(model="bulbul:v4-flash", codec="ogg")


@pytest.mark.asyncio
async def test_03_sarvam_tts_stt_and_streaming_with_mock_transport(monkeypatch):
    # First confirm keyless mode returns unavailable without fake audio
    monkeypatch.setenv("SPEECH_PROVIDER", "none")
    monkeypatch.delenv("SARVAM_API_KEY", raising=False)
    get_settings.cache_clear()
    unavail = await synthesize_speech_text("Hello test", language="en")
    assert unavail["status"] == "provider_unavailable"
    assert unavail["audio_base64"] is None

    # Enable Sarvam with synthetic test key via MockTransport (no external paid call)
    monkeypatch.setenv("SPEECH_PROVIDER", "sarvam")
    monkeypatch.setenv("SARVAM_API_KEY", "test-sarvam-key")
    get_settings.cache_clear()

    captured_requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured_requests.append((str(request.url), request.headers.get("api-subscription-key"), request.content))
        if request.url.path.endswith("/text-to-speech"):
            body = json.loads(request.content.decode("utf-8"))
            assert body["model"] in {"bulbul:v4-flash", "bulbul:v3"}
            assert body["enable_preprocessing"] is True
            fake_audio = base64.b64encode(b"ID3\x00SYNTHETIC-MP3-BYTES").decode("ascii")
            return httpx.Response(200, json={"audios": [fake_audio]})
        if request.url.path.endswith("/text-to-speech/stream"):
            return httpx.Response(200, content=b"CHUNK1-CHUNK2")
        if request.url.path.endswith("/speech-to-text"):
            return httpx.Response(200, json={"transcript": "Ennoda HbA1c change enna?", "confidence": 0.93, "language_code": "ta-IN"})
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)

    # Bulbul v4 Flash Tamil synthesis
    res_ta = await synthesize_speech_text(
        "உங்கள் Hemoglobin 12.6 g/dL ஆகும்.", language="ta", model="bulbul:v4-flash", transport=transport
    )
    assert res_ta["status"] == "ok"
    assert res_ta["model"] == "bulbul:v4-flash"
    assert res_ta["speaker"] == "gokul_ta_narration"
    assert res_ta["estimated_cost_inr"] > 0

    # Bulbul v3 comparison English synthesis
    res_v3 = await synthesize_speech_text(
        "Your Hemoglobin is 12.6 g/dL.", language="en", model="bulbul:v3", speaker="ritu", transport=transport
    )
    assert res_v3["status"] == "ok"
    assert res_v3["model"] == "bulbul:v3"
    assert res_v3["speaker"] == "ritu"

    # Streaming chunks
    chunks = []
    async for ch in stream_speech_chunks("First sentence. Second sentence.", language="en", transport=transport):
        chunks.append(ch)
    assert b"".join(chunks) == b"CHUNK1-CHUNK2"

    # Saaras v4 STT with keyterms
    stt_res = await transcribe_audio_bytes(
        b"RIFF....", "sample.wav", language="ta-IN", extra_keyterms=["Medicine A"], transport=transport
    )
    assert stt_res["status"] == "ok"
    assert stt_res["model"] == "saaras:v4"
    assert stt_res["mode"] == "codemix"
    assert "HbA1c" in stt_res["transcript"]

    # Error handling (HTTP 500)
    err_transport = httpx.MockTransport(lambda req: httpx.Response(500, json={"error": "upstream"}))
    err_res = await synthesize_speech_text("Test error", language="en", transport=err_transport)
    assert err_res["status"] == "provider_error"
    assert err_res["audio_base64"] is None

    # Reset back to keyless
    monkeypatch.setenv("SPEECH_PROVIDER", "none")
    monkeypatch.delenv("SARVAM_API_KEY", raising=False)
    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_04_keyless_streaming_endpoint_and_auth_tokens(client: AsyncClient):
    voice_token, _ = create_session_token("DEMO-001")
    voice_headers = {
        "Authorization": f"Bearer {voice_token}",
        "X-Profile-ID": "DEMO-001",
    }

    # Streaming endpoint must return 503 provider_unavailable in keyless mode
    stream_res = await client.post(
        "/voice/synthesize/stream",
        headers=voice_headers,
        json={"text": "Hello", "language": "en"},
    )
    assert stream_res.status_code == 503
    assert stream_res.json()["status"] == "provider_unavailable"

    # New session creates an isolated synthetic workspace; it cannot impersonate a profile.
    tok_res = await client.post("/auth/session", json={})
    assert tok_res.status_code == 200
    profile_id = tok_res.json()["profile_id"]
    token = client.cookies.get("medras_session")
    assert token

    ok_res = await client.get(
        "/profiles",
        headers={"Authorization": f"Bearer {token}", "X-Profile-ID": profile_id},
    )
    assert ok_res.status_code == 200
    consent_res = await client.post(
        f"/profiles/{profile_id}/voice-consent",
        headers={"Authorization": f"Bearer {token}", "X-Profile-ID": profile_id},
        json={"preferred_language": "ta", "voice_consent_granted": True},
    )
    assert consent_res.status_code == 200
    assert consent_res.json()["voice_consent_granted"] is True
    refreshed_profiles = await client.get(
        "/profiles",
        headers={"Authorization": f"Bearer {token}", "X-Profile-ID": profile_id},
    )
    refreshed_owner = next(
        profile for profile in refreshed_profiles.json() if profile["id"] == profile_id
    )
    assert refreshed_owner["voice_consent_granted"] is True

    # Tampered token rejected (401)
    bad_sig = await client.get(
        "/profiles",
        headers={"Authorization": f"Bearer {token}tamper", "X-Profile-ID": profile_id},
    )
    assert bad_sig.status_code == 401

    # X-Profile-ID is not a caller identity; profile discovery stays within the token subject.
    mismatch = await client.get(
        "/profiles",
        headers={"Authorization": f"Bearer {token}", "X-Profile-ID": "OUTSIDE-SESSION"},
    )
    assert mismatch.status_code == 200
    assert {profile["id"] for profile in mismatch.json()} == {
        profile_id,
        profile_id + "-secondary",
        profile_id + "-caregiver",
    }

    sibling = profile_id + "-secondary"
    for path in (
        "/documents",
        "/observations",
        "/graph",
        "/passport",
        "/care-tasks",
    ):
        response = await client.get(
            f"{path}?profile={sibling}",
            headers={"Authorization": f"Bearer {token}", "X-Profile-ID": sibling},
        )
        assert response.status_code == 403, path

    impersonation_attempt = await client.post(
        f"/profiles/{sibling}/voice-consent",
        headers={"Authorization": f"Bearer {token}", "X-Profile-ID": sibling},
        json={"preferred_language": "en", "voice_consent_granted": True},
    )
    assert impersonation_attempt.status_code == 403
    impersonation = await client.post(
        "/auth/session", json={"profile_id": "DEMO-001"}
    )
    assert impersonation.status_code == 403

    # Non-synthetic profile rejected in DEMO_MODE without auth (401)
    client.cookies.clear()
    real_prof = await client.get("/documents", headers={"X-Profile-ID": "REAL-PATIENT-999"})
    assert real_prof.status_code == 401

    # Expired token rejected (401)
    expired_tok, _ = create_session_token("DEMO-001", ttl_seconds=-10)
    exp_res = await client.get("/profiles", headers={"Authorization": f"Bearer {expired_tok}"})
    assert exp_res.status_code == 401


@pytest.mark.asyncio
async def test_synthetic_fixture_load_is_idempotent_and_session_isolated(client: AsyncClient):
    first_session = await client.post("/auth/session", json={})
    assert first_session.status_code == 200
    first_profile = first_session.json()["profile_id"]
    first_token = client.cookies.get("medras_session")
    assert first_token
    first_headers = {
        "Authorization": f"Bearer {first_token}",
        "X-Profile-ID": first_profile,
    }

    empty_first = await client.get("/documents", headers=first_headers)
    assert empty_first.status_code == 200
    assert empty_first.json() == []

    loaded = await client.post("/demo/load-fixtures", headers=first_headers)
    assert loaded.status_code == 200
    assert loaded.json()["patient_id"] == first_profile
    assert loaded.json()["loaded_count"] == 4
    repeated = await client.post("/demo/load-fixtures", headers=first_headers)
    assert repeated.status_code == 200
    assert repeated.json()["loaded_count"] == 4
    first_docs = await client.get("/documents", headers=first_headers)
    assert first_docs.status_code == 200
    assert len(first_docs.json()) == 4

    client.cookies.clear()
    second_session = await client.post("/auth/session", json={})
    assert second_session.status_code == 200
    second_profile = second_session.json()["profile_id"]
    assert second_profile != first_profile
    second_token = client.cookies.get("medras_session")
    assert second_token
    second_docs = await client.get(
        "/documents",
        headers={
            "Authorization": f"Bearer {second_token}",
            "X-Profile-ID": second_profile,
        },
    )
    assert second_docs.status_code == 200
    assert second_docs.json() == []

    original_session_docs = await client.get("/documents", headers=first_headers)
    assert original_session_docs.status_code == 200
    assert len(original_session_docs.json()) == 4


def test_05_claim_validator_rejects_fabricated_numbers():
    ev = ["Hemoglobin: 12.6 g/dL (Ref: 12.0 - 15.5) on 2026-11-20"]
    ok, bad = validate_generated_claims("Your Hemoglobin was 12.6 g/dL on 2026-11-20.", ev)
    assert ok is True
    assert bad == []

    # Fabricated 19.5 must be caught and rejected!
    ok2, bad2 = validate_generated_claims("Your Hemoglobin was 19.5 g/dL on 2026-11-20.", ev)
    assert ok2 is False
    assert "19.5" in bad2


@pytest.mark.asyncio
async def test_06_conversational_followup_and_quality_flags(client: AsyncClient):
    demo_token, _ = create_session_token("DEMO-001")
    demo_headers = {
        "Authorization": f"Bearer {demo_token}",
        "X-Profile-ID": "DEMO-001",
    }

    # Load synthetic fixtures first
    load = await client.post("/demo/load-fixtures", headers=demo_headers)
    assert load.status_code == 200

    # Turn 1: Ask about hemoglobin
    q1 = await client.post(
        "/query",
        headers=demo_headers,
        json={"question": "How is my hemoglobin?", "language": "en", "session_id": "conv-1"},
    )
    assert q1.status_code == 200
    d1 = q1.json()
    assert d1["grounded"] is True
    assert d1["speakable_answer"]
    assert len(d1["speech_segments"]) >= 1

    # Turn 2: Follow-up referring to earlier reading
    q2 = await client.post(
        "/query",
        headers=demo_headers,
        json={"question": "What about my earlier reading?", "language": "en", "session_id": "conv-1"},
    )
    assert q2.status_code == 200
    d2 = q2.json()
    assert d2["intent"] == "historical_comparison"
    assert d2["grounded"] is True
    assert any(c["canonical_metric"] == "hemoglobin" for c in d2["comparisons"])

    # Low-resolution dark PNG image triggers Codex image_quality flags
    tiny_dark = TEST_DIR / "tiny_dark.png"
    Image.new("RGB", (120, 120), color=(15, 15, 15)).save(str(tiny_dark))
    up = await client.post(
        "/documents",
        headers=demo_headers,
        files={"file": ("tiny_dark.png", tiny_dark.read_bytes(), "image/png")},
    )
    assert up.status_code == 201
    up_data = up.json()
    assert "low_resolution" in up_data["quality_flags"]
    assert "low_light" in up_data["quality_flags"]


@pytest.mark.asyncio
async def test_07_google_calendar_oauth_flow_with_mock_transport(monkeypatch):
    monkeypatch.setenv("GOOGLE_CALENDAR_CLIENT_ID", "test-client-id")
    monkeypatch.setenv("GOOGLE_CALENDAR_CLIENT_SECRET", "test-client-secret")
    get_settings.cache_clear()

    auth_info = build_google_auth_url(state="DEMO-001")
    assert auth_info["configured"] is True
    assert "accounts.google.com" in auth_info["auth_url"]

    def g_handler(request: httpx.Request) -> httpx.Response:
        if "oauth2.googleapis.com/token" in str(request.url):
            return httpx.Response(200, json={"access_token": "ya29.test-token", "scope": "https://www.googleapis.com/auth/calendar.events"})
        if "calendar/v3/calendars/primary/events" in str(request.url):
            assert request.headers.get("Authorization") == "Bearer ya29.test-token"
            return httpx.Response(200, json={"id": "gcal-evt-123", "htmlLink": "https://calendar.google.com/evt"})
        return httpx.Response(404)

    transport = httpx.MockTransport(g_handler)
    cb = await exchange_google_oauth_code("DEMO-001", "auth-code-1", transport=transport)
    assert cb["authorized"] is True

    task = CareTask(
        id="tsk-gcal-1",
        patient_id="DEMO-001",
        title="Follow-up Visit",
        generic_title="Scheduled Healthcare Follow-up",
        scheduled_at="2026-12-05T10:00:00+05:30",
        all_day=False,
        timezone="Asia/Kolkata",
    )
    sync_res = await attempt_google_calendar_sync(task, use_generic_title=True, transport=transport)
    assert sync_res["synced"] is True
    assert sync_res["event_id"] == "gcal-evt-123"

    monkeypatch.delenv("GOOGLE_CALENDAR_CLIENT_ID", raising=False)
    monkeypatch.delenv("GOOGLE_CALENDAR_CLIENT_SECRET", raising=False)
    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_transcription_checks_current_consent_before_provider_call(client, monkeypatch):
    from unittest.mock import AsyncMock

    from app.api.routes import core

    client.cookies.clear()
    session = await client.post("/auth/session", json={})
    assert session.status_code == 200
    profile_id = session.json()["profile_id"]
    transcribe = AsyncMock(return_value={"status": "ok", "transcript": "Synthetic transcript"})
    monkeypatch.setattr(core, "transcribe_audio_bytes", transcribe)
    form = {"file": ("synthetic.wav", b"synthetic audio fixture", "audio/wav")}

    denied = await client.post("/voice/transcribe", files=form)
    assert denied.status_code == 403
    transcribe.assert_not_awaited()

    for granted in (True, False):
        consent = await client.post(
            f"/profiles/{profile_id}/voice-consent",
            json={"preferred_language": "ta", "voice_consent_granted": granted},
        )
        assert consent.status_code == 200
        response = await client.post("/voice/transcribe", files=form)
        assert response.status_code == (200 if granted else 403)

    transcribe.assert_awaited_once()
