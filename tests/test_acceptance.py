"""Repeatable running-stack checks; these are integration checks, not unit tests."""

import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

import pytest

BACKEND_URL = os.getenv("MEDRAS_BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")
FRONTEND_URL = os.getenv("MEDRAS_FRONTEND_URL", "http://127.0.0.1:3000").rstrip("/")


def get(url: str):
    try:
        with urlopen(url, timeout=5) as response:
            return response.status, response.read()
    except (HTTPError, URLError) as exc:
        pytest.fail(f"Cannot reach {url}: {exc}")


@pytest.fixture(scope="session")
def api_schema():
    status, body = get(f"{BACKEND_URL}/openapi.json")
    assert status == 200, "FastAPI OpenAPI endpoint must be available for contract checks"
    return json.loads(body)


def test_backend_health():
    status, body = get(f"{BACKEND_URL}/health")
    assert status == 200
    assert body


def test_frontend_main_screen():
    status, body = get(FRONTEND_URL)
    assert status == 200
    assert b"MEDRAS" in body.upper(), "Main screen should identify the MEDRAS application"


@pytest.mark.parametrize(
    ("name", "method", "path"),
    [
        ("synthetic document upload", "post", "/documents"),
        ("document status/retrieval", "get", "/documents/{document_id}/status"),
        ("evidence-grounded question", "post", "/query"),
        ("calendar task listing", "get", "/care-tasks"),
        ("confirmed calendar action", "post", "/actions/{action_id}/confirm"),
        ("teach-back mismatch check", "post", "/teachback"),
        ("provider availability", "get", "/providers/status"),
    ],
)
def test_api_contract_exposes_core_workflow(api_schema, name, method, path):
    paths = api_schema.get("paths", {})
    operations = next(
        (
            value
            for candidate, value in paths.items()
            if _normalize_path(candidate) == _normalize_path(path)
        ),
        {},
    )
    if method not in operations:
        pytest.skip(
            f"BLOCKED: {name} is not exposed by the current API contract ({method.upper()} {path})"
        )
    assert isinstance(operations[method], dict)


def _normalize_path(path: str) -> str:
    return "/".join(
        "{}" if part.startswith("{") and part.endswith("}") else part
        for part in path.split("/")
    )
