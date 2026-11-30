#!/usr/bin/env python3
"""Check an owned keyless MEDRAS runtime with isolated synthetic sessions."""
from __future__ import annotations

import argparse
import json
import secrets
from http.cookiejar import CookieJar
from urllib.error import HTTPError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPCookieProcessor, Request, build_opener


def check(origin: str) -> None:
    def session():
        return build_opener(HTTPCookieProcessor(CookieJar()))

    def api(client, path: str, *, body: dict | None = None, expected: tuple[int, ...] = (200,)) -> dict | list:
        headers = {"Accept": "application/json"}
        if body is not None:
            headers.update({"Origin": origin, "Content-Type": "application/json"})
        request = Request(origin + "/api/proxy" + path, json.dumps(body).encode() if body is not None else None,
                          headers=headers)
        try:
            response = client.open(request, timeout=60)
        except HTTPError as error:
            response = error
        with response:
            if response.status not in expected:
                raise RuntimeError(f"{path.split('?')[0]} returned HTTP {response.status}, expected {expected}")
            return json.load(response)

    first, second = session(), session()
    api(first, "/documents", expected=(401,))
    providers = api(first, "/providers/status")
    if providers["llm"]["provider"] != "none":
        raise RuntimeError("Use a keyless runtime with LLM_PROVIDER=none")
    first_id = api(first, "/auth/session", body={})["profile_id"]
    second_id = api(second, "/auth/session", body={})["profile_id"]
    if not first_id or not second_id or secrets.compare_digest(first_id, second_id):
        raise RuntimeError("Isolated session allocation failed")
    if providers["speech"]["backend_tts"]["configured"]:
        raise RuntimeError("Use a keyless runtime with the speech provider disabled")
    speech = api(first, "/voice/synthesize", body={"text": "Synthetic voice check.", "language": "en-IN"})
    if speech.get("status") != "provider_unavailable" or speech.get("audio_base64") or speech.get("audio_url"):
        raise RuntimeError("Keyless synthesis did not return an explicit unavailable response")
    api(first, "/demo/load-fixtures", body={})
    documents = api(first, "/documents")
    if not documents:
        raise RuntimeError("The isolated synthetic session contains no documents")
    if api(second, "/documents"):
        raise RuntimeError("A second session could list documents from the populated session")
    result = api(first, "/query", body={"question": "What is my latest hemoglobin?", "language": "en"})
    if not result.get("grounded") or not result.get("citations"):
        raise RuntimeError("The loaded synthetic report yielded no grounded answer with citations")
    unknown = api(second, "/query", body={"question": "What is my latest hemoglobin?", "language": "en"})
    if unknown.get("grounded") or unknown.get("citations"):
        raise RuntimeError("The empty session retrieved another session's evidence")

    reference = result["citations"][0]
    reference_id = reference.get("document_id")
    if not reference_id or not reference.get("page"):
        raise RuntimeError("The citation is missing its document or page")
    endpoint = "/documents/" + quote(reference_id, safe="") + "/status"
    api(first, endpoint)
    api(second, endpoint, expected=(403, 404))

    appointment = api(first, "/query", body={"question": "When is my next follow-up appointment?", "language": "en"})
    proposal = appointment.get("action_proposal") or {}
    if not proposal.get("id") or not proposal.get("scheduled_at") or not appointment.get("citations"):
        raise RuntimeError("The synthetic appointment yielded no dated, cited proposal")
    if proposal.get("status") != "proposed":
        raise RuntimeError("The calendar task changed before confirmation")
    confirm_path = "/actions/" + quote(proposal["id"], safe="") + "/confirm"
    confirmation = {"confirmed": True, "idempotency_key": secrets.token_hex(16), "sync_google": False}
    saved = api(first, confirm_path, body=confirmation)
    if not saved.get("local_calendar_saved"):
        raise RuntimeError("The confirmed appointment was not saved locally")
    if not api(first, confirm_path, body=confirmation).get("idempotent_replay"):
        raise RuntimeError("Repeat calendar confirmation was not idempotent")
    if api(second, "/care-tasks"):
        raise RuntimeError("A second session could see the confirmed appointment")

    print("Verified synthetic documents, cited answer, explicit local confirmation, session isolation, and keyless speech fallback.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin", help="Owned app origin, running without paid providers")
    origin = parser.parse_args().origin.rstrip("/")
    url = urlsplit(origin)
    if url.scheme not in {"http", "https"} or not url.netloc or url.path or url.query or url.fragment:
        parser.error("Supply an http or https origin")
    check(origin)


if __name__ == "__main__":
    main()
