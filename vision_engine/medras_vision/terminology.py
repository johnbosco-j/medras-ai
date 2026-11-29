"""Medical analyte canonicalization preserving clinical distinctions (e.g. Blood Urea vs BUN)."""
from __future__ import annotations

import re
from typing import Dict, Optional, Tuple

# Explicit clinical synonym map. Unknown analytes are preserved via slugify_metric(), never discarded!
ANALYTE_SYNONYMS: Dict[str, str] = {
    # Renal — strictly separating Blood Urea from Blood Urea Nitrogen (BUN)
    "blood urea": "blood_urea",
    "serum urea": "blood_urea",
    "urea level": "blood_urea",
    "urea serum": "blood_urea",
    "s. urea": "blood_urea",
    "s urea": "blood_urea",
    "b. urea": "blood_urea",
    "urea": "blood_urea",
    "plasma urea": "blood_urea",
    "blood urea nitrogen": "bun",
    "blood urea nitrogen (bun)": "bun",
    "bun": "bun",
    "b.u.n": "bun",
    "serum bun": "bun",
    "urea nitrogen": "bun",
    "creatinine": "creatinine",
    "serum creatinine": "creatinine",
    "s. creatinine": "creatinine",
    "sr creatinine": "creatinine",
    "sr. creatinine": "creatinine",
    "egfr": "egfr",
    "estimated gfr": "egfr",
    "uric acid": "uric_acid",
    "serum uric acid": "uric_acid",
    # CBC / Hematology
    "hemoglobin": "hemoglobin",
    "haemoglobin": "hemoglobin",
    "hb": "hemoglobin",
    "hb%": "hemoglobin",
    "hgb": "hemoglobin",
    "platelet count": "platelets",
    "platelets": "platelets",
    "plt": "platelets",
    "thrombocyte count": "platelets",
    "wbc": "wbc",
    "wbc count": "wbc",
    "total wbc": "wbc",
    "total leucocyte count": "wbc",
    "total leukocyte count": "wbc",
    "rbc": "rbc",
    "rbc count": "rbc",
    "hematocrit": "hematocrit",
    "haematocrit": "hematocrit",
    "pcv": "hematocrit",
    "mcv": "mcv",
    "mch": "mch",
    "mchc": "mchc",
    "esr": "esr",
    # Glycemic / Diabetes
    "glycated hemoglobin": "hba1c",
    "glycated haemoglobin": "hba1c",
    "glycated hemoglobin (hba1c)": "hba1c",
    "glycated hemoglobin (hbalc)": "hba1c",
    "glycated haemoglobin (hba1c)": "hba1c",
    "glycosylated hemoglobin": "hba1c",
    "hba1c": "hba1c",
    "hbalc": "hba1c",
    "hb a1c": "hba1c",
    "a1c": "hba1c",
    "fasting blood glucose": "fasting_glucose",
    "fasting glucose": "fasting_glucose",
    "fasting blood sugar": "fasting_glucose",
    "fbs": "fasting_glucose",
    "post prandial blood sugar": "ppbs",
    "ppbs": "ppbs",
    "random blood sugar": "random_glucose",
    "rbs": "random_glucose",
    "glucose": "glucose",
    "blood glucose": "glucose",
    "blood sugar": "glucose",
    # Electrolytes
    "sodium": "sodium",
    "serum sodium": "sodium",
    "na+": "sodium",
    "potassium": "potassium",
    "serum potassium": "potassium",
    "k+": "potassium",
    "chloride": "chloride",
    # Liver
    "total bilirubin": "bilirubin_total",
    "direct bilirubin": "bilirubin_direct",
    "indirect bilirubin": "bilirubin_indirect",
    "ast": "ast_sgot",
    "sgot": "ast_sgot",
    "ast (sgot)": "ast_sgot",
    "alt": "alt_sgpt",
    "sgpt": "alt_sgpt",
    "alt (sgpt)": "alt_sgpt",
    "alp": "alp",
    "alkaline phosphatase": "alp",
    # Lipids / Thyroid / Inflammation / Vitamins
    "total cholesterol": "total_cholesterol",
    "cholesterol": "total_cholesterol",
    "triglycerides": "triglycerides",
    "hdl cholesterol": "hdl_cholesterol",
    "hdl": "hdl_cholesterol",
    "ldl cholesterol": "ldl_cholesterol",
    "ldl": "ldl_cholesterol",
    "tsh": "tsh",
    "serum tsh": "tsh",
    "hs-crp": "hs_crp",
    "crp": "crp",
    "vitamin d": "vitamin_d",
    "25-oh vitamin d": "vitamin_d",
    "vitamin b12": "vitamin_b12",
    "ferritin": "ferritin",
    "serum ferritin": "ferritin",
    "urine albumin": "urine_albumin",
    "lipase": "lipase",
}


def slugify_metric(raw_label: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "_", (raw_label or "").strip().lower()).strip("_")
    return cleaned[:96] or "unknown_analyte"


def canonicalize_analyte(raw_label: str) -> Tuple[str, bool]:
    """
    Map an extracted analyte label to its canonical identifier.
    Returns (canonical_id, is_known_concept).
    Strictly preserves Blood Urea != BUN and never drops unknown analytes.
    """
    norm = re.sub(r"\s+", " ", (raw_label or "").strip().lower())
    # Remove trailing footnotes like * or (1)
    norm_clean = re.sub(r"\s*[\*†#]+$", "", norm).strip()

    if norm_clean in ANALYTE_SYNONYMS:
        return ANALYTE_SYNONYMS[norm_clean], True

    # Check parenthetical hints e.g. "Glycated Hemoglobin (HbA1c)" or "Blood Urea Nitrogen (BUN)"
    if "blood urea nitrogen" in norm_clean or re.search(r"\bbun\b", norm_clean):
        return "bun", True
    if "blood urea" in norm_clean:
        return "blood_urea", True
    if "hba1c" in norm_clean or "glycated" in norm_clean:
        return "hba1c", True

    # Ordered longest-match phrase check (while preventing "blood urea" matching "bun")
    for key in sorted(ANALYTE_SYNONYMS.keys(), key=len, reverse=True):
        if len(key) <= 3:
            if re.search(rf"\b{re.escape(key)}\b", norm_clean):
                return ANALYTE_SYNONYMS[key], True
        elif key in norm_clean:
            return ANALYTE_SYNONYMS[key], True

    return slugify_metric(raw_label), False
