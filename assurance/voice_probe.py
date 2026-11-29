"""Opt-in local provider audition, using only synthetic text and the app's Sarvam adapter."""
from __future__ import annotations

import argparse
import asyncio
import base64
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = {
    "ta-IN": "இது ஒரு மாதிரி ரிப்போர்ட். கிரியாட்டினின் அளவு ஒன்று புள்ளி நான்கு.",
    "en-IN": "This is a synthetic example. The report lists creatinine at one point four milligrams per decilitre.",
}


async def probe(budget: int) -> list[dict]:
    from dotenv import dotenv_values

    key = os.environ.get("SARVAM_API_KEY") or dotenv_values(ROOT / ".env", interpolate=False).get("SARVAM_API_KEY")
    if not key:
        return [{"status": "BLOCKED", "detail": "SARVAM_API_KEY is unset"}]
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        return [{"status": "BLOCKED", "detail": "ffmpeg and ffprobe are required"}]
    os.environ["SARVAM_API_KEY"] = key
    os.environ["SARVAM_BASE_URL"] = "https://api.sarvam.ai"
    os.environ["SPEECH_PROVIDER"] = "sarvam"
    sys.path.insert(0, str(ROOT / "backend"))
    from app.services.speech.speech_service import synthesize_speech_text

    output = ROOT / "assurance" / "reports" / "audio_uploads"
    output.mkdir(exist_ok=True, parents=True)
    results = []
    for lang, sample in list(SAMPLES.items())[:budget]:
        data = await synthesize_speech_text(sample, language=lang, codec="mp3")
        row = {"language": lang, "model": data.get("model"), "speaker": data.get("speaker"),
               "total_ms": data.get("total_ms"), "status": "FAIL"}
        if data.get("status") != "ok" or not data.get("audio_base64"):
            provider_status = re.search(r"HTTP (\d{3})", data.get("message") or "")
            row["detail"] = f"Provider HTTP {provider_status[1]}" if provider_status else data.get("status", "empty audio")
            results.append(row)
            continue
        payload = base64.b64decode(data["audio_base64"], validate=True)
        file = output / f"audition-{lang}.mp3"
        file.write_bytes(payload)
        inspect = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration,format_name",
                                  "-of", "json", str(file)], capture_output=True, timeout=8)
        decode = subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(file), "-f", "null", "-"],
                                capture_output=True, timeout=8)
        try:
            media = json.loads(inspect.stdout)["format"]
            duration = float(media["duration"])
        except (KeyError, ValueError):
            media, duration = {}, 0.0
        if not inspect.returncode and not decode.returncode and 0.5 < duration < 40 and media.get("format_name") == "mp3":
            row.update(status="PASS", duration_s=round(duration, 3), bytes=len(payload), sample=file.name)
        else:
            row["detail"] = "Provider audio could not be fully decoded as the expected MP3"
        results.append(row)
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-requests", type=int, choices=range(1, 3), default=2)
    parser.add_argument("--enable-live-provider", action="store_true")
    args = parser.parse_args()
    if not args.enable_live_provider:
        parser.error("--enable-live-provider is required")
    try:
        rows = asyncio.run(probe(args.max_requests))
    except Exception as error:
        rows = [{"status": "FAIL", "detail": type(error).__name__}]
    result = {"scope": "synthetic adapter audition; human listening remains separate", "cases": rows}
    (ROOT / "assurance" / "reports" / "provider.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0 if all(item["status"] == "PASS" for item in rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
