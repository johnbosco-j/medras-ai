"""
Medical column-role classification and multiline row-association intelligence.
Supports both a deterministic header+content baseline and a compact supervised
multinomial logistic regression model trained on disjoint synthetic lab table families.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from medras_vision.schema import ColumnRole
from medras_vision.validation import (
    FLAG_TOKENS,
    NUMERIC_SCI_RE,
    QUALITATIVE_VALUES,
    RANGE_RE,
    UNIT_RE,
)

ROLES: Tuple[ColumnRole, ...] = (
    "analyte",
    "result",
    "unit",
    "reference_range",
    "flag",
    "methodology",
    "comments",
)

MODEL_PATH = Path(__file__).parent / "models" / "column_role_model.json"

FEATURE_NAMES: Tuple[str, ...] = (
    "hdr_analyte",
    "hdr_result",
    "hdr_unit",
    "hdr_range",
    "hdr_flag",
    "hdr_method",
    "hdr_comment",
    "frac_range",
    "frac_unit",
    "frac_numeric_sci",
    "frac_flag",
    "frac_alpha_label",
    "frac_qualitative",
    "norm_mean_len",
    "x_center",
    "rel_col_idx",
)

_HDR_PATTERNS: Dict[str, Tuple[str, ...]] = {
    "hdr_analyte": ("test", "analyte", "investigation", "examination", "parameter", "bio-marker", "biomarker", "assay name", "description"),
    "hdr_result": ("result", "observed", "measured", "value", "finding", "reading"),
    "hdr_unit": ("unit", "uom", "units"),
    "hdr_range": ("ref", "range", "interval", "normal", "biological", "limit"),
    "hdr_flag": ("flag", "status", "abnormal", "alert", "h/l", "indicator"),
    "hdr_method": ("method", "methodology", "technique", "instrument"),
    "hdr_comment": ("comment", "remark", "note", "specimen"),
}


def extract_column_features(
    header_text: str,
    body_cells: Sequence[str],
    x_center: float,
    col_index: int,
    num_cols: int,
) -> List[float]:
    """Compute 16 geometric + lexical features for a table column."""
    h_low = re.sub(r"\s+", " ", (header_text or "").strip().lower())
    hdr_feats = [
        1.0 if any(k in h_low for k in _HDR_PATTERNS[key]) else 0.0
        for key in (
            "hdr_analyte",
            "hdr_result",
            "hdr_unit",
            "hdr_range",
            "hdr_flag",
            "hdr_method",
            "hdr_comment",
        )
    ]

    non_empty = [re.sub(r"\s+", " ", c.strip()) for c in body_cells if c and c.strip()]
    n = max(1, len(non_empty))

    n_range = 0
    n_unit = 0
    n_num = 0
    n_flag = 0
    n_alpha = 0
    n_qual = 0
    tot_len = 0

    for cell in non_empty:
        tot_len += len(cell)
        c_low = cell.lower()
        is_rng = bool(RANGE_RE.match(cell)) or bool(re.search(r"\d\s*[-–—=]\s*\d", cell))
        is_unit = bool(UNIT_RE.match(cell.replace(" ", "")))
        is_flag = c_low in FLAG_TOKENS
        is_qual = c_low in QUALITATIVE_VALUES
        is_num = (not is_rng) and bool(NUMERIC_SCI_RE.match(cell))
        is_alpha = (
            (not is_unit)
            and (not is_flag)
            and (not is_rng)
            and (not is_num)
            and bool(re.search(r"[a-zA-Z]{2,}", cell))
        )
        n_range += int(is_rng)
        n_unit += int(is_unit)
        n_num += int(is_num)
        n_flag += int(is_flag)
        n_alpha += int(is_alpha)
        n_qual += int(is_qual)

    return hdr_feats + [
        n_range / n,
        n_unit / n,
        n_num / n,
        n_flag / n,
        n_alpha / n,
        n_qual / n,
        min(1.0, (tot_len / n) / 30.0),
        min(1.0, max(0.0, float(x_center))),
        col_index / max(1, num_cols - 1),
    ]


def deterministic_column_scores(features: Sequence[float]) -> Dict[ColumnRole, float]:
    """Rule-based baseline scoring for each role using header + cell-type fractions."""
    (
        h_ana, h_res, h_uni, h_rng, h_flg, h_mth, h_cmt,
        f_rng, f_uni, f_num, f_flg, f_alp, f_qua,
        _mlen, _xc, _ridx,
    ) = features

    scores: Dict[ColumnRole, float] = {
        "analyte": 0.45 * h_ana + 0.45 * f_alp - 0.30 * (f_rng + f_uni + f_num),
        "result": 0.45 * h_res + 0.45 * (f_num + 0.6 * f_qua) - 0.50 * f_rng - 0.30 * f_uni,
        "unit": 0.50 * h_uni + 0.50 * f_uni - 0.35 * f_num,
        "reference_range": 0.45 * h_rng + 0.55 * f_rng - 0.35 * f_num,
        "flag": 0.45 * h_flg + 0.55 * f_flg - 0.30 * f_num,
        "methodology": 0.70 * h_mth + 0.15 * f_alp,
        "comments": 0.70 * h_cmt + 0.15 * f_alp,
    }
    return scores


class SupervisedColumnRoleModel:
    """Lightweight pure-Python multinomial logistic regression inference from JSON weights."""

    def __init__(self, weights: List[List[float]], bias: List[float], mean: List[float], scale: List[float], classes: List[str]):
        self.weights = weights
        self.bias = bias
        self.mean = mean
        self.scale = scale
        self.classes = classes

    @classmethod
    def load(cls, path: Path = MODEL_PATH) -> Optional["SupervisedColumnRoleModel"]:
        if not path.is_file():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return cls(
                weights=data["weights"],
                bias=data["bias"],
                mean=data["mean"],
                scale=data["scale"],
                classes=data["classes"],
            )
        except Exception:
            return None

    def predict_probs(self, features: Sequence[float]) -> Dict[ColumnRole, float]:
        x_norm = [
            (float(val) - self.mean[i]) / (self.scale[i] if self.scale[i] > 1e-8 else 1.0)
            for i, val in enumerate(features)
        ]
        logits: List[float] = []
        for c_idx in range(len(self.classes)):
            dot = sum(self.weights[c_idx][j] * x_norm[j] for j in range(len(x_norm))) + self.bias[c_idx]
            logits.append(dot)
        max_l = max(logits)
        exps = [math.exp(l - max_l) for l in logits]
        denom = sum(exps) or 1.0
        probs: Dict[ColumnRole, float] = {}
        for c_idx, cls_name in enumerate(self.classes):
            probs[cls_name] = exps[c_idx] / denom  # type: ignore[assignment]
        return probs


_CACHED_MODEL: Optional[SupervisedColumnRoleModel] = None


def _get_model() -> Optional[SupervisedColumnRoleModel]:
    global _CACHED_MODEL
    if _CACHED_MODEL is None:
        _CACHED_MODEL = SupervisedColumnRoleModel.load()
    return _CACHED_MODEL


def assign_table_column_roles(
    headers: Sequence[str],
    body_rows: Sequence[Sequence[str]],
    col_x_centers: Sequence[float],
    *,
    use_supervised: bool = True,
) -> Tuple[Dict[int, ColumnRole], Dict[int, float]]:
    """
    Assign unique medical column roles across all columns of a table using
    either the supervised column-role classifier (blended with structural invariants)
    or the deterministic baseline.
    """
    num_cols = max(len(headers), max((len(r) for r in body_rows), default=0))
    if num_cols == 0:
        return {}, {}

    model = _get_model() if use_supervised else None
    col_scores: List[Dict[ColumnRole, float]] = []

    for ci in range(num_cols):
        hdr = headers[ci] if ci < len(headers) else ""
        col_cells = [r[ci] for r in body_rows if ci < len(r)]
        xc = col_x_centers[ci] if ci < len(col_x_centers) else (ci + 0.5) / max(1, num_cols)
        feats = extract_column_features(hdr, col_cells, xc, ci, num_cols)
        det = deterministic_column_scores(feats)
        if model is not None:
            probs = model.predict_probs(feats)
            blended: Dict[ColumnRole, float] = {
                role: 0.70 * probs.get(role, 0.0) + 0.30 * det.get(role, 0.0)
                for role in ROLES
            }
            col_scores.append(blended)
        else:
            col_scores.append(det)

    # Greedy globally consistent unique role assignment (each primary role assigned at most once)
    candidates: List[Tuple[float, int, ColumnRole]] = []
    for ci, sc_map in enumerate(col_scores):
        for role, sc in sc_map.items():
            candidates.append((sc, ci, role))
    candidates.sort(key=lambda item: item[0], reverse=True)

    assigned_cols: Dict[int, ColumnRole] = {}
    used_roles: set[ColumnRole] = set()
    role_conf: Dict[int, float] = {}

    for sc, ci, role in candidates:
        if ci in assigned_cols or role in used_roles:
            continue
        if sc <= 0.05:
            continue
        assigned_cols[ci] = role
        role_conf[ci] = round(min(0.99, max(0.05, sc)), 3)
        used_roles.add(role)

    for ci in range(num_cols):
        if ci not in assigned_cols:
            assigned_cols[ci] = "unknown"
            role_conf[ci] = 0.0

    return assigned_cols, role_conf
