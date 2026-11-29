"""Bounded single-worker HTTP policy for the synthetic release."""
from __future__ import annotations

from collections import Counter
from time import monotonic

from fastapi import Request
from fastapi.responses import JSONResponse

from app.core.config import Settings


class RateWindow:
    def __init__(self, period: int):
        self.period = period
        self.epoch = -1
        self.counts: Counter[str] = Counter()

    def take(self, key: str, maximum: int) -> bool:
        current = int(monotonic()) // self.period
        if current != self.epoch:
            self.counts.clear()
            self.epoch = current
        if maximum < 1 or self.counts[key] >= maximum or len(self.counts) >= 4096 and key not in self.counts:
            return False
        self.counts[key] += 1
        return True


def apply_http_policy(app, settings: Settings) -> None:
    origins = {origin.strip().rstrip("/") for origin in settings.TRUSTED_WEB_ORIGINS.split(",") if origin.strip()}
    sessions = RateWindow(3600)
    requests = RateWindow(60)
    speech = RateWindow(3600)

    def fail(status: int, reason: str):
        extra = {"Retry-After": "60"} if status == 429 else {}
        return JSONResponse({"detail": reason}, status_code=status,
                            headers={"Cache-Control": "no-store", **extra})

    @app.middleware("http")
    async def release_policy(request: Request, call_next):
        path = request.url.path
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            origin = request.headers.get("origin")
            if (origin and origin.rstrip("/") not in origins
                    or request.headers.get("sec-fetch-site") == "cross-site"):
                return fail(403, "Cross-origin mutation is not permitted.")
            length = request.headers.get("content-length")
            if length is None and request.headers.get("transfer-encoding"):
                return fail(411, "A bounded request length is required.")
            if length is not None and not length.isdecimal():
                return fail(400, "Invalid content length.")
            maximum = (settings.MAX_UPLOAD_SIZE_MB * 1024 + 64) * 1024
            if length and (len(length) > 12 or int(length) > maximum):
                return fail(413, "Request exceeds the upload limit.")

        host = request.client.host if request.client else "local"
        if path != "/health" and not requests.take(host, 450):
            return fail(429, "Request limit reached.")
        if path == "/auth/session" and request.method == "POST" and not sessions.take(host, 120):
            return fail(429, "Session creation limit reached.")
        if path.startswith("/voice/") and request.method == "POST" and settings.SPEECH_PROVIDER == "sarvam":
            if settings.PUBLIC_DEMO and not settings.LIVE_PROVIDER_IN_PUBLIC_DEMO:
                return fail(503, "Live speech is disabled in the public demo.")
            # Requests admitted to the provider routes, including failed attempts, count against the budget.
            if not speech.take("provider", settings.VOICE_REQUESTS_PER_HOUR):
                return fail(429, "Live speech request budget reached.")

        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response
