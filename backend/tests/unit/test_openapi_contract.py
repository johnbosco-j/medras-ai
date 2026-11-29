"""Verify FastAPI OpenAPI schema exposes every route expected by tests/test_acceptance.py."""
from __future__ import annotations

from app.main import app


def _normalize_path(path: str) -> str:
    return "/".join(
        "{}" if part.startswith("{") and part.endswith("}") else part
        for part in path.split("/")
    )


def test_openapi_exposes_all_acceptance_contract_routes():
    schema = app.openapi()
    paths = schema.get("paths", {})
    expected = [
        ("post", "/documents"),
        ("get", "/documents/{document_id}/status"),
        ("post", "/query"),
        ("get", "/care-tasks"),
        ("post", "/actions/{action_id}/confirm"),
        ("post", "/teachback"),
        ("get", "/providers/status"),
        ("get", "/health"),
    ]
    for method, route in expected:
        ops = next(
            (v for k, v in paths.items() if _normalize_path(k) == _normalize_path(route)),
            {},
        )
        assert method in ops, f"Missing OpenAPI route {method.upper()} {route}"
