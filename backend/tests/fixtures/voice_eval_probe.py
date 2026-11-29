"""Bounded Sarvam voice audition using synthetic Tamil and Indian-English text.

Dry-run by default. Pass --live to make the fixed eight-request, potentially billable
audition. Audio is written only when a real provider response contains valid audio.
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import html
import io
import json
import re
import wave
from pathlib import Path
from typing import Any

from app.services.speech.speech_service import (
    get_speech_provider_status,
    synthesize_speech_text,
    transcribe_audio_bytes,
)

SCRIPTS = {
    "A_greeting": (
        "வணக்கம்! நான் MEDRAS. உங்களோட medical reports-ஐ புரிஞ்சுக்க உதவுறேன். "
        "என்ன தெரிஞ்சுக்கணும்?"
    ),
    "B_laboratory_comparison": (
        "போன report-ல creatinine 1.1-ஆ இருந்திருக்கு. இப்போ 1.4-ஆ இருக்கு. "
        "இந்த இரண்டு reports-யும் ஒண்ணா காட்டட்டுமா?"
    ),
    "C_appointment_confirmation": (
        "உங்களோட discharge summary-ல டிசம்பர் ஐந்தாம் தேதி, காலை பத்து மணிக்கு "
        "follow-up appointment இருக்குன்னு போட்டிருக்கு. Calendar-ல சேர்க்கட்டுமா?"
    ),
    "D_teach_back_clarification": (
        "ஒரு விஷயத்தை மட்டும் சரி பண்ணிக்கலாம். உங்க prescription-ல காலை உணவுக்குப் "
        "பிறகு எடுத்துக்கணும்னு இருக்கு. உணவுக்கு முன்னாடி இல்ல."
    ),
    "E_indian_english_explanation": (
        "I've compared your two reports. Would you like me to explain the recorded "
        "changes one at a time?"
    ),
}

# Exactly eight requested calls: compare two Tamil voices and two Tamil paces,
# plus two Indian-English personas. Other Tamil scenarios use the default voice.
AUDITIONS = [
    ("A_greeting", "ta", "bulbul:v4-flash", "gokul_ta_narration", 0.9),
    ("A_greeting", "ta", "bulbul:v4-flash", "gokul_ta_narration", 1.1),
    ("A_greeting", "ta", "bulbul:v4-flash", "vijay_ta_narration", 1.0),
    ("B_laboratory_comparison", "ta", "bulbul:v4-flash", "gokul_ta_narration", 1.0),
    ("C_appointment_confirmation", "ta", "bulbul:v4-flash", "gokul_ta_narration", 1.0),
    ("D_teach_back_clarification", "ta", "bulbul:v4-flash", "gokul_ta_narration", 1.0),
    ("E_indian_english_explanation", "en", "bulbul:v4-flash", "ritu_en_medical", 1.0),
    ("E_indian_english_explanation", "en", "bulbul:v4-flash", "simran_en_customer", 1.0),
]


def _slug(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]+", "_", value).strip("_")


def _wav_duration(audio: bytes) -> float | None:
    try:
        with wave.open(io.BytesIO(audio), "rb") as wav:
            return round(wav.getnframes() / float(wav.getframerate()), 2)
    except (wave.Error, EOFError, ZeroDivisionError):
        return None


def _write_listen_page(out_dir: Path, rows: list[dict[str, Any]]) -> None:
    items = []
    for row in rows:
        label = " · ".join(
            [
                row["scenario"],
                row["voice"],
                f'{row["pace"]}×',
                row["status"],
            ]
        )
        audio = row.get("audio_file")
        player = (
            f'<audio controls preload="none" src="{html.escape(audio, quote=True)}"></audio>'
            if audio
            else "<p>No audio generated for this run.</p>"
        )
        preference = html.escape(
            f'{row["model"]}/{row["voice"]}/{row["pace"]}', quote=True
        )
        selector = (
            f'<label><input type="radio" name="preferred-voice" value="{preference}">'
            " Select as preferred sample</label>"
        )
        items.append(
            f"<section><h2>{html.escape(label)}</h2>{selector}{player}</section>"
        )
    page = """<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>MEDRAS synthetic voice auditions</title>
<style>body{font:16px system-ui;max-width:760px;margin:2rem auto;padding:0 1rem;color:#18202a}
section{padding:1rem 0;border-bottom:1px solid #ddd}audio{width:100%}
.notice{background:#fff5da;padding:1rem;border-radius:.5rem}</style>
<h1>MEDRAS synthetic voice auditions</h1>
<p class="notice">Synthetic content only. Listen to the available recordings and select a
voice based on human review. This page does not certify pronunciation, naturalness, or
clinical suitability.</p>
<p id="choice">Preferred sample: none selected</p>
""" + "\n".join(items) + "\n</html>"
    page = page.replace(
        "\n</html>",
        """
<script>
document.querySelectorAll('input[name="preferred-voice"]').forEach((input) => {
  input.addEventListener("change", () => {
    document.getElementById("choice").textContent = `Preferred sample: ${input.value}`;
  });
});
</script>
</html>""",
    )
    (out_dir / "index.html").write_text(page, encoding="utf-8")


async def run_transcription_probe(filename: str) -> dict[str, Any]:
    out_dir = Path(__file__).parent / "recordings" / "voice_samples"
    audio_path = out_dir / filename
    if not audio_path.is_file() or audio_path.parent.resolve() != out_dir.resolve():
        raise FileNotFoundError("Run the live TTS audition first to create the synthetic WAV sample.")
    audio = audio_path.read_bytes()
    result = await transcribe_audio_bytes(
        audio,
        audio_path.name,
        language="auto",
        mode="codemix",
    )
    report = {
        "provider": result.get("provider", "sarvam"),
        "model": result.get("model", "saaras:v4"),
        "language_requested": "auto",
        "mode": "codemix",
        "input_file": filename,
        "input_bytes": len(audio),
        "status": result.get("status"),
        "detected_language": result.get("language"),
        "language_probability": result.get("language_probability"),
        "latency_ms": result.get("latency_ms"),
        "transcript": result.get("transcript", ""),
        "message": result.get("message"),
        "synthetic_only": True,
    }
    (out_dir / "stt_probe_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return report


async def run_probe(live: bool) -> dict[str, Any]:
    out_dir = Path(__file__).parent / "recordings" / "voice_samples"
    out_dir.mkdir(parents=True, exist_ok=True)
    provider_status = get_speech_provider_status()["backend_tts"]
    configured = bool(provider_status.get("configured"))
    rows = []

    for scenario, language, model, voice, pace in AUDITIONS:
        if configured and not live:
            result = {
                "status": "not_run_requires_live_opt_in",
                "message": "Provider is configured; pass --live to make bounded paid requests.",
            }
        else:
            result = await synthesize_speech_text(
                SCRIPTS[scenario],
                language=language,
                model=model,
                speaker=voice,
                pace=pace,
                sample_rate=22050,
                codec="wav",
            )

        audio_file = None
        audio_bytes = b""
        encoded = result.get("audio_base64")
        if result.get("status") == "ok" and isinstance(encoded, str):
            try:
                audio_bytes = base64.b64decode(encoded, validate=True)
            except (ValueError, base64.binascii.Error):
                audio_bytes = b""
            if audio_bytes:
                filename = _slug(f"{scenario}_{voice}_{pace}x") + ".wav"
                (out_dir / filename).write_bytes(audio_bytes)
                audio_file = filename

        rows.append(
            {
                "scenario": scenario,
                "provider": result.get("provider", "sarvam"),
                "model": model,
                "voice": voice,
                "language": language,
                "pace": pace,
                "codec": "wav",
                "audio_bytes": len(audio_bytes) if audio_bytes else None,
                "duration_seconds": _wav_duration(audio_bytes) if audio_bytes else None,
                "synthesis_latency_ms": result.get("total_ms"),
                "estimated_synthesis_cost_inr": result.get("estimated_cost_inr"),
                "status": result.get("status"),
                "message": result.get("message"),
                "audio_file": audio_file,
            }
        )

    report = {
        "provider_status": provider_status.get("status"),
        "configured": configured,
        "live_opt_in": live,
        "max_requests": len(AUDITIONS),
        "synthetic_only": True,
        "human_listening_required": True,
        "runs": rows,
    }
    (out_dir / "probe_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    _write_listen_page(out_dir, rows)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live",
        action="store_true",
        help="Opt in to at most eight Sarvam TTS requests using synthetic sample text.",
    )
    parser.add_argument(
        "--refresh-listen-page",
        action="store_true",
        help="Rebuild the local player page from an existing probe report without provider calls.",
    )
    parser.add_argument(
        "--transcribe-sample",
        choices=["A_greeting_gokul_ta_narration_0_9x.wav"],
        help="Make one live Saaras v4 transcription request for the synthetic Tamil greeting WAV.",
    )
    args = parser.parse_args()
    if args.refresh_listen_page:
        out_dir = Path(__file__).parent / "recordings" / "voice_samples"
        report_path = out_dir / "probe_report.json"
        report = json.loads(report_path.read_text(encoding="utf-8"))
        _write_listen_page(out_dir, report["runs"])
        print(f"Updated {out_dir / 'index.html'} without provider requests.")
        return
    if args.transcribe_sample:
        report = asyncio.run(run_transcription_probe(args.transcribe_sample))
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return
    report = asyncio.run(run_probe(args.live))
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
