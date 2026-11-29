"""
Train and evaluate the compact supervised column-role classifier on synthetic
medical table layouts strictly disjoint from the independent evaluation corpus.
Exports lightweight JSON weights into medras_vision/models/column_role_model.json.
"""
from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Dict, List, Tuple

from medras_vision.cell_classifier import (
    FEATURE_NAMES,
    MODEL_PATH,
    ROLES,
    deterministic_column_scores,
    extract_column_features,
)
from medras_vision.schema import ColumnRole

# Disjoint training templates & vocabulary (separate from assurance/vision_fixtures.py)
_ANALYTE_SAMPLES = [
    "Total Bilirubin", "Direct Bilirubin", "AST (SGOT)", "ALT (SGPT)",
    "Alkaline Phosphatase", "Serum Albumin", "LDL Cholesterol", "HDL Cholesterol",
    "Triglycerides", "Serum TSH", "Free T4", "Vitamin B12",
    "25-OH Vitamin D", "Serum Ferritin", "Glycosylated Hemoglobin", "Packed Cell Volume",
    "Mean Corpuscular Volume", "Uric Acid", "Serum Calcium", "Serum Phosphorus",
]
_UNIT_SAMPLES = ["mg/dL", "U/L", "g/dL", "mIU/L", "ng/mL", "pg/mL", "fL", "%", "mmol/L", "IU/L"]
_RANGE_SAMPLES = ["0.2 - 1.2", "10 - 40", "3.5 - 5.2", "0.4 - 4.2", "30 - 100", "150 - 450", "< 200", ">= 40"]
_FLAG_SAMPLES = ["N", "H", "L", "Normal", "High", "Low", "Abnormal"]
_METHOD_SAMPLES = ["Hexokinase", "CLIA", "Photometric", "ISE Direct", "HPLC", "Enzymatic"]
_COMMENT_SAMPLES = ["Fasting sample", "Verified", "Repeat checked", "Serum clear", "-"]

_HEADER_SYNONYMS: Dict[ColumnRole, Tuple[str, ...]] = {
    "analyte": ("Parameter", "Bio-marker", "Assay Name", "Lab Finding", "Test Parameter", ""),
    "result": ("Reading", "Lab Value", "Observed", "Measured Reading", "Value", ""),
    "unit": ("UOM", "Units", "Measure Unit", "Unit", ""),
    "reference_range": ("Normal Limits", "Decision Limit", "Biological Ref", "Expected Range", ""),
    "flag": ("Abnormality", "Alert", "H/L", "Status", ""),
    "methodology": ("Method", "Technique", "Assay Method", "Instrument"),
    "comments": ("Remarks", "Notes", "Specimen Note", "Comment"),
}


def generate_disjoint_synthetic_columns(
    seed: int, n_tables: int
) -> Tuple[List[List[float]], List[str]]:
    rng = random.Random(seed)
    X: List[List[float]] = []
    y: List[str] = []

    base_roles: List[ColumnRole] = ["analyte", "result", "unit", "reference_range", "flag"]
    for _ in range(n_tables):
        roles = list(base_roles)
        if rng.random() < 0.35:
            roles.append("methodology")
        if rng.random() < 0.25:
            roles.append("comments")
        rng.shuffle(roles)

        n_rows = rng.randint(3, 8)
        num_cols = len(roles)
        for ci, role in enumerate(roles):
            hdr = rng.choice(_HEADER_SYNONYMS[role])
            cells: List[str] = []
            for _r in range(n_rows):
                if role == "analyte":
                    cells.append(rng.choice(_ANALYTE_SAMPLES))
                elif role == "result":
                    mode = rng.random()
                    if mode < 0.72:
                        cells.append(f"{rng.uniform(0.4, 250.0):.2f}")
                    elif mode < 0.86:
                        cells.append(f"{rng.uniform(1.1, 9.9):.2f}E{rng.choice([1, 2, 5])}")
                    elif mode < 0.94:
                        cells.append(f"< {rng.uniform(0.5, 5.0):.1f}")
                    else:
                        cells.append(rng.choice(["Positive", "Negative", "PENDING"]))
                elif role == "unit":
                    cells.append(rng.choice(_UNIT_SAMPLES))
                elif role == "reference_range":
                    cells.append(rng.choice(_RANGE_SAMPLES))
                elif role == "flag":
                    cells.append(rng.choice(_FLAG_SAMPLES))
                elif role == "methodology":
                    cells.append(rng.choice(_METHOD_SAMPLES))
                else:
                    cells.append(rng.choice(_COMMENT_SAMPLES))

            xc = (ci + 0.5) / num_cols + rng.uniform(-0.03, 0.03)
            feats = extract_column_features(hdr, cells, xc, ci, num_cols)
            X.append(feats)
            y.append(role)
    return X, y


def train_and_export(out_path: Path = MODEL_PATH) -> Dict[str, float]:
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler

    X_train, y_train = generate_disjoint_synthetic_columns(seed=202611, n_tables=450)
    X_val, y_val = generate_disjoint_synthetic_columns(seed=998877, n_tables=150)

    scaler = StandardScaler()
    X_tr_s = scaler.fit_transform(X_train)
    X_va_s = scaler.transform(X_val)

    clf = LogisticRegression(max_iter=1000, C=1.5, random_state=42)
    clf.fit(X_tr_s, y_train)

    val_preds = clf.predict(X_va_s)
    sup_acc = sum(1 for p, t in zip(val_preds, y_val) if p == t) / len(y_val)

    det_correct = 0
    for feats, truth in zip(X_val, y_val):
        sc = deterministic_column_scores(feats)
        best_role = max(sc.items(), key=lambda kv: kv[1])[0]
        if best_role == truth:
            det_correct += 1
    det_acc = det_correct / len(y_val)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "model_type": "multinomial_logistic_regression",
        "feature_names": list(FEATURE_NAMES),
        "classes": [str(c) for c in clf.classes_],
        "weights": [[round(float(w), 6) for w in row] for row in clf.coef_],
        "bias": [round(float(b), 6) for b in clf.intercept_],
        "mean": [round(float(m), 6) for m in scaler.mean_],
        "scale": [round(float(s), 6) for s in scaler.scale_],
        "train_tables": 450,
        "val_tables": 150,
        "val_accuracy_supervised": round(sup_acc, 4),
        "val_accuracy_deterministic_baseline": round(det_acc, 4),
    }
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return {
        "val_accuracy_supervised": round(sup_acc, 4),
        "val_accuracy_deterministic_baseline": round(det_acc, 4),
    }


if __name__ == "__main__":
    res = train_and_export()
    print(json.dumps(res, indent=2))
