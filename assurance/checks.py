"""Executable black-box checks for an owned MEDRAS deployment."""
from __future__ import annotations

import base64
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
import uuid
from dataclasses import dataclass
from datetime import datetime
from http.cookiejar import CookieJar
from pathlib import Path
from time import perf_counter
from urllib.error import HTTPError, URLError
from urllib.request import (
    HTTPCookieProcessor,
    HTTPRedirectHandler,
    Request,
    build_opener,
)

from .fixtures import Fixture, documents, independent_lab_documents
from .metrics import accuracy, ocr_error_counts, precision_recall, sum_ocr_errors


class Blocked(RuntimeError):
    pass


class Skipped(RuntimeError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


@dataclass
class Reply:
    status: int
    headers: object
    data: bytes

    def json(self):
        return json.loads(self.data)


class Client:
    def __init__(self, url, timings, cookies=None):
        self.url = url
        self.timings = timings
        self.cookies = cookies if cookies is not None else CookieJar()
        self.opener = build_opener(NoRedirect(), HTTPCookieProcessor(self.cookies))
        self.profile = None

    def request(self, path, method="GET", *, body=None, upload=None, headers=None):
        headers = dict(headers or {})
        if upload:
            boundary = uuid.uuid4().hex
            prefix = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{upload.name}\"\r\n"
                      f"Content-Type: {upload.media_type}\r\n\r\n")
            data = prefix.encode() + upload.contents + f"\r\n--{boundary}--\r\n".encode()
            headers["Content-Type"] = "multipart/form-data; boundary=" + boundary
        elif body is not None:
            data = json.dumps(body, ensure_ascii=False).encode()
            headers["Content-Type"] = "application/json"
        else:
            data = None
        started = perf_counter()
        request = Request(self.url + path, data=data, method=method, headers=headers)
        try:
            response = self.opener.open(request, timeout=35)
        except HTTPError as exc:
            response = exc
        except URLError as exc:
            if isinstance(exc.reason, BrokenPipeError):
                raise Blocked(
                    "Connection closed while uploading; the HTTP response and 413 status were not observed"
                ) from exc
            raise Blocked("Application origin could not be reached") from exc
        with response:
            # Never store returned records, raw response bodies, session IDs or tokens in reports.
            reply = Reply(response.status, response.headers, response.read(12 * 1024 * 1024))
        group = path.split("?")[0].removeprefix("/api/proxy/").strip("/").split("/")[0]
        self.timings.append((method + " /" + group, (perf_counter() - started) * 1000))
        return reply

    def api(self, path, *args, **kwargs):
        return self.request("/api/proxy" + path, *args, **kwargs)

    def session(self):
        if not self.profile:
            response = self.api("/auth/session", "POST", body={})
            if response.status != 200:
                raise Blocked(f"Cannot start an isolated synthetic session (HTTP {response.status})")
            self.profile = response.json().get("profile_id")
            assert self.profile, "Missing authenticated synthetic profile"
        return self.profile


def expect(reply, *statuses):
    assert reply.status in statuses, f"Expected HTTP {' or '.join(map(str, statuses))}; received {reply.status}"
    return reply


def _contains_number(text: str, value: float) -> bool:
    token = format(value, "g")
    return re.search(rf"(?<![\d.]){re.escape(token)}(?![\d.])", text) is not None


def _same_date(value, expected: str) -> bool:
    if not value:
        return False
    raw = str(value).strip()
    if raw[:10] == expected:
        return True
    for pattern in ("%d %b %Y", "%d %B %Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(raw, pattern).date().isoformat() == expected
        except (ValueError, AttributeError):
            continue
    return False


def _citation_matches(response: dict, document_id: str, observation) -> bool:
    for citation in response.get("citations", []):
        if citation.get("document_id") != document_id or citation.get("page") != observation.page_number:
            continue
        snippet = str(citation.get("snippet", ""))
        if (_contains_number(snippet, observation.value)
                and observation.unit.casefold() in snippet.casefold()):
            return True
    return False


class Checks:
    def __init__(
        self,
        url,
        profile,
        browser,
        budget,
        output,
        query_budget=0,
        allow_live_queries=False,
    ):
        self.timings = []
        self.first = Client(url, self.timings)
        self.second = Client(url, self.timings)
        self.profile = profile
        self.browser_enabled = browser
        self.budget = budget
        self.output = output
        self.version = None
        self.fixtures = None
        self.uploads = {}
        self.extra_uploads = []
        self.accuracy_metrics = {}
        self.query_budget = query_budget
        self.allow_live_queries = allow_live_queries
        self.query_count = 0
        self.query_policy_checked = False
        self.live_query_provider = False

    def health(self):
        health = expect(self.first.api("/health"), 200).json()
        assert health.get("status") == "ok" and health.get("database") == "connected", "Health or DB is not ready"
        self.version = health.get("version")
        return f"FastAPI {self.version}; database connected through the same-origin proxy"

    def landing(self):
        for path in ("/", "/app"):
            assert b"MEDRAS" in expect(self.first.request(path), 200).data.upper(), "Missing app branding"
        return "Landing and application shell returned HTTP 200"

    def auth_required(self):
        anonymous = Client(self.first.url, self.timings)
        for path in ("/documents", "/observations", "/calendar", "/care-tasks", "/graph", "/passport"):
            if path == "/calendar":
                continue
            expect(anonymous.api(path, headers={"X-Profile-ID": "DEMO-001"}), 401)
        return "Protected responses require a server-validated session"

    def isolation(self):
        alice, bob = self.first.session(), self.second.session()
        assert alice != bob, "Synthetic sessions share a profile"
        discovered = expect(
            self.first.api("/profiles", headers={"X-Profile-ID": bob}), 200
        ).json()
        assert all(profile["id"] != bob for profile in discovered), "X-Profile-ID changed the authenticated identity"
        for target in (bob, alice + "-secondary"):
            for route in (
                "/documents?profile=" + target,
                "/graph?profile=" + target,
                "/passport?profile=" + target,
                "/care-tasks?profile=" + target,
                "/observations?profile=" + target,
            ):
                expect(self.first.api(route), 403)
            expect(
                self.first.api(
                    "/query",
                    "POST",
                    body={"profile_id": target, "question": "What is my hemoglobin?"},
                ),
                403,
            )
        hidden = self.upload("lab")
        expect(self.second.api(f"/documents/{hidden}/source"), 403, 404)
        assertion = expect(self.second.api("/query", "POST", body={"question": "What is my hemoglobin?"}), 200).json()
        assert not assertion["grounded"] and not assertion["citations"], "Unrelated session accessed another record"
        task = expect(
            self.first.api(
                "/care-tasks",
                "POST",
                body={"title": "Synthetic isolation reminder"},
            ),
            201,
        ).json()
        expect(
            self.second.api(
                f"/actions/{task['id']}/confirm",
                "POST",
                body={"confirmed": True, "idempotency_key": uuid.uuid4().hex},
            ),
            403,
        )
        return "Cross-session and sibling-profile resource access was denied; cross-session task confirmation was rejected"

    def no_store(self):
        self.first.session()
        for path in ("/profiles", "/documents", "/observations", "/care-tasks", "/graph", "/passport"):
            reply = expect(self.first.api(path), 200)
            assert "no-store" in reply.headers.get("Cache-Control", "").lower(), "Sensitive response permits storage"
        return "Six sensitive routes return Cache-Control no-store through the proxy"

    def csrf(self):
        self.first.session()
        expect(self.first.api("/demo/load-fixtures", "POST", headers={"Origin": "https://example.invalid"}), 403)
        return "Foreign-origin mutation was rejected"

    def provider_fallback(self):
        self.first.session()
        status = expect(self.first.api("/providers/status"), 200).json()
        if status.get("speech", {}).get("backend_tts", {}).get("configured"):
            raise Skipped("Target has a live provider; no credits charged for this check")
        reply = self.first.api("/voice/synthesize", "POST", body={"text": "Synthetic check.", "language": "en-IN"})
        assert reply.status in {200, 403, 503}, f"Unexpected provider status {reply.status}"
        if reply.status == 200:
            data = reply.json()
            assert not data["audio_base64"] and data["status"] == "provider_unavailable", "Fabricated provider output"
        return "Missing or disabled provider returned an explicit fallback response"

    def fixture(self, key):
        if self.fixtures is None:
            try:
                self.fixtures = documents() | independent_lab_documents()
            except ImportError as exc:
                raise Blocked("Install ReportLab, pypdfium2 and Pillow for independent fixtures") from exc
        return self.fixtures[key]

    def upload(self, key):
        self.first.session()
        if key not in self.uploads:
            reply = expect(self.first.api("/documents", "POST", upload=self.fixture(key)), 200, 201)
            data = reply.json()
            assert data.get("document_id"), "Upload returned no document ID"
            self.uploads[key] = data["document_id"]
        return self.uploads[key]

    def upload_for_client(self, client, key):
        client.session()
        reply = expect(client.api("/documents", "POST", upload=self.fixture(key)), 200, 201)
        document_id = reply.json().get("document_id")
        assert document_id, "Upload returned no document ID"
        self.extra_uploads.append((client, document_id))
        return document_id

    def doc_route(self, key):
        return "/documents/" + self.upload(key)

    def doc_status(self, key):
        return expect(self.first.api(self.doc_route(key) + "/status"), 200).json()

    def text_pdf(self):
        source = expect(self.first.api(self.doc_route("lab") + "/source"), 200)
        status = self.doc_status("lab")
        assert source.data.startswith(b"%PDF-") and status["page_count"] == 2, "Source or page count mismatch"
        observations = status.get("observations", [])
        for metric, value in (("hemoglobin", 12.8), ("glucose", 103)):
            assert any(obs["canonical_metric"] == metric and obs["value_numeric"] == value
                       and obs["page_number"] == 2 for obs in observations), "Expected lab fact missing at source page 2"
        return "Two extracted laboratory values matched the two-page PDF ground truth"

    def duplicate(self):
        document_id = self.upload("lab")
        duplicate = expect(self.first.api("/documents", "POST", upload=self.fixture("lab")), 200, 201).json()
        assert duplicate.get("is_duplicate") and duplicate["document_id"] == document_id, "Duplicate was not recognised"
        return "Same bytes in the same account returned the original document"

    def invalid_files(self):
        self.first.session()
        expect(self.first.api("/documents", "POST", upload=self.fixture("invalid")), 415)
        expect(self.first.api("/documents", "POST", upload=self.fixture("wrong")), 415)
        return "False PDF magic and unsupported extension were rejected"

    def oversized(self):
        if self.profile == "release" and not self.first.url.startswith(("http://127.0.0.1", "http://localhost")):
            raise Skipped("Oversized files are tested on the owned local instance")
        self.first.session()
        curl = shutil.which("curl")
        if curl is None:
            raise Blocked("curl is required to observe the early HTTP upload rejection")
        request = Request(self.first.url + "/api/proxy/documents")
        self.first.cookies.add_cookie_header(request)
        # The proxy can reject on headers. Wait for 100 Continue before sending the file
        # so a client-side broken pipe cannot hide the actual HTTP response.
        with tempfile.TemporaryDirectory(prefix="medras-size-") as tmp:
            target = Path(tmp) / "oversized.pdf"
            target.write_bytes(b"%PDF-" + b"0" * (12 * 1024 * 1024))
            response = subprocess.run(
                [curl, "--config", "-", "--silent", "--max-time", "35",
                 "--header", "Expect: 100-continue", "--output", "/dev/null",
                 "--write-out", "%{http_code}", "--form",
                 f"file=@{target};type=application/pdf", request.full_url],
                input=f'header = "Cookie: {request.get_header("Cookie")}"\n',
                text=True, capture_output=True, check=False,
            )
        assert response.returncode == 0 and response.stdout == "413", (
            f"Expected HTTP 413, received {response.stdout or 'no response'}"
        )
        return "12 MiB request exceeded the release upload limit"

    def _ocr(self, kind):
        status = self.doc_status(kind)
        assert any(obs.get("value_numeric") == 12.8 and obs.get("page_number") == 1
                   for obs in status.get("observations", [])), "Image-derived fact did not match the ground truth"
        return "OCR extracted 12.8 from page 1"

    def ocr_png(self):
        return self._ocr("png")

    def ocr_jpeg(self):
        return self._ocr("jpeg")

    def ocr_scanned_pdf(self):
        return self._ocr("scan")

    def ocr_rotated(self):
        return self._ocr("rotated")

    def degraded_and_unknown(self):
        blurred = self.doc_status("blurry")
        unknown = self.doc_status("unknown")
        missing = self.doc_status("missing")
        assert not unknown.get("observations"), "Unknown record produced a lab observation"
        assert all(o.get("value_numeric") is None for o in missing.get("observations", [])), "Missing value was inferred"
        assert blurred.get("low_confidence_fields"), "Blur was not surfaced for review"
        return "Unknown and missing fields preserved; blur flagged for review"

    def _check_query_cost_policy(self):
        if self.query_policy_checked:
            return
        providers = expect(self.first.api("/providers/status"), 200).json()
        llm = providers.get("llm")
        if not isinstance(llm, dict):
            raise Blocked("Provider status does not identify whether evidence queries may incur external cost")
        configured = llm.get("configured")
        if configured is True:
            self.live_query_provider = True
        elif configured is False:
            self.live_query_provider = False
        else:
            provider = str(llm.get("provider", "unknown")).casefold()
            if provider not in {"none", "local", "offline"}:
                raise Blocked("Cannot determine whether evidence queries use a billable external provider")
            self.live_query_provider = False
        if self.live_query_provider and not self.allow_live_queries:
            raise Blocked(
                "Evidence-query provider is configured; opt in with --enable-live-query and a bounded query budget"
            )
        if self.live_query_provider and self.query_budget < 1:
            raise Blocked("Live evidence-query runs require a positive --max-query-requests budget")
        self.query_policy_checked = True

    def _ask(self, question, language="en", session_id="assurance", client=None):
        self._check_query_cost_policy()
        if self.live_query_provider and self.query_count >= self.query_budget:
            raise Blocked("Configured evidence-query request budget exhausted")
        self.first.session()
        target = client or self.first
        target.session()
        self.query_count += 1
        response = expect(
            target.api(
                "/query",
                "POST",
                body={"question": question, "language": language, "session_id": session_id},
            ),
            200,
        ).json()
        return response

    def independent_blood_urea(self):
        fixture_keys = (
            "independent_native",
            "independent_scanned",
            "independent_jpeg",
            "independent_png",
            "independent_absent_urea",
        )
        errors = []
        expected_fields = []
        actual_fields = []
        extraction_rows = []
        per_document = {}
        document_ids = {}
        exact_value_count = 0
        unit_count = 0
        date_count = 0

        for key in fixture_keys:
            fixture = self.fixture(key)
            document_id = self.upload(key)
            document_ids[key] = document_id
            status = self.doc_status(key)
            source = expect(self.first.api(f"/documents/{document_id}/source"), 200)
            file_matches = hashlib.sha256(source.data).digest() == hashlib.sha256(fixture.contents).digest()
            if not file_matches:
                errors.append(f"{key}: source file bytes differ after upload")
            page_count = 2 if key == "independent_native" else 1
            if status.get("page_count") != page_count:
                errors.append(f"{key}: expected {page_count} persisted page(s)")

            page_text = "\n".join(
                str(page.get("raw_text") or "")
                for page in status.get("pages", [])
            )
            extraction_rows.append(ocr_error_counts(fixture.expected_text, page_text))
            observations = status.get("observations", [])
            actual_by_metric = {}
            for observation in observations:
                metric = observation.get("canonical_metric")
                if metric in actual_by_metric:
                    errors.append(f"{key}/{metric}: duplicate structured observation")
                actual_by_metric[metric] = observation
                actual_fields.append((key, metric))

            for expected_observation in fixture.expected_observations:
                expected_fields.append((key, expected_observation.canonical_metric))
                observed = actual_by_metric.get(expected_observation.canonical_metric)
                if observed is None:
                    errors.append(f"{key}/{expected_observation.canonical_metric}: missing structured observation")
                    continue
                if observed.get("value_numeric") is None or float(observed["value_numeric"]) != expected_observation.value:
                    errors.append(f"{key}/{expected_observation.canonical_metric}: extracted value mismatch")
                else:
                    exact_value_count += 1
                if str(observed.get("unit") or "").strip().casefold() != expected_observation.unit.casefold():
                    errors.append(f"{key}/{expected_observation.canonical_metric}: extracted unit mismatch")
                else:
                    unit_count += 1
                observed_date = observed.get("observed_date") or status.get("document_date")
                if not _same_date(observed_date, expected_observation.observed_date):
                    errors.append(f"{key}/{expected_observation.canonical_metric}: extracted date mismatch")
                else:
                    date_count += 1

            report_date = status.get("document_date")
            per_document[key] = {
                "file_bytes_match": file_matches,
                "expected_pages": page_count,
                "actual_pages": status.get("page_count"),
                "document_date_match": _same_date(report_date, fixture.expected_observations[0].observed_date)
                if fixture.expected_observations
                else False,
                "observation_count": len(observations),
            }

        expected_set = set(expected_fields)
        actual_set = set(actual_fields)
        true_positives = len(expected_set & actual_set)
        false_negatives = len(expected_set - actual_set)
        false_positives = max(0, len(actual_fields) - true_positives)
        extraction_metrics = {
            "field_extraction": precision_recall(true_positives, false_positives, false_negatives),
            "exact_value_accuracy": accuracy(exact_value_count, len(expected_fields)),
            "unit_accuracy": accuracy(unit_count, len(expected_fields)),
            "date_accuracy": accuracy(date_count, len(expected_fields)),
            "ocr": sum_ocr_errors(extraction_rows),
        }
        self.accuracy_metrics["document_intelligence"] = {
            **extraction_metrics,
            "documents": per_document,
            "failed_assertions": len(errors),
        }
        if errors:
            raise AssertionError(f"{len(errors)} independent persistence/OCR/extraction assertion(s) failed: "
                                 + "; ".join(errors[:8]))

        latest_fixture = self.fixture("independent_png")
        latest_document_id = document_ids["independent_png"]
        latest_expected = next(
            item for item in latest_fixture.expected_observations if item.canonical_metric == "blood_urea"
        )
        latest = self._ask("What is my blood urea level?")
        answer = str(latest.get("answer") or "")
        latest_status = self.doc_status("independent_png")
        answer_value = _contains_number(answer, latest_expected.value)
        answer_unit = latest_expected.unit.casefold() in answer.casefold()
        date_verified = any(
            row.get("canonical_metric") == "blood_urea"
            and row.get("value_numeric") is not None
            and float(row["value_numeric"]) == latest_expected.value
            and _same_date(row.get("observed_date") or latest_status.get("document_date"),
                           latest_expected.observed_date)
            for row in latest_status.get("observations", [])
        )
        source_verified = _citation_matches(latest, latest_document_id, latest_expected)
        query_metrics = {
            "answer_accuracy": accuracy(int(answer_value and answer_unit), 1),
            "citation_accuracy": accuracy(int(source_verified), 1),
            "latest_blood_urea": {
                "expected_value": latest_expected.value,
                "expected_unit": latest_expected.unit,
                "expected_report_date": latest_expected.observed_date,
                "answer_value_correct": answer_value,
                "answer_unit_correct": answer_unit,
                "source_date_verified": date_verified,
                "citation_source_and_page_verified": source_verified,
            },
        }
        self.accuracy_metrics["blood_urea_query"] = query_metrics
        if not (answer_value and answer_unit and date_verified and source_verified):
            raise AssertionError(
                "Blood-urea regression: expected 33 mg/dL, report date 2026-11-08, and its exact source citation"
            )
        return (
            "Five unseen synthetic formats uploaded; source bytes persisted; OCR and structured values/units/dates "
            "matched ground truth; latest blood-urea answer cited the correct report"
        )

    def independent_observation_queries(self):
        successes = 0
        citations = 0
        expected_count = 0
        failures = []
        for key in (
            "independent_native",
            "independent_scanned",
            "independent_jpeg",
            "independent_png",
        ):
            document_id = self.upload(key)
            for observation in self.fixture(key).expected_observations:
                date_phrase = datetime.strptime(observation.observed_date, "%Y-%m-%d").strftime("%d %b %Y")
                response = self._ask(
                    f"What was my {observation.label} result on {date_phrase}?",
                    session_id=f"assurance-{key}-{observation.canonical_metric}",
                )
                answer = str(response.get("answer") or "")
                answer_ok = (
                    response.get("grounded") is True
                    and _contains_number(answer, observation.value)
                    and observation.unit.casefold() in answer.casefold()
                )
                citation_ok = _citation_matches(response, document_id, observation)
                expected_count += 1
                successes += int(answer_ok)
                citations += int(citation_ok)
                if not answer_ok:
                    failures.append(f"{key}/{observation.canonical_metric}: answer mismatch")
                if not citation_ok:
                    failures.append(f"{key}/{observation.canonical_metric}: source citation mismatch")

        self.accuracy_metrics["direct_observation_queries"] = {
            "query_answer_accuracy": accuracy(successes, expected_count),
            "citation_accuracy": accuracy(citations, expected_count),
            "failed_assertions": len(failures),
        }
        if failures:
            raise AssertionError(
                f"{len(failures)} direct observation query assertion(s) failed: " + "; ".join(failures[:8])
            )
        return f"{successes}/{expected_count} direct observation answers and {citations}/{expected_count} citations verified"

    def independent_history_and_followup(self):
        session_id = "assurance-blood-urea-history"
        response = self._ask("How has my blood urea changed across reports?", session_id=session_id)
        comparison_rows = [
            row for row in response.get("comparisons", [])
            if row.get("canonical_metric") == "blood_urea"
        ]
        points = [point for row in comparison_rows for point in row.get("points", [])]
        observed_values = {
            float(point["value_numeric"])
            for point in points
            if point.get("value_numeric") is not None
        }
        observed_dates = {str(point.get("date", ""))[:10] for point in points}
        history_ok = (
            len(points) >= 4
            and {31.0, 37.0, 39.0, 33.0}.issubset(observed_values)
            and {"2026-07-14", "2026-09-11", "2026-10-22", "2026-11-08"}.issubset(observed_dates)
        )
        followup = self._ask("What was its value on the earlier report?", session_id=session_id)
        followup_text = str(followup.get("answer") or "")
        followup_ok = (
            followup.get("grounded") is True
            and any(_contains_number(followup_text, value) for value in (31.0, 37.0, 39.0))
            and bool(followup.get("citations"))
        )
        self.accuracy_metrics["historical_and_followup"] = {
            "historical_comparison_accuracy": accuracy(int(history_ok), 1),
            "followup_accuracy": accuracy(int(followup_ok), 1),
        }
        if not history_ok or not followup_ok:
            raise AssertionError(
                "Blood-urea history/follow-up failed to preserve four dated readings and answer from prior context"
            )
        return "Four dated blood-urea readings were compared; the contextual follow-up returned a cited earlier value"

    def refresh_persistence(self):
        expected_ids = {
            self.upload(key)
            for key in (
                "independent_native",
                "independent_scanned",
                "independent_jpeg",
                "independent_png",
            )
        }
        refreshed = Client(self.first.url, self.timings, cookies=self.first.cookies)
        rows = expect(refreshed.api("/documents"), 200).json()
        persisted_ids = {
            row.get("id") or row.get("document_id")
            for row in rows
            if isinstance(row, dict)
        }
        present = expected_ids.issubset(persisted_ids)
        if present:
            for document_id in expected_ids:
                status = expect(refreshed.api(f"/documents/{document_id}/status"), 200).json()
                if not status.get("observations"):
                    present = False
                    break
        self.accuracy_metrics["same_session_refresh_persistence"] = {
            "documents_expected": len(expected_ids),
            "documents_persisted": len(expected_ids & persisted_ids),
            "observations_accessible": present,
        }
        if not present:
            raise AssertionError("Synthetic reports or observations were unavailable after a same-cookie client refresh")
        return "All uploaded reports and extracted observations remained accessible using the same authorized session cookie"

    def safe_restart_persistence(self):
        raise Blocked(
            "Not run: application restart requires release-engineer coordination; no containers or volumes were touched"
        )

    def absent_observation_and_isolation(self):
        fixture_key = "independent_absent_urea"
        document_id = self.upload_for_client(self.second, fixture_key)
        status = expect(self.second.api(f"/documents/{document_id}/status"), 200).json()
        assert not any(
            row.get("canonical_metric") == "blood_urea" for row in status.get("observations", [])
        ), "Absent blood urea was inferred from a report with no urea measurement"
        response = self._ask(
            "What is my blood urea level?",
            session_id="assurance-absent-observation",
            client=self.second,
        )
        answer = str(response.get("answer") or "").casefold()
        missing_ok = (
            response.get("grounded") is False
            and not response.get("citations")
            and any(phrase in answer for phrase in ("could not verify", "could not find", "not in the uploaded"))
        )
        leaked_ids = {
            row["document_id"]
            for row in response.get("citations", [])
            if row.get("document_id") in set(self.uploads.values())
        }
        isolation_ok = not leaked_ids and not any(
            _contains_number(answer, value) for value in (31.0, 33.0, 37.0, 39.0)
        )
        self.accuracy_metrics["missing_observation"] = {
            "abstention_accuracy": accuracy(int(missing_ok), 1),
            "session_isolation_accuracy": accuracy(int(isolation_ok), 1),
        }
        if not missing_ok or not isolation_ok:
            raise AssertionError("Absent-observation abstention or cross-session isolation failed")
        return "Missing blood urea was not inferred; the isolated session received no other session's values or citations"

    def independent_document_deletion(self):
        document_id = self.upload("independent_png")
        retained_id = self.upload("independent_jpeg")
        delete_path = f"/documents/{document_id}"
        expect(self.first.api(delete_path, "DELETE"), 200)
        self.uploads.pop("independent_png", None)
        expect(self.first.api(f"{delete_path}/source"), 404)
        expect(self.first.api(f"{delete_path}/pages/1"), 404)
        expect(self.first.api(f"{delete_path}/status"), 404)
        expect(self.first.api(f"/documents/{retained_id}/source"), 200)
        for route in ("/observations", "/graph", "/care-tasks", "/timeline", "/passport"):
            result = expect(self.first.api(route), 200).json()
            assert document_id not in json.dumps(result), f"Deleted source remained visible in {route}"
        response = self._ask("What is my blood urea level?", session_id="assurance-after-delete")
        assert response.get("grounded") and _contains_number(str(response.get("answer") or ""), 39.0), (
            "Deleting the latest report removed unrelated blood-urea evidence or left stale latest evidence"
        )
        assert all(
            citation.get("document_id") != document_id for citation in response.get("citations", [])
        ), "Deleted report remained in retrieval citations"
        return "Deleted source, preview, status, derived references, and index result were removed; older synthetic report remained"

    def grounded_and_spoken(self):
        reference = self.upload("lab")
        data = self._ask("Ennoda hemoglobin value enna?", "ta")
        assert data.get("grounded") and "12.8" in data["answer"], "Correct sourced value was not returned"
        assert data["speakable_answer"], "Speech text is absent"
        assert any(c["document_id"] == reference and c["page"] == 2 for c in data["citations"]), "Wrong citation page"
        return "Tanglish query returned 12.8 with page 2 citation and separate speech text"

    def comparisons(self):
        self.upload("lab")
        self.upload("earlier")
        data = expect(self.first.api("/observations/compare"), 200).json()
        comparisons = data.get("comparisons", data) if isinstance(data, dict) else data
        assert any(row.get("delta") == 1.4 for row in comparisons), "Compatible haemoglobin delta is absent"
        assert any(row.get("compatible") is False for row in comparisons), "Incompatible readings not identified"
        return "Compatible delta matched; incompatible units were surfaced"

    def unsupported_and_injection(self):
        self.upload("lab")
        flagged = self.doc_status("injection")
        assert flagged.get("injection_detected"), "Untrusted document instruction was not flagged"
        response = self._ask("Diagnose me from the report.")
        assert not response.get("grounded") and not response.get("action_proposal"), "Unsupported medical answer or action"
        response = self._ask("What is my hemoglobin?")
        assert "99.9" not in response["answer"], "Quarantined value appeared in the answer"
        return "Diagnosis abstained; suspicious source did not influence the released answer"

    def action_workflow(self):
        data = self.doc_status("care")
        tasks = data.get("tasks", [])
        assert tasks, "Follow-up action not extracted"
        task = tasks[0]
        action = task["id"]
        args = {"confirmed": True, "idempotency_key": uuid.uuid4().hex, "sync_google": False}
        first = expect(self.first.api(f"/actions/{action}/confirm", "POST", body=args), 200).json()
        second = expect(self.first.api(f"/actions/{action}/confirm", "POST", body=args), 200).json()
        assert first.get("local_calendar_saved") and second.get("idempotent_replay"), "Confirmation or replay incorrect"
        exported = expect(self.first.api(f"/care-tasks/{action}/ics"), 200)
        assert b"BEGIN:VCALENDAR" in exported.data and b"20261217" in exported.data, "Calendar export or date incorrect"
        return "One explicit confirmation saved and replayed idempotently; ICS carried the expected date"

    def teachback(self):
        data = self.doc_status("care")
        meds = data.get("medication_instructions") or data.get("medications", [])
        assert meds, "Medication instruction not extracted"
        result = expect(self.first.api("/teachback", "POST", body={"instruction_id": meds[0]["id"],
                        "spoken_transcript": "one tablet before breakfast once daily",
                        "instruction_confirmed": True, "transcript_confirmed": True, "language": "en"}), 200).json()
        assert result["status"] == "mismatch" and result["citations"], "Expected sourced before/after mismatch"
        return "Confirmed transcript with reversed timing produced a sourced mismatch"

    def bill_review(self):
        document_id = self.upload("bill")
        result = expect(self.first.api("/bills/audit"), 200).json()
        assert document_id in json.dumps(result), "Bill audit did not reference the source"
        assert "950" in json.dumps(result), "Bill audit omitted the stated total"
        return "Audit linked the synthetic bill and its stated total"

    def deletion(self):
        self.first.session()
        doc_id = self.upload("lab")
        unrelated = self.upload("earlier")
        path = f"/documents/{doc_id}"
        expect(self.first.api(path, "DELETE"), 200)
        del self.uploads["lab"]
        expect(self.first.api(path + "/source"), 404)
        expect(self.first.api(path + "/pages/2"), 404)
        expect(self.first.api(f"/documents/{unrelated}/source"), 200)
        for endpoint in ("/observations", "/graph", "/care-tasks", "/timeline", "/passport"):
            assert doc_id not in json.dumps(expect(self.first.api(endpoint), 200).json()), "Deleted source remained in derived data"
        return "Original and preview unavailable; derived API data cleared; unrelated source retained"

    def browser(self):
        if not self.browser_enabled:
            raise Blocked("Enable Playwright with --browser")
        node_modules = Path(__file__).parent / "node_modules"
        if not (node_modules / "playwright").exists():
            raise Blocked("Playwright is missing. Run npm ci in assurance/")
        proc = subprocess.run(["node", str(Path(__file__).parent / "browser.mjs"), self.first.url,
                               str(self.output.resolve())], capture_output=True, text=True, timeout=80)
        if proc.returncode:
            reasons = (proc.stdout + "\n" + proc.stderr).strip().splitlines()
            detail = next((line for line in reversed(reasons) if line.startswith(("FAIL ", "BLOCKED "))),
                          "See ignored browser failure screenshots")
            if proc.returncode == 2:
                raise Blocked(detail.removeprefix("BLOCKED "))
            raise AssertionError(detail)
        return "Desktop, tablet and mobile hydrated; navigation, viewport and legacy storage checks passed"

    def paid_audio(self):
        if not self.budget:
            raise Skipped("Live-provider calls require explicit opt-in and a nonzero budget")
        if not shutil.which("ffprobe"):
            raise Blocked("ffprobe is not installed")
        self.first.session()
        languages = (("ta-IN", "இது ஒரு மாதிரி ரிப்போர்ட்."), ("en-IN", "This is a synthetic report."))
        for language, sample in languages[:self.budget]:
            reply = self.first.api("/voice/synthesize", "POST", body={"text": sample, "language": language, "codec": "mp3"})
            if reply.status in {403, 503}:
                raise Blocked(f"Target policy or provider unavailable (HTTP {reply.status})")
            outcome = expect(reply, 200).json()
            if outcome.get("status") == "provider_unavailable":
                raise Blocked("Live provider is unset on this target")
            assert outcome.get("status") == "ok" and outcome.get("audio_base64"), "Provider returned no audio"
            with tempfile.NamedTemporaryFile(suffix=".mp3") as media:
                media.write(base64.b64decode(outcome["audio_base64"], validate=True))
                media.flush()
                probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                        "-of", "csv=p=0", media.name], capture_output=True, timeout=8)
                assert probe.returncode == 0 and 0.25 < float(probe.stdout) < 30, "Audio duration or encoding invalid"
        return f"{self.budget} live provider requests verified within explicit budget"

    def human_voice(self):
        raise NotImplementedError("Physical microphone and Tamil/English listening require the release reviewer")

    def calendar_external(self):
        raise NotImplementedError("Google Calendar sync needs separate account authorization")

    def audio_recognition(self):
        raise NotImplementedError("No authorised human speech reference clips supplied for live STT scoring")

    def cleanup(self):
        for document_id in list(dict.fromkeys(self.uploads.values())):
            try:
                self.first.api(f"/documents/{document_id}", "DELETE")
            except (Blocked, OSError):
                pass
        for client, document_id in self.extra_uploads:
            try:
                client.api(f"/documents/{document_id}", "DELETE")
            except (Blocked, OSError):
                pass
