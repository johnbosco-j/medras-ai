"""
Comparative benchmark on Copilot's independent 4-fixture / 24-field table-reading corpus
(medras-app/assurance/vision_fixtures.py — used for evaluation ONLY, never training).
Measures complete field accuracy, exact values, units, reference ranges, flags, dates,
pages, missing/false extractions, range substitutions, latency, and memory across engines.
"""
from __future__ import annotations

import json
import re
import resource
import sys
import tempfile
from pathlib import Path
from time import perf_counter
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from assurance.vision_fixtures import ExpectedTableField, table_reading_fixtures  # noqa: E402
from medras_vision.capabilities import get_vision_capabilities  # noqa: E402
from medras_vision.engines.docling_engine import (  # noqa: E402
    DoclingTableFormerEngine,
    GraniteDoclingEngine,
)
from medras_vision.engines.spatial_table import SpatialTableVisionEngine  # noqa: E402
from medras_vision.schema import VisionDocumentResult  # noqa: E402

_NUM_RE = re.compile(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?")


def _range_nums(v: Any) -> tuple[float, ...]:
    return tuple(float(x) for x in _NUM_RE.findall(str(v or "")))


def _same_range(actual: Any, expected: str) -> bool:
    left = _range_nums(actual)
    right = _range_nums(expected)
    return len(left) == len(right) and all(
        abs(a - b) <= max(1e-6, abs(b) * 1e-9) for a, b in zip(left, right)
    )


def _same_num(actual: Any, expected: float) -> bool:
    if actual is None:
        return False
    try:
        val = float(actual)
    except (TypeError, ValueError):
        return False
    return abs(val - expected) <= max(1e-6, abs(expected) * 1e-9)


def _norm_flag(v: Any) -> str:
    raw = str(v or "").strip().casefold()
    if raw in {"h", "high", "abnormal high"}:
        return "high"
    if raw in {"l", "low", "abnormal low"}:
        return "low"
    if raw in {"n", "normal", "within range"}:
        return "normal"
    return raw


def _score_cand(exp: ExpectedTableField, obs: dict) -> tuple[int, ...]:
    return (
        int(obs.get("page_number") == exp.page),
        int(str(obs.get("observed_date") or "")[:10] == exp.report_date),
        int(_same_num(obs.get("value_numeric"), exp.value)),
        int(str(obs.get("unit") or "").strip().casefold() == exp.unit.casefold()),
        int(_same_range(obs.get("reference_range"), exp.reference_range)),
    )


def evaluate_engine(engine_label: str, engine_obj: Any, fixtures: dict) -> Dict[str, Any]:
    total_exp = 0
    complete = 0
    val_ok_n = 0
    unit_ok_n = 0
    date_ok_n = 0
    page_ok_n = 0
    range_ok_n = 0
    flag_ok_n = 0
    missing_n = 0
    wrong_n = 0
    range_sub_n = 0
    unexpected_n = 0
    review_n = 0
    per_fixture: Dict[str, Any] = {}

    t_start = perf_counter()
    for fkey, fix in fixtures.items():
        suffix = ".pdf" if fix.media_type == "application/pdf" else ".jpg"
        f_t0 = perf_counter()
        with tempfile.NamedTemporaryFile(suffix=suffix) as tmp:
            tmp.write(fix.contents)
            tmp.flush()
            res: VisionDocumentResult = engine_obj.read_document(
                Path(tmp.name),
                fix.media_type,
                document_id=f"bench-{fkey}",
                patient_id="BENCH-SYNTH",
            )
        f_ms = round((perf_counter() - f_t0) * 1000.0, 2)

        obs_dicts = [o.to_backend_observation() for o in res.observations]
        used: set[int] = set()
        f_complete = 0
        f_missing = 0
        f_wrong = 0
        f_details: List[Dict[str, Any]] = []

        for exp in fix.expected_fields:
            total_exp += 1
            cands = [
                (i, row)
                for i, row in enumerate(obs_dicts)
                if i not in used and row.get("canonical_metric") == exp.metric
            ]
            if cands:
                idx, actual = max(cands, key=lambda p: _score_cand(exp, p[1]))
                used.add(idx)
            else:
                actual = None

            if actual is None or actual.get("value_numeric") is None:
                missing_n += 1
                f_missing += 1

            v_ok = actual is not None and _same_num(actual.get("value_numeric"), exp.value)
            u_ok = actual is not None and str(actual.get("unit") or "").strip().casefold() == exp.unit.casefold()
            d_ok = actual is not None and str(actual.get("observed_date") or "")[:10] == exp.report_date
            p_ok = actual is not None and actual.get("page_number") == exp.page
            r_ok = actual is not None and _same_range(actual.get("reference_range"), exp.reference_range)
            fl_ok = actual is not None and _norm_flag(actual.get("status_flag")) == exp.flag.casefold()

            val_ok_n += int(v_ok)
            unit_ok_n += int(u_ok)
            date_ok_n += int(d_ok)
            page_ok_n += int(p_ok)
            range_ok_n += int(r_ok)
            flag_ok_n += int(fl_ok)

            if actual is not None and actual.get("value_numeric") is not None and not v_ok:
                wrong_n += 1
                f_wrong += 1
                rng_vals = _range_nums(exp.reference_range)
                if any(abs(float(actual["value_numeric"]) - e) < 1e-6 for e in rng_vals):
                    range_sub_n += 1
            if actual and actual.get("needs_review"):
                review_n += 1
            if actual is not None and all((v_ok, u_ok, d_ok, p_ok, r_ok, fl_ok)):
                complete += 1
                f_complete += 1

            if not all((v_ok, u_ok, d_ok, p_ok, r_ok, fl_ok)):
                f_details.append(
                    {
                        "metric": exp.metric,
                        "page": exp.page,
                        "expected": {
                            "val": exp.value,
                            "unit": exp.unit,
                            "date": exp.report_date,
                            "range": exp.reference_range,
                            "flag": exp.flag,
                        },
                        "actual": {
                            "val": actual.get("value_numeric") if actual else None,
                            "unit": actual.get("unit") if actual else None,
                            "date": actual.get("observed_date") if actual else None,
                            "range": actual.get("reference_range") if actual else None,
                            "flag": actual.get("status_flag") if actual else None,
                            "page": actual.get("page_number") if actual else None,
                        },
                    }
                )

        unexp = [row for i, row in enumerate(obs_dicts) if i not in used]
        unexpected_n += len(unexp)
        per_fixture[fkey] = {
            "complete": f_complete,
            "expected": len(fix.expected_fields),
            "missing": f_missing,
            "wrong": f_wrong,
            "unexpected": len(unexp),
            "latency_ms": f_ms,
            "mismatches": f_details,
        }

    total_ms = round((perf_counter() - t_start) * 1000.0, 2)
    peak_rss_mb = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024 * 1024), 1)
    return {
        "engine": engine_label,
        "expected_fields": total_exp,
        "complete_fields": complete,
        "complete_accuracy": round(complete / max(1, total_exp), 4),
        "exact_value_accuracy": round(val_ok_n / max(1, total_exp), 4),
        "unit_accuracy": round(unit_ok_n / max(1, total_exp), 4),
        "date_accuracy": round(date_ok_n / max(1, total_exp), 4),
        "page_accuracy": round(page_ok_n / max(1, total_exp), 4),
        "reference_range_accuracy": round(range_ok_n / max(1, total_exp), 4),
        "flag_accuracy": round(flag_ok_n / max(1, total_exp), 4),
        "missing_values": missing_n,
        "incorrect_values": wrong_n,
        "reference_range_substitutions": range_sub_n,
        "unexpected_observations": unexpected_n,
        "review_required_count": review_n,
        "total_latency_ms": total_ms,
        "process_peak_rss_mb": peak_rss_mb,
        "per_fixture": per_fixture,
    }


def main() -> None:
    fixtures = table_reading_fixtures()
    caps = get_vision_capabilities()
    results: Dict[str, Any] = {
        "capabilities": caps,
        "baseline_reported_in_assurance": {
            "complete_fields": 7,
            "expected_fields": 24,
            "complete_accuracy": round(7 / 24, 4),
            "exact_value_accuracy": 0.625,
            "unit_accuracy": 0.3333,
            "missing_values": 9,
            "unexpected_observations": 3,
        },
        "engines": [],
    }

    # Engine 1: Spatial Table (Deterministic Role Baseline)
    results["engines"].append(
        evaluate_engine("spatial_table_deterministic", SpatialTableVisionEngine(use_supervised_roles=False), fixtures)
    )

    # Engine 2: Spatial Table + Supervised Column-Role Classifier
    results["engines"].append(
        evaluate_engine("spatial_table_supervised", SpatialTableVisionEngine(use_supervised_roles=True), fixtures)
    )

    # Engine 3: IBM Docling + TableFormer (Accurate mode) if installed and not skipped
    if "--skip-docling" not in sys.argv:
        docling_eng = DoclingTableFormerEngine()
        if docling_eng.is_available():
            try:
                results["engines"].append(evaluate_engine("docling_tableformer_accurate", docling_eng, fixtures))
            except Exception as exc:
                results["engines"].append({"engine": "docling_tableformer_accurate", "error": str(exc)})

    # Engine 4: Granite-Docling 258M MLX if requested via --with-granite
    if "--with-granite" in sys.argv:
        g_eng = GraniteDoclingEngine()
        if g_eng.is_available():
            try:
                results["engines"].append(evaluate_engine("granite_docling_258m_mlx", g_eng, fixtures))
            except Exception as exc:
                results["engines"].append({"engine": "granite_docling_258m_mlx", "error": str(exc)})

    out_dir = Path(__file__).parent / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "corpus_benchmark.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
