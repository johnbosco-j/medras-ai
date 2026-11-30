from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.http_policy import apply_http_policy


def _speech_client(*, public_demo: bool, voice_budget: int):
    app = FastAPI()
    apply_http_policy(app, Settings(
        _env_file=None,
        SPEECH_PROVIDER="sarvam",
        PUBLIC_DEMO=public_demo,
        LIVE_PROVIDER_IN_PUBLIC_DEMO=False,
        VOICE_REQUESTS_PER_HOUR=voice_budget,
    ))
    provider_requests = []

    @app.post("/voice/synthesize")
    def synthetic_provider():
        provider_requests.append(True)
        return {"synthetic": True}

    return TestClient(app), provider_requests


def test_synthetic_public_demo_disables_provider_calls():
    client, requests = _speech_client(public_demo=True, voice_budget=1)
    rejected = client.post("/voice/synthesize", json={})
    assert rejected.status_code == 503
    assert rejected.headers["cache-control"] == "no-store"
    assert requests == []


def test_provider_budget_limits_requests_before_the_provider():
    client, requests = _speech_client(public_demo=False, voice_budget=1)
    first = client.post("/voice/synthesize", json={})
    assert first.status_code == 200
    limited = client.post("/voice/synthesize", json={})
    assert limited.status_code == 429
    assert limited.headers["retry-after"] == "60"
    assert requests == [True]
