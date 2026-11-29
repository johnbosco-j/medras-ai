from __future__ import annotations

import base64
import json

import httpx
import pytest

from app.core.config import get_settings
from app.services.speech.speech_service import (
    get_speech_provider_status,
    synthesize_speech_text,
    transcribe_audio_bytes,
)
from app.services.speech.voice_normalizer import build_voice_presentation


@pytest.fixture(autouse=True)
def sarvam_test_settings(monkeypatch):
    monkeypatch.setenv("SPEECH_PROVIDER", "sarvam")
    monkeypatch.setenv("SARVAM_API_KEY", "synthetic-test-key")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_keyless_status_and_tts_return_no_placeholder_audio(monkeypatch):
    monkeypatch.setenv("SPEECH_PROVIDER", "none")
    monkeypatch.setenv("SARVAM_API_KEY", "")
    get_settings.cache_clear()

    status = get_speech_provider_status()
    response = await synthesize_speech_text("Synthetic greeting.", language="en")

    assert status["backend_tts"]["configured"] is False
    assert response["status"] == "provider_unavailable"
    assert response["audio_base64"] is None


@pytest.mark.asyncio
async def test_tts_builds_supported_request_and_returns_audio_metadata():
    captured = []
    audio = b"\x00\x01synthetic-audio"

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        assert request.headers["api-subscription-key"] == "synthetic-test-key"
        return httpx.Response(200, json={"audios": [base64.b64encode(audio).decode("ascii")]})

    result = await synthesize_speech_text(
        "Synthetic greeting.",
        language="ta",
        model="bulbul:v4-flash",
        speaker="vijay_ta_narration",
        pace=0.9,
        codec="wav",
        transport=httpx.MockTransport(handler),
    )

    payload = json.loads(captured[0].content)
    assert captured[0].url.path.endswith("/text-to-speech")
    assert payload["model"] == "bulbul:v4-flash"
    assert payload["speaker"] == "vijay_ta_narration"
    assert payload["language_code"] == "ta-IN"
    assert payload["pace"] == 0.9
    assert payload["output_audio_codec"] == "wav"
    assert result["status"] == "ok"
    assert base64.b64decode(result["audio_base64"]) == audio
    assert result["content_type"] == "audio/wav"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status_code", "expected_status"),
    [(401, "invalid_credentials"), (403, "invalid_credentials"), (429, "rate_limited")],
)
async def test_tts_classifies_provider_auth_and_rate_limit_errors(status_code, expected_status):
    transport = httpx.MockTransport(lambda _request: httpx.Response(status_code))
    result = await synthesize_speech_text(
        "Synthetic greeting.", language="en", transport=transport
    )

    assert result["status"] == expected_status
    assert result["audio_base64"] is None
    assert "synthetic-test-key" not in json.dumps(result)


@pytest.mark.asyncio
async def test_tts_timeout_is_a_provider_error():
    def handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("synthetic timeout")

    result = await synthesize_speech_text(
        "Synthetic greeting.", language="en", transport=httpx.MockTransport(handler)
    )
    assert result["status"] == "provider_error"
    assert result["audio_base64"] is None


@pytest.mark.asyncio
async def test_stt_uses_audio_mime_and_does_not_send_profile_terms():
    captured = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(
            200,
            json={
                "transcript": "HbA1c one point four, not one point one",
                "language_code": "ta-IN",
                "language_probability": 0.82,
            },
        )

    result = await transcribe_audio_bytes(
        b"synthetic-webm-audio",
        "voice-capture.webm",
        language="auto",
        extra_keyterms=["PRIVATE MEDICATION"],
        transport=httpx.MockTransport(handler),
    )

    content_type = captured[0].headers["content-type"]
    body = captured[0].content
    assert content_type.startswith("multipart/form-data")
    assert b"audio/webm" in body
    assert b"saaras:v4" in body
    assert b"codemix" in body
    assert b"unknown" in body
    assert b"PRIVATE MEDICATION" not in body
    assert result["status"] == "ok"
    assert result["language_probability"] == 0.82
    assert "not one point one" in result["transcript"]
    assert "confidence" not in result


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("audio_size", "filename", "expected"),
    [
        (0, "voice.wav", "invalid_audio"),
        (5, "voice.exe", "unsupported_audio_format"),
        (10 * 1024 * 1024 + 1, "voice.wav", "audio_too_large"),
    ],
)
async def test_stt_rejects_empty_unsupported_and_oversized_audio(
    audio_size, filename, expected
):
    def fail_if_called(_request: httpx.Request) -> httpx.Response:
        pytest.fail("invalid audio must not be sent to the provider")

    result = await transcribe_audio_bytes(
        b"x" * audio_size, filename, transport=httpx.MockTransport(fail_if_called)
    )
    assert result["status"] == expected


@pytest.mark.asyncio
async def test_stt_classifies_invalid_credentials_without_transcript():
    result = await transcribe_audio_bytes(
        b"synthetic-audio",
        "voice.wav",
        transport=httpx.MockTransport(lambda _request: httpx.Response(401)),
    )
    assert result["status"] == "invalid_credentials"
    assert result["transcript"] == ""


def test_speech_preparation_preserves_clinical_values_and_negation():
    english = build_voice_presentation(
        "Do not change the dose. Creatinine is 1.4 mg/dL; HbA1c is 6.9%.",
        language="en",
    ).speakable_answer
    tamil = build_voice_presentation(
        "இந்த மருந்தை எடுக்காதீர்கள். அளவு 1.4 mg/dL.",
        language="ta",
    ).speakable_answer

    assert "Do not change the dose" in english
    assert "1.4" in english
    assert "6.9" in english
    assert "எடுக்காதீர்கள்" in tamil
    assert "1.4" in tamil
