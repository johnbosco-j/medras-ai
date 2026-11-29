"""
Sarvam speech adapter (Bulbul v4 Flash/v3 TTS and Saaras v4 STT)
with sentence-level & HTTP streaming support, parameter validation, latency/cost telemetry,
and truthful keyless browser fallback status.

Official Sarvam specs verified against docs.sarvam.ai:
See the provider's current API guides for model IDs, request fields and audio formats:
https://docs.sarvam.ai/api/api-guides-tutorials/text-to-speech/overview
https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/overview
"""
from __future__ import annotations

import asyncio
import base64
import binascii
import json
import re
import time
from pathlib import Path
from typing import Any, AsyncIterator, Dict, List, Optional

import httpx

from app.core.config import get_settings
from app.services.speech.voice_normalizer import (
    MEDICAL_PRONUNCIATION_DICTIONARY,
    prepare_speakable_text,
    segment_for_streaming,
)

SUPPORTED_SAMPLE_RATES = {8000, 16000, 22050, 24000, 32000, 44100, 48000}
SUPPORTED_CODECS = {"wav", "mp3", "aac", "flac", "linear16", "mulaw", "alaw", "opus"}
SUPPORTED_STT_MODES = {"transcribe", "translate", "verbatim", "translit", "codemix"}
SUPPORTED_LANGUAGES = {"ta-IN", "en-IN", "hi-IN"}
MAX_STT_AUDIO_BYTES = 10 * 1024 * 1024
MAX_TTS_CHARS = 2500
MAX_TTS_STREAM_CHARS = 3500

BULBUL_V4_SPEAKERS: Dict[str, List[str]] = {
    "ta-IN": ["gokul_ta_narration", "vijay_ta_narration"],
    "en-IN": [
        "ishita_en_medical",
        "ritu_en_medical",
        "simran_en_customer",
        "simran_en_conversation",
    ],
    "hi-IN": [
        "kavya_hi_conversational",
        "ritu_hi_medical",
        "simran_hi_assistant",
    ],
}

BULBUL_V3_SPEAKERS: List[str] = [
    "shubh", "priya", "ritu", "aditya", "kavya", "simran",
    "rohan", "neha", "rahul", "pooja", "amit", "dev", "ishita", "shreya",
]

TTS_COST_INR_PER_10K_CHARS = {
    "bulbul:v4-flash": 20.0,
    "bulbul:v3": 30.0,
}

CODEC_CONTENT_TYPES = {
    "wav": "audio/wav",
    "mp3": "audio/mpeg",
    "aac": "audio/aac",
    "flac": "audio/flac",
    "linear16": "audio/pcm",
    "mulaw": "audio/mulaw",
    "alaw": "audio/alaw",
    "opus": "audio/ogg",
}

STT_AUDIO_CONTENT_TYPES = {
    ".aac": "audio/aac",
    ".aiff": "audio/aiff",
    ".amr": "audio/amr",
    ".flac": "audio/flac",
    ".m4a": "audio/mp4",
    ".mp3": "audio/mpeg",
    ".mp4": "audio/mp4",
    ".ogg": "audio/ogg",
    ".opus": "audio/ogg",
    ".wav": "audio/wav",
    ".webm": "audio/webm",
    ".wma": "audio/x-ms-wma",
}

DEFAULT_MEDICAL_KEYTERMS = [
    "Hemoglobin", "Haemoglobin", "HbA1c", "Creatinine", "eGFR",
    "ECG", "MRI", "Ultrasound", "Fasting Glucose", "TSH",
    "Medicine A", "after breakfast", "before breakfast",
]


def _bcp47_lang(language: str) -> str:
    value = (language or "").strip().lower().replace("_", "-")
    aliases = {
        "ta": "ta-IN",
        "ta-in": "ta-IN",
        "en": "en-IN",
        "en-in": "en-IN",
        "hi": "hi-IN",
        "hi-in": "hi-IN",
    }
    if value not in aliases:
        raise ValueError("Unsupported speech language. Use ta-IN, en-IN, or hi-IN.")
    return aliases[value]


def _provider_error_status(status_code: int) -> tuple[str, str]:
    if status_code in {401, 403}:
        return "invalid_credentials", "Sarvam rejected the configured credentials."
    if status_code == 402:
        return "quota_exceeded", "Sarvam account quota is unavailable."
    if status_code == 429:
        return "rate_limited", "Sarvam rate limit reached. Retry later."
    return "provider_error", f"Sarvam returned HTTP {status_code}."


def _stt_content_type(filename: str) -> Optional[str]:
    return STT_AUDIO_CONTENT_TYPES.get(Path(filename).suffix.lower())


def resolve_tts_config(
    model: Optional[str] = None,
    speaker: Optional[str] = None,
    language: str = "en",
    pace: Optional[float] = None,
    sample_rate: Optional[int] = None,
    codec: Optional[str] = None,
) -> Dict[str, Any]:
    """Validate and resolve TTS parameters strictly per Sarvam documentation."""
    settings = get_settings()
    chosen_model = (model or settings.SARVAM_TTS_MODEL or "bulbul:v4-flash").strip()
    if chosen_model not in {"bulbul:v4-flash", "bulbul:v3"}:
        raise ValueError(f"Unsupported TTS model '{chosen_model}'. Use 'bulbul:v4-flash' or 'bulbul:v3'.")

    lang_code = _bcp47_lang(language)
    chosen_pace = float(pace if pace is not None else settings.SARVAM_TTS_PACE)
    if not (0.5 <= chosen_pace <= 2.0):
        raise ValueError(f"Invalid pace {chosen_pace}. Must be between 0.5 and 2.0.")

    chosen_rate = int(sample_rate if sample_rate is not None else settings.SARVAM_TTS_SAMPLE_RATE)
    if chosen_rate not in SUPPORTED_SAMPLE_RATES:
        raise ValueError(f"Unsupported sample rate {chosen_rate}. Allowed: {sorted(SUPPORTED_SAMPLE_RATES)}")

    chosen_codec = (codec or settings.SARVAM_TTS_CODEC or "mp3").strip().lower()
    if chosen_codec not in SUPPORTED_CODECS:
        raise ValueError(f"Unsupported audio codec '{chosen_codec}'. Allowed: {sorted(SUPPORTED_CODECS)}")
    if chosen_codec == "opus" and chosen_rate not in {8000, 16000, 24000, 48000}:
        raise ValueError("The opus codec requires an 8000, 16000, 24000, or 48000 Hz sample rate.")

    if chosen_model == "bulbul:v4-flash":
        default_by_lang = {
            "ta-IN": settings.SARVAM_TTS_SPEAKER_TA or "gokul_ta_narration",
            "en-IN": settings.SARVAM_TTS_SPEAKER_EN or "simran_en_customer",
            "hi-IN": settings.SARVAM_TTS_SPEAKER_HI or "kavya_hi_conversational",
        }
        chosen_speaker = (speaker or default_by_lang[lang_code]).strip()
        if chosen_speaker not in BULBUL_V4_SPEAKERS[lang_code]:
            raise ValueError(
                f"Unsupported Bulbul v4 Flash speaker for {lang_code}. "
                f"Choose one of: {', '.join(BULBUL_V4_SPEAKERS[lang_code])}."
            )
    else:
        default_v3 = {"ta-IN": "priya", "en-IN": "ritu", "hi-IN": "kavya"}
        chosen_speaker = (speaker or default_v3[lang_code]).strip().lower()
        if chosen_speaker not in BULBUL_V3_SPEAKERS:
            raise ValueError(
                f"Speaker '{chosen_speaker}' is not in bulbul:v3 catalog ({', '.join(BULBUL_V3_SPEAKERS)})."
            )

    dict_id = settings.SARVAM_PRONUNCIATION_DICT_ID
    if dict_id and not re.fullmatch(r"p_[0-9a-f]{8}", dict_id):
        raise ValueError("SARVAM_PRONUNCIATION_DICT_ID must match the provider format p_XXXXXXXX.")

    return {
        "model": chosen_model,
        "speaker": chosen_speaker,
        "language_code": lang_code,
        "pace": round(chosen_pace, 2),
        "sample_rate": chosen_rate,
        "codec": chosen_codec,
        "content_type": CODEC_CONTENT_TYPES[chosen_codec],
        "dict_id": dict_id,
    }


def build_sarvam_tts_payload(text: str, cfg: Dict[str, Any]) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "text": text,
        "language_code": cfg["language_code"],
        "model": cfg["model"],
        "speaker": cfg["speaker"],
        "pace": cfg["pace"],
        "speech_sample_rate": cfg["sample_rate"],
        "output_audio_codec": cfg["codec"],
        "enable_preprocessing": True,
    }
    if cfg.get("dict_id"):
        payload["dict_id"] = cfg["dict_id"]
    return payload


def estimate_tts_cost_inr(char_count: int, model: str) -> float:
    rate = TTS_COST_INR_PER_10K_CHARS.get(model, 20.0)
    return round((max(0, char_count) / 10000.0) * rate, 6)


def get_speech_provider_status() -> Dict[str, Any]:
    settings = get_settings()
    sarvam_configured = bool(settings.SARVAM_API_KEY and settings.SPEECH_PROVIDER.lower() == "sarvam")
    llm_configured = bool(
        (settings.LLM_PROVIDER == "openai" and settings.OPENAI_API_KEY)
        or (settings.LLM_PROVIDER == "google" and settings.GOOGLE_API_KEY)
        or (settings.LOCAL_LLM_ENABLED and settings.LOCAL_LLM_MODEL)
    )
    return {
        "backend_stt": {
            "provider": "sarvam" if sarvam_configured else settings.SPEECH_PROVIDER,
            "model": settings.SARVAM_STT_MODEL,
            "mode": settings.SARVAM_STT_MODE,
            "configured": sarvam_configured,
            "status": "available" if sarvam_configured else "key_not_set",
            "supported_languages": sorted(SUPPORTED_LANGUAGES) if sarvam_configured else [],
            "keyterms_supported": True,
        },
        "backend_tts": {
            "provider": "sarvam" if sarvam_configured else settings.SPEECH_PROVIDER,
            "preferred_model": settings.SARVAM_TTS_MODEL,
            "alternative_model": "bulbul:v3",
            "configured": sarvam_configured,
            "status": "available" if sarvam_configured else "key_not_set",
            "streaming_supported": sarvam_configured,
            "pace": settings.SARVAM_TTS_PACE,
            "pace_range": [0.5, 2.0],
            "sample_rate": settings.SARVAM_TTS_SAMPLE_RATE,
            "supported_sample_rates": sorted(SUPPORTED_SAMPLE_RATES),
            "codec": settings.SARVAM_TTS_CODEC,
            "supported_codecs": sorted(SUPPORTED_CODECS),
            "pronunciation_dict_id": settings.SARVAM_PRONUNCIATION_DICT_ID,
            "medical_dictionary_terms": sorted(v["display"] for v in MEDICAL_PRONUNCIATION_DICTIONARY.values()),
            "personas": {
                "bulbul:v4-flash": BULBUL_V4_SPEAKERS,
                "bulbul:v3": BULBUL_V3_SPEAKERS,
            },
            "pricing_inr_per_10k_chars": TTS_COST_INR_PER_10K_CHARS,
            "pricing_basis": "Pay-as-you-go public rates; GST excluded; checked 2026-11-29.",
        },
        "local_speech": {
            "enabled": settings.LOCAL_SPEECH_ENABLED,
            "status": "available" if settings.LOCAL_SPEECH_ENABLED else "not_configured",
        },
        "conversational_llm": {
            "provider": settings.LLM_PROVIDER,
            "configured": llm_configured,
            "status": "available" if llm_configured else "key_not_set",
        },
        "browser_speech_note": (
            "Keyless mode falls back to browser Web Speech API (SpeechRecognition & speechSynthesis); "
            "accuracy, Tamil voice quality, and offline behavior depend on client browser/OS."
        ),
    }


async def transcribe_audio_bytes(
    audio_bytes: bytes,
    filename: str,
    language: str = "ta-IN",
    mode: Optional[str] = None,
    extra_keyterms: Optional[List[str]] = None,
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> Dict[str, Any]:
    """Transcribe audio with Sarvam Saaras v4 when configured; never fabricates transcript."""
    settings = get_settings()
    content_type = _stt_content_type(filename)
    if not audio_bytes:
        return {
            "status": "invalid_audio",
            "provider": "sarvam",
            "model": settings.SARVAM_STT_MODEL,
            "transcript": "",
            "message": "The recording is empty. Please record again.",
        }
    if len(audio_bytes) > MAX_STT_AUDIO_BYTES:
        return {
            "status": "audio_too_large",
            "provider": "sarvam",
            "model": settings.SARVAM_STT_MODEL,
            "transcript": "",
            "message": "The audio file exceeds the 10 MiB upload limit.",
        }
    if not content_type:
        return {
            "status": "unsupported_audio_format",
            "provider": "sarvam",
            "model": settings.SARVAM_STT_MODEL,
            "transcript": "",
            "message": "Unsupported audio format. Use WAV, MP3, AAC, FLAC, OGG, M4A, MP4, AIFF, AMR, WMA, or WebM.",
        }

    try:
        lang_code = "unknown" if language.strip().lower() in {"auto", "unknown"} else _bcp47_lang(language)
    except ValueError as err:
        return {
            "status": "invalid_parameters",
            "provider": "sarvam",
            "model": settings.SARVAM_STT_MODEL,
            "transcript": "",
            "message": str(err),
        }

    chosen_mode = (mode or settings.SARVAM_STT_MODE or "codemix").strip().lower()
    if chosen_mode not in SUPPORTED_STT_MODES:
        return {
            "status": "invalid_parameters",
            "provider": "sarvam",
            "model": settings.SARVAM_STT_MODEL,
            "transcript": "",
            "message": "Unsupported transcription mode. Choose transcribe, translate, verbatim, translit, or codemix.",
        }

    if not settings.SARVAM_API_KEY or settings.SPEECH_PROVIDER.lower() != "sarvam":
        return {
            "status": "provider_unavailable",
            "provider": settings.SPEECH_PROVIDER,
            "model": settings.SARVAM_STT_MODEL,
            "transcript": "",
            "message": "Backend STT key is not set. Use browser Web Speech API on the client or provide SARVAM_API_KEY.",
        }

    # Do not send profile-derived medication names without a separate, explicit
    # disclosure/consent path. Use only non-patient-specific terms.
    combined_terms: List[str] = []
    for t in DEFAULT_MEDICAL_KEYTERMS:
        clean_t = (t or "").strip()[:64]
        if clean_t and clean_t not in combined_terms:
            combined_terms.append(clean_t)
        if len(combined_terms) >= 50:
            break

    headers = {"api-subscription-key": settings.SARVAM_API_KEY}
    form_data = {
        "model": settings.SARVAM_STT_MODEL,
        "mode": chosen_mode,
        "language_code": lang_code,
        "keyterms": json.dumps(combined_terms, ensure_ascii=False),
    }
    started = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=25.0, transport=transport) as client:
            resp = await client.post(
                f"{settings.SARVAM_BASE_URL.rstrip('/')}/speech-to-text",
                headers=headers,
                files={"file": (filename, audio_bytes, content_type)},
                data=form_data,
            )
    except (httpx.TimeoutException, httpx.RequestError) as exc:
        return {
            "status": "provider_error",
            "provider": "sarvam",
            "model": settings.SARVAM_STT_MODEL,
            "transcript": "",
            "message": f"Sarvam STT connection error: {type(exc).__name__}.",
        }

    latency_ms = round((time.perf_counter() - started) * 1000, 1)
    if resp.status_code >= 400:
        error_status, message = _provider_error_status(resp.status_code)
        return {
            "status": error_status,
            "provider": "sarvam",
            "model": settings.SARVAM_STT_MODEL,
            "transcript": "",
            "latency_ms": latency_ms,
            "message": message,
        }
    try:
        data = resp.json()
    except ValueError:
        return {
            "status": "provider_error",
            "provider": "sarvam",
            "model": settings.SARVAM_STT_MODEL,
            "transcript": "",
            "latency_ms": latency_ms,
            "message": "Sarvam STT returned an invalid response.",
        }
    if not isinstance(data, dict):
        return {
            "status": "provider_error",
            "provider": "sarvam",
            "model": settings.SARVAM_STT_MODEL,
            "transcript": "",
            "latency_ms": latency_ms,
            "message": "Sarvam STT returned an invalid response.",
        }
    transcript = data.get("transcript")
    if not isinstance(transcript, str) or not transcript.strip():
        return {
            "status": "no_speech",
            "provider": "sarvam",
            "model": settings.SARVAM_STT_MODEL,
            "transcript": "",
            "language": data.get("language_code"),
            "latency_ms": latency_ms,
            "message": "No clear speech was transcribed. Please check the recording and try again.",
        }
    language_probability = data.get("language_probability")
    if (
        isinstance(language_probability, bool)
        or not isinstance(language_probability, (int, float))
        or not 0 <= language_probability <= 1
    ):
        language_probability = None
    return {
        "status": "ok",
        "provider": "sarvam",
        "model": settings.SARVAM_STT_MODEL,
        "mode": chosen_mode,
        "transcript": transcript.strip(),
        "language": data.get("language_code"),
        "language_probability": language_probability,
        "keyterms_count": len(combined_terms),
        "latency_ms": latency_ms,
    }


async def synthesize_speech_text(
    text: str,
    language: str = "en",
    model: Optional[str] = None,
    speaker: Optional[str] = None,
    pace: Optional[float] = None,
    sample_rate: Optional[int] = None,
    codec: Optional[str] = None,
    protected_terms: Optional[List[str]] = None,
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> Dict[str, Any]:
    """Synthesize normalized speakable prose via Sarvam Bulbul v4 Flash or v3."""
    settings = get_settings()
    if len(text) > MAX_TTS_STREAM_CHARS:
        return {
            "status": "invalid_parameters",
            "provider": "sarvam",
            "audio_base64": None,
            "speakable_text": "",
            "speech_segments": [],
            "message": f"Speech input exceeds the {MAX_TTS_STREAM_CHARS}-character application limit.",
        }
    speakable_text, matched_terms = prepare_speakable_text(text, language, protected_terms)
    segments = segment_for_streaming(speakable_text)

    try:
        cfg = resolve_tts_config(
            model=model,
            speaker=speaker,
            language=language,
            pace=pace,
            sample_rate=sample_rate,
            codec=codec,
        )
    except ValueError as err:
        return {
            "status": "invalid_parameters",
            "provider": "sarvam",
            "audio_base64": None,
            "speakable_text": speakable_text,
            "speech_segments": segments,
            "message": str(err),
        }

    if not speakable_text:
        return {
            "status": "invalid_parameters",
            "provider": "sarvam",
            "model": cfg["model"],
            "audio_base64": None,
            "speakable_text": "",
            "speech_segments": [],
            "message": "Speech text cannot be empty.",
        }
    if len(speakable_text) > MAX_TTS_CHARS:
        return {
            "status": "invalid_parameters",
            "provider": "sarvam",
            "model": cfg["model"],
            "speaker": cfg["speaker"],
            "audio_base64": None,
            "speakable_text": speakable_text,
            "speech_segments": segments,
            "message": f"Speech text exceeds Sarvam REST's {MAX_TTS_CHARS}-character limit; split it at sentence boundaries.",
        }

    if not settings.SARVAM_API_KEY or settings.SPEECH_PROVIDER.lower() != "sarvam":
        return {
            "status": "provider_unavailable",
            "provider": settings.SPEECH_PROVIDER,
            "model": cfg["model"],
            "speaker": cfg["speaker"],
            "pace": cfg["pace"],
            "language": cfg["language_code"],
            "audio_base64": None,
            "speakable_text": speakable_text,
            "speech_segments": segments,
            "pronunciation_terms": matched_terms,
            "estimated_cost_inr": 0.0,
            "message": "Backend TTS key is not set. Client should use browser speechSynthesis fallback.",
        }

    headers = {
        "api-subscription-key": settings.SARVAM_API_KEY,
        "Content-Type": "application/json",
    }
    payload = build_sarvam_tts_payload(speakable_text, cfg)
    started = time.perf_counter()

    try:
        async with httpx.AsyncClient(timeout=20.0, transport=transport) as client:
            resp = await client.post(
                f"{settings.SARVAM_BASE_URL.rstrip('/')}/text-to-speech",
                headers=headers,
                json=payload,
            )
    except (httpx.TimeoutException, httpx.RequestError) as exc:
        return {
            "status": "provider_error",
            "provider": "sarvam",
            "model": cfg["model"],
            "speaker": cfg["speaker"],
            "audio_base64": None,
            "speakable_text": speakable_text,
            "speech_segments": segments,
            "message": f"Sarvam TTS network/timeout error: {type(exc).__name__}.",
        }

    total_ms = round((time.perf_counter() - started) * 1000, 1)
    if resp.status_code >= 400:
        error_status, message = _provider_error_status(resp.status_code)
        return {
            "status": error_status,
            "provider": "sarvam",
            "model": cfg["model"],
            "speaker": cfg["speaker"],
            "audio_base64": None,
            "speakable_text": speakable_text,
            "speech_segments": segments,
            "total_ms": total_ms,
            "message": message,
        }

    try:
        data = resp.json()
    except ValueError:
        data = {}
    audios = data.get("audios") if isinstance(data, dict) else None
    encoded_audio = audios[0] if isinstance(audios, list) and audios else None
    if not isinstance(encoded_audio, str) or not encoded_audio:
        return {
            "status": "provider_error",
            "provider": "sarvam",
            "model": cfg["model"],
            "speaker": cfg["speaker"],
            "audio_base64": None,
            "speakable_text": speakable_text,
            "speech_segments": segments,
            "total_ms": total_ms,
            "message": "Sarvam TTS returned no audio.",
        }
    try:
        decoded_audio = base64.b64decode(encoded_audio, validate=True)
    except (binascii.Error, ValueError):
        decoded_audio = b""
    if not decoded_audio:
        return {
            "status": "provider_error",
            "provider": "sarvam",
            "model": cfg["model"],
            "speaker": cfg["speaker"],
            "audio_base64": None,
            "speakable_text": speakable_text,
            "speech_segments": segments,
            "total_ms": total_ms,
            "message": "Sarvam TTS returned invalid audio data.",
        }

    return {
        "status": "ok",
        "provider": "sarvam",
        "model": cfg["model"],
        "speaker": cfg["speaker"],
        "pace": cfg["pace"],
        "sample_rate": cfg["sample_rate"],
        "codec": cfg["codec"],
        "content_type": cfg["content_type"],
        "language": cfg["language_code"],
        "audio_base64": encoded_audio,
        "speakable_text": speakable_text,
        "speech_segments": segments,
        "pronunciation_terms": matched_terms,
        "total_ms": total_ms,
        "estimated_cost_inr": estimate_tts_cost_inr(len(speakable_text), cfg["model"]),
    }


async def stream_speech_chunks(
    text: str,
    language: str = "en",
    model: Optional[str] = None,
    speaker: Optional[str] = None,
    pace: Optional[float] = None,
    sample_rate: Optional[int] = None,
    codec: Optional[str] = None,
    protected_terms: Optional[List[str]] = None,
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> AsyncIterator[bytes]:
    """
    Stream neural audio bytes from Sarvam `/text-to-speech/stream` sentence-by-sentence
    for rapid time-to-first-audio playback and clean cancellation handling.
    """
    settings = get_settings()
    if not settings.SARVAM_API_KEY or settings.SPEECH_PROVIDER.lower() != "sarvam":
        raise RuntimeError("Sarvam TTS credentials unavailable.")

    speakable_text, _ = prepare_speakable_text(text, language, protected_terms)
    if not speakable_text:
        raise ValueError("Speech text cannot be empty.")
    if len(speakable_text) > MAX_TTS_STREAM_CHARS:
        raise ValueError(
            f"Speech text exceeds Sarvam HTTP streaming's {MAX_TTS_STREAM_CHARS}-character limit."
        )
    cfg = resolve_tts_config(
        model=model,
        speaker=speaker,
        language=language,
        pace=pace,
        sample_rate=sample_rate,
        codec=codec or "mp3",
    )
    if cfg["codec"] not in {"mp3", "wav"}:
        raise ValueError("The application streaming response supports only mp3 and wav.")
    if cfg["sample_rate"] not in {8000, 16000, 22050, 24000}:
        raise ValueError("Sarvam HTTP streaming supports sample rates up to 24000 Hz.")
    segments = segment_for_streaming(speakable_text, max_chunk_chars=350)
    headers = {
        "api-subscription-key": settings.SARVAM_API_KEY,
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=30.0, transport=transport) as client:
            for seg in segments:
                payload = build_sarvam_tts_payload(seg, cfg)
                async with client.stream(
                    "POST",
                    f"{settings.SARVAM_BASE_URL.rstrip('/')}/text-to-speech/stream",
                    headers=headers,
                    json=payload,
                ) as resp:
                    if resp.status_code >= 400:
                        raise RuntimeError(f"Sarvam stream HTTP {resp.status_code}")
                    async for chunk in resp.aiter_bytes(chunk_size=4096):
                        if chunk:
                            yield chunk
    except asyncio.CancelledError:
        raise
