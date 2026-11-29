"""
Comprehensive Medical Terminology Registry for MEDRAS AI.

Provides deterministic medical concept normalization, bilingual (English / Tamil / Tanglish / Hindi)
query entity resolution, unit family metadata, and strict separation between clinically distinct
analytes (for example: Blood Urea vs Blood Urea Nitrogen [BUN], Fasting Glucose vs HbA1c,
SGOT/AST vs SGPT/ALT, Total Cholesterol vs LDL/HDL).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple


@dataclass(frozen=True)
class MedicalConcept:
    canonical_id: str
    display_name: str
    panel: str  # renal | cbc | liver | lipid | thyroid | diabetes | electrolytes | urinalysis | vitals | general
    synonyms: Tuple[str, ...]
    expected_units: Tuple[str, ...] = ()
    distinct_from: Tuple[str, ...] = ()
    tamil_label: str = ""
    tanglish_aliases: Tuple[str, ...] = ()
    disambiguation_note: str = ""


MEDICAL_CONCEPTS: Tuple[MedicalConcept, ...] = (
    # ---------------- RENAL PANEL (strictly separating Blood Urea and BUN!) ----------------
    MedicalConcept(
        canonical_id="blood_urea",
        display_name="Blood Urea",
        panel="renal",
        synonyms=(
            "blood urea",
            "serum urea",
            "urea level",
            "urea serum",
            "s. urea",
            "s urea",
            "b. urea",
            "b urea",
            "urea",
            "plasma urea",
        ),
        expected_units=("mg/dL", "mmol/L"),
        distinct_from=("bun",),
        tamil_label="இரத்த யூரியா (Blood Urea)",
        tanglish_aliases=("rattha urea", "blood urea alavu", "urea alavu"),
        disambiguation_note=(
            "Blood Urea measures whole urea in blood, whereas BUN (Blood Urea Nitrogen) "
            "measures only the nitrogen fraction (approx. Urea / 2.14). They are kept separate."
        ),
    ),
    MedicalConcept(
        canonical_id="bun",
        display_name="Blood Urea Nitrogen (BUN)",
        panel="renal",
        synonyms=(
            "blood urea nitrogen",
            "bun",
            "b.u.n",
            "b u n",
            "serum bun",
            "urea nitrogen",
        ),
        expected_units=("mg/dL", "mmol/L"),
        distinct_from=("blood_urea",),
        tamil_label="பி.யு.என் / இரத்த யூரியா நைட்ரஜன் (BUN)",
        tanglish_aliases=("bun alavu", "urea nitrogen"),
        disambiguation_note=(
            "BUN (Blood Urea Nitrogen) measures nitrogen content of urea and is reported separately from Blood Urea."
        ),
    ),
    MedicalConcept(
        canonical_id="creatinine",
        display_name="Serum Creatinine",
        panel="renal",
        synonyms=(
            "creatinine",
            "serum creatinine",
            "s. creatinine",
            "s creatinine",
            "creat",
            "sr creatinine",
            "sr. creatinine",
            "plasma creatinine",
        ),
        expected_units=("mg/dL", "umol/L"),
        distinct_from=("egfr", "urine_creatinine"),
        tamil_label="சீரம் கிரியாட்டினின் (Creatinine)",
        tanglish_aliases=("creatinine alavu", "kidney creatinine"),
    ),
    MedicalConcept(
        canonical_id="egfr",
        display_name="Estimated GFR (eGFR)",
        panel="renal",
        synonyms=("egfr", "e-gfr", "estimated gfr", "glomerular filtration rate", "gfr"),
        expected_units=("mL/min/1.73m2", "mL/min"),
        distinct_from=("creatinine",),
        tamil_label="சிறுநீரக வடிகட்டுதல் வீதம் (eGFR)",
    ),
    MedicalConcept(
        canonical_id="uric_acid",
        display_name="Uric Acid",
        panel="renal",
        synonyms=("uric acid", "serum uric acid", "s. uric acid", "urate"),
        expected_units=("mg/dL", "mmol/L"),
        tamil_label="யூரிக் அமிலம் (Uric Acid)",
    ),
    # ---------------- CBC / HEMATOLOGY ----------------
    MedicalConcept(
        canonical_id="hemoglobin",
        display_name="Hemoglobin",
        panel="cbc",
        synonyms=("hemoglobin", "haemoglobin", "hb", "hb%", "hgb"),
        expected_units=("g/dL", "g/L"),
        distinct_from=("hba1c", "hematocrit"),
        tamil_label="ஹீமோகுளோபின் (Hemoglobin)",
        tanglish_aliases=("rattham", "hb alavu", "blood count hb"),
    ),
    MedicalConcept(
        canonical_id="rbc",
        display_name="RBC Count",
        panel="cbc",
        synonyms=("rbc", "rbc count", "red blood cell", "red blood cells", "erythrocyte count", "total rbc"),
        expected_units=("million/uL", "10^6/uL", "M/uL", "cells/uL"),
        distinct_from=("wbc", "hemoglobin"),
        tamil_label="சிவப்பு இரத்த அணுக்கள் (RBC)",
    ),
    MedicalConcept(
        canonical_id="wbc",
        display_name="WBC Count",
        panel="cbc",
        synonyms=("wbc", "wbc count", "total wbc", "white blood cell", "white blood cells", "tlc", "total leucocyte count", "total leukocyte count"),
        expected_units=("cells/uL", "K/uL", "10^3/uL", "/cumm", "cells/cumm"),
        distinct_from=("rbc", "platelets"),
        tamil_label="வெள்ளை இரத்த அணுக்கள் (WBC)",
    ),
    MedicalConcept(
        canonical_id="platelets",
        display_name="Platelet Count",
        panel="cbc",
        synonyms=("platelets", "platelet count", "plt", "thrombocyte count"),
        expected_units=("K/uL", "10^3/uL", "lakhs/cumm", "cells/uL", "/uL"),
        tamil_label="பிளேட்லெட் எண்ணிக்கை (Platelets)",
    ),
    MedicalConcept(
        canonical_id="hematocrit",
        display_name="Hematocrit (PCV)",
        panel="cbc",
        synonyms=("hematocrit", "haematocrit", "hct", "pcv", "packed cell volume"),
        expected_units=("%",),
        distinct_from=("hemoglobin",),
        tamil_label="ஹெமாடோக்ரிட் / பிசிவி (PCV)",
    ),
    MedicalConcept(
        canonical_id="mcv",
        display_name="MCV",
        panel="cbc",
        synonyms=("mcv", "mean corpuscular volume"),
        expected_units=("fL",),
    ),
    MedicalConcept(
        canonical_id="mch",
        display_name="MCH",
        panel="cbc",
        synonyms=("mch", "mean corpuscular hemoglobin", "mean corpuscular haemoglobin"),
        expected_units=("pg",),
        distinct_from=("mchc",),
    ),
    MedicalConcept(
        canonical_id="mchc",
        display_name="MCHC",
        panel="cbc",
        synonyms=("mchc", "mean corpuscular hemoglobin concentration"),
        expected_units=("g/dL", "%"),
        distinct_from=("mch",),
    ),
    MedicalConcept(
        canonical_id="rdw",
        display_name="RDW",
        panel="cbc",
        synonyms=("rdw", "rdw-cv", "rdw-sd", "red cell distribution width"),
        expected_units=("%", "fL"),
    ),
    MedicalConcept(
        canonical_id="esr",
        display_name="ESR",
        panel="cbc",
        synonyms=("esr", "erythrocyte sedimentation rate"),
        expected_units=("mm/hr", "mm/1st hr"),
    ),
    # ---------------- DIABETES / GLYCEMIC ----------------
    MedicalConcept(
        canonical_id="hba1c",
        display_name="HbA1c",
        panel="diabetes",
        synonyms=("hba1c", "hb a1c", "hbalc", "hbaic", "a1c", "glycated hemoglobin", "glycated haemoglobin", "glycosylated hemoglobin"),
        expected_units=("%", "mmol/mol"),
        distinct_from=("hemoglobin", "fasting_glucose", "random_glucose", "ppbs"),
        tamil_label="மூன்று மாத சர்க்கரை அளவு (HbA1c)",
        tanglish_aliases=("3 month sugar", "hba1c alavu"),
    ),
    MedicalConcept(
        canonical_id="fasting_glucose",
        display_name="Fasting Blood Glucose",
        panel="diabetes",
        synonyms=("fasting glucose", "fasting blood glucose", "fasting blood sugar", "fbs", "blood sugar fasting", "glucose fasting"),
        expected_units=("mg/dL", "mmol/L"),
        distinct_from=("ppbs", "random_glucose", "hba1c"),
        tamil_label="வெறும் வயிற்று சர்க்கரை அளவு (Fasting Sugar)",
        tanglish_aliases=("fasting sugar", "verum vayiru sugar"),
    ),
    MedicalConcept(
        canonical_id="ppbs",
        display_name="Post-Prandial Blood Glucose (PPBS)",
        panel="diabetes",
        synonyms=("ppbs", "post prandial blood sugar", "post-prandial glucose", "postprandial glucose", "pp blood sugar", "glucose pp"),
        expected_units=("mg/dL", "mmol/L"),
        distinct_from=("fasting_glucose", "random_glucose", "hba1c"),
        tamil_label="உணவுக்குப் பிந்தைய சர்க்கரை அளவு (PPBS)",
        tanglish_aliases=("pp sugar", "saapitta piragu sugar"),
    ),
    MedicalConcept(
        canonical_id="random_glucose",
        display_name="Random Blood Glucose (RBS)",
        panel="diabetes",
        synonyms=("random blood sugar", "random glucose", "random blood glucose", "rbs", "blood glucose random"),
        expected_units=("mg/dL", "mmol/L"),
        distinct_from=("fasting_glucose", "ppbs", "hba1c"),
        tamil_label="சீரற்ற இரத்த சர்க்கரை (RBS)",
        tanglish_aliases=("random sugar",),
    ),
    MedicalConcept(
        canonical_id="glucose",
        display_name="Blood Glucose",
        panel="diabetes",
        synonyms=("blood glucose", "glucose", "blood sugar"),
        expected_units=("mg/dL", "mmol/L"),
        distinct_from=("hba1c",),
        tamil_label="இரத்த சர்க்கரை (Blood Glucose)",
        tanglish_aliases=("sugar level", "rattha sarkarai", "blood sugar"),
    ),
    # ---------------- LIVER FUNCTION (LFT) ----------------
    MedicalConcept(
        canonical_id="bilirubin_total",
        display_name="Total Bilirubin",
        panel="liver",
        synonyms=("total bilirubin", "bilirubin total", "t. bilirubin", "serum bilirubin total", "bilirubin"),
        expected_units=("mg/dL", "umol/L"),
        distinct_from=("bilirubin_direct", "bilirubin_indirect"),
        tamil_label="மொத்த பிலிருபின் (Total Bilirubin)",
    ),
    MedicalConcept(
        canonical_id="bilirubin_direct",
        display_name="Direct Bilirubin",
        panel="liver",
        synonyms=("direct bilirubin", "bilirubin direct", "conjugated bilirubin"),
        expected_units=("mg/dL",),
        distinct_from=("bilirubin_total", "bilirubin_indirect"),
    ),
    MedicalConcept(
        canonical_id="bilirubin_indirect",
        display_name="Indirect Bilirubin",
        panel="liver",
        synonyms=("indirect bilirubin", "bilirubin indirect", "unconjugated bilirubin"),
        expected_units=("mg/dL",),
        distinct_from=("bilirubin_total", "bilirubin_direct"),
    ),
    MedicalConcept(
        canonical_id="ast_sgot",
        display_name="AST (SGOT)",
        panel="liver",
        synonyms=("sgot", "ast", "ast (sgot)", "sgot (ast)", "aspartate aminotransferase"),
        expected_units=("U/L", "IU/L"),
        distinct_from=("alt_sgpt",),
        tamil_label="AST / SGOT கல்லீரல் நொதி",
    ),
    MedicalConcept(
        canonical_id="alt_sgpt",
        display_name="ALT (SGPT)",
        panel="liver",
        synonyms=("sgpt", "alt", "alt (sgpt)", "sgpt (alt)", "alanine aminotransferase"),
        expected_units=("U/L", "IU/L"),
        distinct_from=("ast_sgot",),
        tamil_label="ALT / SGPT கல்லீரல் நொதி",
    ),
    MedicalConcept(
        canonical_id="alp",
        display_name="Alkaline Phosphatase (ALP)",
        panel="liver",
        synonyms=("alp", "alkaline phosphatase", "alk phos", "alk. phosphatase"),
        expected_units=("U/L", "IU/L"),
    ),
    MedicalConcept(
        canonical_id="ggt",
        display_name="GGT",
        panel="liver",
        synonyms=("ggt", "gamma gt", "gamma-glutamyl transferase"),
        expected_units=("U/L", "IU/L"),
    ),
    MedicalConcept(
        canonical_id="albumin",
        display_name="Serum Albumin",
        panel="liver",
        synonyms=("albumin", "serum albumin", "s. albumin"),
        expected_units=("g/dL", "g/L"),
        distinct_from=("urine_albumin", "total_protein"),
    ),
    MedicalConcept(
        canonical_id="total_protein",
        display_name="Total Protein",
        panel="liver",
        synonyms=("total protein", "serum total protein", "total serum protein"),
        expected_units=("g/dL",),
        distinct_from=("albumin",),
    ),
    # ---------------- LIPID PROFILE ----------------
    MedicalConcept(
        canonical_id="total_cholesterol",
        display_name="Total Cholesterol",
        panel="lipid",
        synonyms=("total cholesterol", "cholesterol total", "serum cholesterol", "cholesterol"),
        expected_units=("mg/dL", "mmol/L"),
        distinct_from=("ldl_cholesterol", "hdl_cholesterol", "triglycerides"),
        tamil_label="மொத்த கொலஸ்ட்ரால் (Total Cholesterol)",
    ),
    MedicalConcept(
        canonical_id="ldl_cholesterol",
        display_name="LDL Cholesterol",
        panel="lipid",
        synonyms=("ldl", "ldl cholesterol", "ldl-c", "low density lipoprotein"),
        expected_units=("mg/dL", "mmol/L"),
        distinct_from=("hdl_cholesterol", "total_cholesterol"),
    ),
    MedicalConcept(
        canonical_id="hdl_cholesterol",
        display_name="HDL Cholesterol",
        panel="lipid",
        synonyms=("hdl", "hdl cholesterol", "hdl-c", "high density lipoprotein"),
        expected_units=("mg/dL", "mmol/L"),
        distinct_from=("ldl_cholesterol", "total_cholesterol"),
    ),
    MedicalConcept(
        canonical_id="triglycerides",
        display_name="Triglycerides",
        panel="lipid",
        synonyms=("triglycerides", "triglyceride", "tg", "tgl", "serum triglycerides"),
        expected_units=("mg/dL", "mmol/L"),
    ),
    MedicalConcept(
        canonical_id="vldl_cholesterol",
        display_name="VLDL Cholesterol",
        panel="lipid",
        synonyms=("vldl", "vldl cholesterol", "vldl-c"),
        expected_units=("mg/dL",),
    ),
    # ---------------- THYROID ----------------
    MedicalConcept(
        canonical_id="tsh",
        display_name="TSH",
        panel="thyroid",
        synonyms=("tsh", "thyroid stimulating hormone", "s. tsh", "serum tsh", "ultrasensitive tsh"),
        expected_units=("mIU/L", "uIU/mL", "mU/L"),
        distinct_from=("t3", "t4", "free_t3", "free_t4"),
        tamil_label="தைராய்டு ஹார்மோன் (TSH)",
    ),
    MedicalConcept(
        canonical_id="free_t3",
        display_name="Free T3 (FT3)",
        panel="thyroid",
        synonyms=("free t3", "ft3", "f-t3"),
        expected_units=("pg/mL", "pmol/L"),
        distinct_from=("t3",),
    ),
    MedicalConcept(
        canonical_id="free_t4",
        display_name="Free T4 (FT4)",
        panel="thyroid",
        synonyms=("free t4", "ft4", "f-t4"),
        expected_units=("ng/dL", "pmol/L"),
        distinct_from=("t4",),
    ),
    MedicalConcept(
        canonical_id="t3",
        display_name="Total T3",
        panel="thyroid",
        synonyms=("t3", "total t3", "triiodothyronine"),
        expected_units=("ng/dL", "ng/mL", "nmol/L"),
        distinct_from=("free_t3",),
    ),
    MedicalConcept(
        canonical_id="t4",
        display_name="Total T4",
        panel="thyroid",
        synonyms=("t4", "total t4", "thyroxine"),
        expected_units=("ug/dL", "nmol/L"),
        distinct_from=("free_t4",),
    ),
    # ---------------- ELECTROLYTES ----------------
    MedicalConcept(
        canonical_id="sodium",
        display_name="Sodium (Na+)",
        panel="electrolytes",
        synonyms=("sodium", "serum sodium", "s. sodium", "na", "na+"),
        expected_units=("mEq/L", "mmol/L"),
        tamil_label="சோடியம் (Sodium)",
    ),
    MedicalConcept(
        canonical_id="potassium",
        display_name="Potassium (K+)",
        panel="electrolytes",
        synonyms=("potassium", "serum potassium", "s. potassium", "k+", "serum k"),
        expected_units=("mEq/L", "mmol/L"),
        tamil_label="பொட்டாசியம் (Potassium)",
    ),
    MedicalConcept(
        canonical_id="chloride",
        display_name="Chloride (Cl-)",
        panel="electrolytes",
        synonyms=("chloride", "serum chloride", "s. chloride", "cl-"),
        expected_units=("mEq/L", "mmol/L"),
    ),
    MedicalConcept(
        canonical_id="calcium",
        display_name="Calcium",
        panel="electrolytes",
        synonyms=("calcium", "serum calcium", "s. calcium", "total calcium"),
        expected_units=("mg/dL", "mmol/L"),
    ),
    # ---------------- URINALYSIS ----------------
    MedicalConcept(
        canonical_id="urine_albumin",
        display_name="Urine Albumin / Protein",
        panel="urinalysis",
        synonyms=("urine albumin", "urine protein", "microalbumin", "urine microalbumin"),
        expected_units=("mg/dL", "mg/L", "mg/g"),
        distinct_from=("albumin",),
    ),
    MedicalConcept(
        canonical_id="urine_sugar",
        display_name="Urine Sugar / Glucose",
        panel="urinalysis",
        synonyms=("urine sugar", "urine glucose"),
        distinct_from=("glucose", "fasting_glucose"),
    ),
    MedicalConcept(
        canonical_id="urine_pus_cells",
        display_name="Urine Pus Cells",
        panel="urinalysis",
        synonyms=("pus cells", "urine pus cells"),
        expected_units=("/hpf", "cells/hpf"),
    ),
    MedicalConcept(
        canonical_id="urine_ph",
        display_name="Urine pH",
        panel="urinalysis",
        synonyms=("urine ph", "ph"),
    ),
    MedicalConcept(
        canonical_id="specific_gravity",
        display_name="Urine Specific Gravity",
        panel="urinalysis",
        synonyms=("specific gravity", "urine specific gravity"),
    ),
)


CONCEPT_BY_ID: Dict[str, MedicalConcept] = {c.canonical_id: c for c in MEDICAL_CONCEPTS}

# Build exact lookup index sorted longest-first for deterministic matching
_SYNONYM_ENTRIES: List[Tuple[str, MedicalConcept]] = []
for _concept in MEDICAL_CONCEPTS:
    for _syn in _concept.synonyms:
        _SYNONYM_ENTRIES.append((_syn.lower(), _concept))
    for _t_syn in _concept.tanglish_aliases:
        _SYNONYM_ENTRIES.append((_t_syn.lower(), _concept))
_SYNONYM_ENTRIES.sort(key=lambda pair: len(pair[0]), reverse=True)


# Compatibility alias dictionary used by existing modules (strictly keeping blood_urea != bun)
CANONICAL_SYNONYM_MAP: Dict[str, str] = {
    syn: concept.canonical_id
    for syn, concept in _SYNONYM_ENTRIES
}


PANEL_CONCEPTS: Dict[str, Tuple[str, ...]] = {}
for _c in MEDICAL_CONCEPTS:
    PANEL_CONCEPTS.setdefault(_c.panel, ())
    PANEL_CONCEPTS[_c.panel] = PANEL_CONCEPTS[_c.panel] + (_c.canonical_id,)


PANEL_ALIASES: Dict[str, str] = {
    "renal function": "renal",
    "rft": "renal",
    "kft": "renal",
    "kidney": "renal",
    "liver function": "liver",
    "lft": "liver",
    "lipid profile": "lipid",
    "cbc": "cbc",
    "complete blood count": "cbc",
    "thyroid": "thyroid",
    "diabetes": "diabetes",
    "electrolytes": "electrolytes",
    "urinalysis": "urinalysis",
    "urine routine": "urinalysis",
}


def slugify_metric(name: str) -> str:
    """Create a deterministic normalized identifier for arbitrary/unknown lab analytes."""
    cleaned = re.sub(r"[^a-z0-9]+", "_", (name or "").strip().lower()).strip("_")
    return cleaned or "unknown_metric"


def canonicalize_metric(raw_name: str) -> Tuple[str, Optional[MedicalConcept]]:
    """
    Resolve a raw test/metric label to a canonical ID + MedicalConcept if known,
    or a clean slugified identifier for valid but previously unseen lab analytes.
    """
    normalized = re.sub(r"\s+", " ", (raw_name or "").strip().lower())
    # Remove trailing punctuation / qualifiers like ":" or "(Serum)" only after checking exact match
    if normalized in CANONICAL_SYNONYM_MAP:
        cid = CANONICAL_SYNONYM_MAP[normalized]
        return cid, CONCEPT_BY_ID[cid]

    stripped = re.sub(r"\([^)]*\)", "", normalized).strip(" :-–|")
    if stripped in CANONICAL_SYNONYM_MAP:
        cid = CANONICAL_SYNONYM_MAP[stripped]
        return cid, CONCEPT_BY_ID[cid]

    # Word-boundary scan (longest synonym first)
    for syn, concept in _SYNONYM_ENTRIES:
        if len(syn) <= 2 and normalized != syn:
            continue
        pattern = rf"(?<![a-z0-9]){re.escape(syn)}(?![a-z0-9])"
        if re.search(pattern, normalized):
            return concept.canonical_id, concept

    return slugify_metric(stripped or normalized), None


def resolve_query_entities(question: str) -> Dict[str, Any]:
    """
    Detect medical tests/panels/terms in a natural-language question (English, Tamil, Tanglish).

    Returns:
      {
        "matched_concepts": [MedicalConcept, ...],
        "canonical_ids": [...],
        "panel": Optional[str],
        "unknown_test_phrase": Optional[str],
        "ambiguous_pairs": [(id_a, id_b, note), ...],
        "is_clear_medical_query": bool,
      }
    """
    text = (question or "").strip()
    lower = re.sub(r"\s+", " ", text.lower())

    matched: List[MedicalConcept] = []
    seen_ids: set[str] = set()
    occupied_spans: List[Tuple[int, int]] = []

    for syn, concept in _SYNONYM_ENTRIES:
        # Short 2-letter tokens (hb, na, t3, t4, tg) must match exact word boundaries
        pat = rf"(?<![a-z0-9]){re.escape(syn)}(?![a-z0-9])"
        for m in re.finditer(pat, lower):
            s, e = m.span()
            if any(not (e <= os_ or s >= oe) for os_, oe in occupied_spans):
                continue
            occupied_spans.append((s, e))
            if concept.canonical_id not in seen_ids:
                seen_ids.add(concept.canonical_id)
                matched.append(concept)

    panel_match: Optional[str] = None
    for alias, panel_name in sorted(PANEL_ALIASES.items(), key=lambda kv: len(kv[0]), reverse=True):
        if re.search(rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])", lower):
            panel_match = panel_name
            break

    # Extract arbitrary requested test name when not in the registry, e.g.
    # "What is my Vitamin D level?" or "Check my Ferritin report" or "What is my D-dimer?"
    unknown_phrase: Optional[str] = None
    if not matched:
        q_patterns = (
            r"(?:what\s+is|what's|show|check|tell\s+me|find|get|my|latest|current)\s+(?:my\s+)?(?P<term>[a-zA-Z0-9\-\s]{2,40}?)(?:\s+(?:level|value|count|result|report|reading|range|status|alavu|enna)|\?|$)",
            r"(?P<term>[a-zA-Z][a-zA-Z0-9\-\s]{2,35}?)\s+(?:level|value|count|result|reading|range|alavu|enna)\b",
        )
        stop_words = {
            "what", "is", "my", "the", "latest", "current", "report", "record", "records",
            "document", "documents", "lab", "test", "tests", "value", "values", "level",
            "levels", "result", "results", "health", "summary", "this", "that", "how",
            "medicine", "medication", "medications", "bill", "follow", "followup",
        }
        for pat in q_patterns:
            m = re.search(pat, text, re.I)
            if m:
                candidate = re.sub(r"\s+", " ", m.group("term")).strip(" ?.,:-")
                words = [w for w in candidate.lower().split() if w not in stop_words]
                if words:
                    unknown_phrase = " ".join(words)
                    break

    # Check if user asked a potentially ambiguous bare phrase ("urea nitrogen" matched BUN,
    # while "urea" matches blood_urea cleanly; keep metadata ready if both exist in records)
    ambiguous_notes: List[Tuple[str, str, str]] = []
    if len(matched) == 1 and matched[0].distinct_from:
        c = matched[0]
        if c.disambiguation_note:
            for other in c.distinct_from:
                ambiguous_notes.append((c.canonical_id, other, c.disambiguation_note))

    # Any clinical keyword or medical question phrasing makes it a clear medical query
    clinical_cues = (
        "level", "value", "result", "report", "lab", "test", "count", "range",
        "urea", "glucose", "sugar", "blood", "kidney", "liver", "thyroid", "hb",
        "medication", "medicine", "tablet", "prescription", "dose", "dosage",
        "appointment", "follow", "discharge", "bill", "alavu", "enna", "rattham",
        "இரத்த", "சர்க்கரை", "அளவு", "மருந்து", "அறிக்கை", "பரிசோதனை",
    )
    has_cue = any(cue in lower for cue in clinical_cues)
    is_clear = bool(matched or panel_match or unknown_phrase or has_cue)

    return {
        "matched_concepts": matched,
        "canonical_ids": [c.canonical_id for c in matched],
        "panel": panel_match,
        "unknown_test_phrase": unknown_phrase,
        "unknown_canonical_slug": slugify_metric(unknown_phrase) if unknown_phrase else None,
        "ambiguous_notes": ambiguous_notes,
        "is_clear_medical_query": is_clear,
    }


def terminology_catalog_rows() -> List[Dict[str, Any]]:
    """Return serializable rows to seed the `medical_terminology` SQL table."""
    return [
        {
            "canonical_id": c.canonical_id,
            "display_name": c.display_name,
            "panel": c.panel,
            "synonyms": list(c.synonyms),
            "expected_units": list(c.expected_units),
            "distinct_from": list(c.distinct_from),
            "tamil_label": c.tamil_label,
            "tanglish_aliases": list(c.tanglish_aliases),
        }
        for c in MEDICAL_CONCEPTS
    ]
