"""Run MEDRAS Assurance against a running application."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from statistics import median
from time import perf_counter
from urllib.parse import urlsplit

from .checks import Blocked, Checks, Skipped

ROOT = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Result:
    id: str
    suite: str
    status: str
    duration_ms: float
    detail: str


def report(output: Path, metadata: dict, results: list[Result]) -> None:
    output.mkdir(parents=True, exist_ok=True)
    counts = {name: 0 for name in ("PASS", "FAIL", "BLOCKED", "SKIPPED", "NOT TESTED")}
    counts.update(Counter(row.status for row in results))
    payload = dict(
        metadata,
        schema_version=2,
        counts=counts,
        accuracy_metrics=metadata.get("accuracy_metrics", {}),
        results=[asdict(row) for row in results],
    )
    (output / "latest.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    lines = ["# MEDRAS Assurance", "", f"Target {metadata['target']} · {metadata['profile']} · {metadata['timestamp']}",
             "", " · ".join(f"{name} {count}" for name, count in counts.items()),
             "", "| Check | Status | Duration (ms) | Evidence |", "| --- | --- | ---: | --- |"]
    lines.extend(f"| {r.id} | {r.status} | {r.duration_ms:.1f} | {r.detail.replace('|', '/')} |" for r in results)
    metrics_json = json.dumps(metadata.get("accuracy_metrics", {}), indent=2, sort_keys=True)
    lines += ["", "## Accuracy metrics", "", "```json", metrics_json, "```", "",
              f"Reproduce with `{metadata['reproduce']}`.", "",
              "Timings are round trips from the runner. Audio naturalness and microphone quality require human review.", ""]
    (output / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    cards = "".join(f"<li><strong>{n}</strong> {escape(name)}</li>" for name, n in counts.items())
    body = "".join(f"<tr><th scope='row'>{escape(r.id)}</th><td>{escape(r.suite)}</td>"
                   f"<td>{escape(r.status)}</td><td>{r.duration_ms:.1f}</td><td>{escape(r.detail)}</td></tr>" for r in results)
    (output / "latest.html").write_text(f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>MEDRAS Assurance</title>
<style>body{{font:16px system-ui;color:#171925;background:#faf8ef;margin:clamp(1rem,5vw,4rem)}}
ul{{display:flex;gap:1.6rem;flex-wrap:wrap;padding:0;list-style:none}} table{{border-collapse:collapse;width:100%}}
th,td{{padding:.65rem;text-align:left;border-bottom:1px solid #bbb7cb}} thead{{background:#e4def8}} .table{{overflow:auto}}</style>
<h1>MEDRAS Assurance</h1><p>{escape(metadata["target"])} · {escape(metadata["profile"])} · {escape(metadata["timestamp"])}</p>
<ul>{cards}</ul><div class="table"><table><thead><tr><th>Check</th><th>Suite</th><th>Status</th>
<th>Duration (ms)</th><th>Evidence</th></tr></thead><tbody>{body}</tbody></table></div>
<h2>Accuracy metrics</h2><pre>{escape(metrics_json)}</pre>
<p>Reproduce with <code>{escape(metadata["reproduce"])}</code>.</p></html>""", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    run = subcommands.add_parser("run")
    run.add_argument("--target", choices=["local", "docker", "deployment"], default="local")
    run.add_argument("--profile", choices=["quick", "full", "release"], default="full")
    run.add_argument("--url", default=os.environ.get("MEDRAS_ASSURANCE_URL"))
    run.add_argument("--output", type=Path, default=ROOT / "reports")
    run.add_argument("--browser", action="store_true")
    run.add_argument("--enable-live-provider", action="store_true")
    run.add_argument("--max-provider-requests", type=int, choices=range(3), default=0)
    run.add_argument("--enable-live-query", action="store_true")
    run.add_argument("--max-query-requests", type=int, choices=range(41), default=0)
    compare = subcommands.add_parser(
        "compare-tables",
        help="Upload one synthetic table corpus to baseline and MEDRAS Vision API targets",
    )
    compare.add_argument("--baseline-url", help="Owned URL for the pre-Vision baseline reader")
    compare.add_argument("--vision-url", help="Owned URL for the MEDRAS Vision reader")
    compare.add_argument("--output", type=Path, default=ROOT / "reports" / "table-reading")
    args = parser.parse_args()
    if args.command == "compare-tables":
        if not args.baseline_url and not args.vision_url:
            parser.error("configure at least one of --baseline-url or --vision-url")
        for name in ("baseline_url", "vision_url"):
            value = getattr(args, name)
            if not value:
                continue
            parsed_target = urlsplit(value)
            if (
                parsed_target.scheme not in {"http", "https"}
                or not parsed_target.hostname
                or parsed_target.username
                or parsed_target.path not in {"", "/"}
                or parsed_target.query
                or parsed_target.fragment
            ):
                parser.error(f"--{name.replace('_', '-')} must be an owned origin with no credentials or path")
        if args.baseline_url and args.vision_url:
            baseline_origin = urlsplit(args.baseline_url)
            vision_origin = urlsplit(args.vision_url)
            baseline_key = (
                baseline_origin.scheme.casefold(),
                (baseline_origin.hostname or "").casefold(),
                baseline_origin.port or (443 if baseline_origin.scheme.casefold() == "https" else 80),
            )
            vision_key = (
                vision_origin.scheme.casefold(),
                (vision_origin.hostname or "").casefold(),
                vision_origin.port or (443 if vision_origin.scheme.casefold() == "https" else 80),
            )
            if baseline_key == vision_key:
                parser.error("baseline and Vision must be distinct API origins")
        from .vision_compare import run_comparison

        accuracy_metrics, rows, exit_code = run_comparison(args.baseline_url, args.vision_url)
        reproduce = ["python", "-m", "assurance", "compare-tables"]
        if args.baseline_url:
            reproduce.extend(["--baseline-url", args.baseline_url])
        if args.vision_url:
            reproduce.extend(["--vision-url", args.vision_url])
        reproduce.extend(["--output", str(args.output)])
        report(
            args.output,
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "target": "black-box reader comparison",
                "origin": "baseline and/or MEDRAS Vision API",
                "profile": "table-reading",
                "commit": None,
                "application_version": None,
                "reproduce": " ".join(reproduce),
                "accuracy_metrics": accuracy_metrics,
                "live_provider_request_budget": 0,
                "evidence_query_requests": 0,
                "performance": {},
            },
            [Result(**row) for row in rows],
        )
        return exit_code

    url = args.url or "http://127.0.0.1:3000"
    parsed = urlsplit(url)
    if (parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username
            or parsed.path not in {"", "/"} or parsed.query or parsed.fragment):
        parser.error("--url must be an owned application origin with no credentials or path")
    if args.target == "deployment" and (not args.url or parsed.scheme != "https"):
        parser.error("--target deployment requires an explicit HTTPS --url")
    if args.enable_live_provider != (args.max_provider_requests > 0):
        parser.error("set both --enable-live-provider and a positive --max-provider-requests")
    if args.enable_live_query != (args.max_query_requests > 0):
        parser.error("set both --enable-live-query and a positive --max-query-requests")
    checks = Checks(
        url.rstrip("/"),
        args.profile,
        args.browser,
        args.max_provider_requests,
        args.output,
        query_budget=args.max_query_requests,
        allow_live_queries=args.enable_live_query,
    )
    manifest = json.loads((ROOT / "manifest.json").read_text())
    results = []
    for item in manifest:
        if args.profile not in item["profiles"]:
            results.append(Result(item["id"], item["suite"], "SKIPPED", 0, "Outside this profile"))
            continue
        start = perf_counter()
        try:
            detail = getattr(checks, item["id"])()
            status = "PASS"
        except Skipped as exc:
            status, detail = "SKIPPED", str(exc)
        except Blocked as exc:
            status, detail = "BLOCKED", str(exc)
        except NotImplementedError as exc:
            status, detail = "NOT TESTED", str(exc)
        except AssertionError as exc:
            status, detail = "FAIL", str(exc) or "Expected outcome did not match"
        except Exception as exc:
            status, detail = "FAIL", type(exc).__name__
        row = Result(item["id"], item["suite"], status, round((perf_counter() - start) * 1000, 2), detail)
        results.append(row)
        print(f"{status:10s} {row.id}  {row.detail}", flush=True)
    checks.cleanup()
    args_out = ["python", "-m", "assurance", "run", "--target", args.target,
                "--profile", args.profile, "--url", url]
    if args.browser:
        args_out.append("--browser")
    if args.enable_live_provider:
        args_out.extend(["--enable-live-provider", "--max-provider-requests", str(args.max_provider_requests)])
    if args.enable_live_query:
        args_out.extend(["--enable-live-query", "--max-query-requests", str(args.max_query_requests)])
    sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=False).stdout.strip()
    timings = defaultdict(list)
    for route, ms in checks.timings:
        timings[route].append(ms)
    report(args.output, {"timestamp": datetime.now(timezone.utc).isoformat(), "target": args.target,
                         "origin": parsed.netloc, "profile": args.profile, "commit": sha or None,
                         "application_version": checks.version, "reproduce": " ".join(args_out),
                         "accuracy_metrics": checks.accuracy_metrics,
                         "live_provider_request_budget": checks.budget,
                         "evidence_query_requests": checks.query_count,
                         "performance": {route: {"n": len(values), "median_ms": round(median(values), 2)}
                                         for route, values in timings.items()}}, results)
    return int(any(r.status == "FAIL" or args.profile == "release" and r.status in {"BLOCKED", "NOT TESTED"}
                   for r in results))


if __name__ == "__main__":
    sys.exit(main())
