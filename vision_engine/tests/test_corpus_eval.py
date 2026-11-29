"""Evaluation test against Copilot's independent table-reading corpus."""
from __future__ import annotations

import sys
from pathlib import Path

VISION_ROOT = Path(__file__).resolve().parents[1]
APP_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(VISION_ROOT))
sys.path.insert(0, str(APP_ROOT))

from assurance.vision_fixtures import table_reading_fixtures  # noqa: E402
from benchmarks.benchmark_corpus import evaluate_engine  # noqa: E402
from medras_vision.engines.spatial_table import SpatialTableVisionEngine  # noqa: E402


def test_spatial_table_vision_beats_baseline_on_independent_corpus():
    fixtures = table_reading_fixtures()
    eng = SpatialTableVisionEngine(use_supervised_roles=True)
    res = evaluate_engine("spatial_table_supervised", eng, fixtures)

    # Must strictly exceed baseline 7/24 (0.2917) and prevent reference-range substitutions
    assert res["expected_fields"] == 24
    assert res["reference_range_substitutions"] == 0
    assert res["incorrect_values"] == 0
    assert res["unexpected_observations"] == 0
    assert res["complete_fields"] >= 22, f"Expected >=22/24 complete fields, got {res}"
