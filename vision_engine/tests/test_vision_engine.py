"""Unit tests for MEDRAS Vision schema, terminology, validation, and cell role intelligence."""
from __future__ import annotations

from medras_vision.capabilities import get_vision_capabilities
from medras_vision.cell_classifier import assign_table_column_roles
from medras_vision.terminology import canonicalize_analyte
from medras_vision.validation import (
    extract_dates_from_text,
    normalize_flag,
    normalize_reference_range,
    normalize_unit,
    parse_result_cell,
)


def test_blood_urea_and_bun_strictly_separate():
    c_urea, known_u = canonicalize_analyte("Blood Urea")
    c_bun, known_b = canonicalize_analyte("Blood Urea Nitrogen (BUN)")
    c_unknown, known_unk = canonicalize_analyte("Serum Procalcitonin")
    assert c_urea == "blood_urea" and known_u is True
    assert c_bun == "bun" and known_b is True
    assert c_urea != c_bun
    assert c_unknown == "serum_procalcitonin" and known_unk is False


def test_critical_value_parsing_preserves_sci_notation_operators_and_ranges():
    p_sci = parse_result_cell("2.45E5")
    assert p_sci.value_numeric == 245000.0
    assert p_sci.exact_raw == "2.45E5"

    p_sci2 = parse_result_cell("6.8e1")
    assert p_sci2.value_numeric == 68.0

    p_op = parse_result_cell("< 1.2")
    assert p_op.value_numeric == 1.2
    assert p_op.operator_symbol == "<"

    p_neg = parse_result_cell("-0.45")
    assert p_neg.value_numeric == -0.45

    # Reference range must never be parsed as a measured result
    p_rng = parse_result_cell("15 - 40")
    assert p_rng.value_numeric is None and p_rng.is_missing is True

    p_qual = parse_result_cell("Negative")
    assert p_qual.qualitative_value == "Negative" and p_qual.is_missing is False


def test_unit_range_flag_and_date_normalization():
    assert normalize_unit("mg/d1") == ("mg/dL", "mg/dL")
    assert normalize_unit("/uL") == ("/uL", "/uL")
    assert normalize_reference_range("7.0 = 20.0") == "7.0 - 20.0"

    orig, st = normalize_flag("HIGH", 42.1, None, None, "15 - 40")
    assert orig == "HIGH" and st == "high"

    rep_d, col_d = extract_dates_from_text("Report date: 02 Oct 2026\nCollected: 01 Oct 2026")
    assert rep_d == "2026-10-02"
    assert col_d == "2026-10-01"


def test_column_role_assignment_handles_reordered_columns():
    headers = ["Reference range", "Unit", "Measured value", "Examination", "Flag"]
    rows = [
        ["15 - 40", "mg/dL", "37.4", "Blood Urea", "NORMAL"],
        ["7.0 - 20.0", "mg/dL", "17.9", "BUN", "NORMAL"],
        ["70 - 100", "mg/dL", "6.8e1", "Glucose", "LOW"],
    ]
    roles, _ = assign_table_column_roles(
        headers, rows, [0.1, 0.3, 0.5, 0.7, 0.9], use_supervised=True
    )
    assert roles[0] == "reference_range"
    assert roles[1] == "unit"
    assert roles[2] == "result"
    assert roles[3] == "analyte"
    assert roles[4] == "flag"


def test_capabilities_report_is_truthful():
    caps = get_vision_capabilities()
    assert caps["engines"]["spatial_table_v1"]["available"] is True
    assert "platform" in caps


def test_source_flag_conflict_blocks_decimal_loss() -> None:
    from medras_vision.validation import has_result_flag_conflict, parse_result_cell

    assert has_result_flag_conflict(parse_result_cell("102"), "NORMAL", "0.60 - 1.20")
    assert not has_result_flag_conflict(parse_result_cell("1.02"), "NORMAL", "0.60 - 1.20")
    assert not has_result_flag_conflict(parse_result_cell(">1.02"), "NORMAL", "0.60 - 1.20")
    assert not has_result_flag_conflict(parse_result_cell("102"), "NORMAL", "See notes: 0.60 - 1.20")
