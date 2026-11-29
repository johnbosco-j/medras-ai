"""
Independent synthetic medical test fixture generator and ground-truth dataset
for verifying MEDRAS Document Intelligence 2.0 extraction, OCR preprocessing,
multi-page/mixed PDFs, terminology separation (Blood Urea vs BUN), unknown analytes,
and hybrid retrieval accuracy.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List

from app.services.document import fixture_pdf
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont


@dataclass
class FixtureBundle:
    files: Dict[str, Path]
    ground_truth: Dict[str, Dict[str, Any]]
    ground_truth_json_path: Path


def _draw_bordered_table_pdf(
    page: fixture_pdf.FixturePage,
    x0: float,
    y0: float,
    col_widths: List[float],
    row_height: float,
    rows: List[List[str]],
    font_size: float = 9.5,
) -> None:
    """Draw an explicit grid table with ReportLab so pdfplumber extracts exact rows and cells."""
    y = y0
    for r_idx, row in enumerate(rows):
        x = x0
        for c_idx, cell_text in enumerate(row):
            w = col_widths[c_idx]
            rect = fixture_pdf.Rect(x, y, x + w, y + row_height)
            fill = (0.93, 0.94, 0.96) if r_idx == 0 else None
            page.draw_rect(rect, color=(0.25, 0.28, 0.35), width=0.8, fill=fill)
            page.insert_text((x + 6, y + row_height * 0.65), cell_text, fontsize=font_size, color=(0.08, 0.1, 0.14))
            x += w
        y += row_height


def _load_pil_font(size: int) -> ImageFont.ImageFont:
    for candidate in (
        "/System/Library/Fonts/Helvetica.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ):
        if Path(candidate).exists():
            try:
                return ImageFont.truetype(candidate, size=size)
            except Exception:
                pass
    return ImageFont.load_default()


def _render_lab_image(lines: List[str], width: int = 1200, height: int = 900) -> Image.Image:
    img = Image.new("RGB", (width, height), color=(250, 250, 248))
    draw = ImageDraw.Draw(img)
    font_hdr = _load_pil_font(30)
    font_body = _load_pil_font(24)

    draw.rectangle([30, 25, width - 30, 82], fill=(232, 236, 245), outline=(40, 50, 70), width=2)
    draw.text((48, 38), lines[0], fill=(20, 24, 34), font=font_hdr)

    y = 115
    for line in lines[1:]:
        draw.text((52, y), line, fill=(22, 26, 36), font=font_body)
        y += 52
    return img


def generate_overhaul_fixtures(out_dir: Path) -> FixtureBundle:
    out_dir.mkdir(parents=True, exist_ok=True)
    files: Dict[str, Path] = {}
    gt: Dict[str, Dict[str, Any]] = {}

    # 1. Apollo-style Renal + Electrolytes multi-page digital PDF (separating Blood Urea AND BUN!)
    f1 = out_dir / "01_renal_panel_urea_and_bun.pdf"
    doc1 = fixture_pdf.FixtureDocument()
    p1 = doc1.new_page(width=595, height=842)
    p1.insert_text((42, 46), "SYNTHETIC LAB REPORT - CHENNAI METROPOLITAN DIAGNOSTICS", fontsize=13, color=(0.1, 0.12, 0.16))
    p1.insert_text((42, 68), "Report Date: 12 Nov 2026 | Sample: Serum | Department of Biochemistry", fontsize=10, color=(0.2, 0.25, 0.3))
    _draw_bordered_table_pdf(
        p1,
        x0=42,
        y0=96,
        col_widths=[170, 90, 90, 155],
        row_height=28,
        rows=[
            ["Test Name", "Result", "Unit", "Reference Range"],
            ["Blood Urea", "38", "mg/dL", "15 - 40"],
            ["Blood Urea Nitrogen (BUN)", "17.8", "mg/dL", "7.0 - 20.0"],
            ["Serum Creatinine", "1.18", "mg/dL", "0.7 - 1.3"],
            ["Estimated GFR", "72", "mL/min/1.73m2", ">= 60"],
            ["Uric Acid", "6.2", "mg/dL", "3.5 - 7.2"],
            ["Sodium", "139", "mEq/L", "136 - 145"],
            ["Potassium", "4.4", "mEq/L", "3.5 - 5.1"],
        ],
    )
    p2 = doc1.new_page(width=595, height=842)
    p2.insert_text((42, 52), "CHENNAI METROPOLITAN DIAGNOSTICS - CARDIAC / INFLAMMATORY", fontsize=12)
    p2.insert_text((42, 74), "Report Date: 12 Nov 2026", fontsize=10)
    p2.insert_text((42, 110), "hs-CRP: < 1.2 mg/L (Ref: 0.0 - 3.0)", fontsize=11)
    p2.insert_text((42, 136), "Fasting Blood Glucose: 118 mg/dL (Ref: 70 - 100)", fontsize=11)
    doc1.save(str(f1))
    doc1.close()
    files["renal_urea_and_bun_pdf"] = f1
    gt["renal_urea_and_bun_pdf"] = {
        "document_date": "2026-11-12",
        "page_count": 2,
        "expected_observations": [
            {"canonical": "blood_urea", "value_numeric": 38.0, "unit": "mg/dL", "page": 1, "date": "2026-11-12"},
            {"canonical": "bun", "value_numeric": 17.8, "unit": "mg/dL", "page": 1, "date": "2026-11-12"},
            {"canonical": "creatinine", "value_numeric": 1.18, "unit": "mg/dL", "page": 1, "date": "2026-11-12"},
            {"canonical": "egfr", "value_numeric": 72.0, "unit": "mL/min/1.73m2", "page": 1, "date": "2026-11-12"},
            {"canonical": "uric_acid", "value_numeric": 6.2, "unit": "mg/dL", "page": 1, "date": "2026-11-12"},
            {"canonical": "sodium", "value_numeric": 139.0, "unit": "mEq/L", "page": 1, "date": "2026-11-12"},
            {"canonical": "potassium", "value_numeric": 4.4, "unit": "mEq/L", "page": 1, "date": "2026-11-12"},
            {"canonical": "hs_crp", "value_numeric": 1.2, "operator": "<", "unit": "mg/L", "page": 2, "date": "2026-11-12"},
            {"canonical": "fasting_glucose", "value_numeric": 118.0, "unit": "mg/dL", "page": 2, "date": "2026-11-12"},
        ],
    }

    # 2. Multi-page (3 pages) MIXED PDF: Page 1 CBC text, Page 2 embedded scanned image w/ Blood Urea (46 mg/dL), Page 3 pending marker
    f2 = out_dir / "02_multipage_mixed_blood_urea_needs_review.pdf"
    p2_img = _render_lab_image(
        [
            "SOUTH ZONE HOSPITAL BIOCHEMISTRY SCAN (PAGE 2)",
            "Report Date: 25 Nov 2026",
            "Blood Urea: 46 mg/dL (Ref: 15 - 40)",
            "AST (SGOT): 34 U/L (Ref: 10 - 40)",
            "ALT (SGPT): 29 U/L (Ref: 10 - 45)",
        ]
    )
    p2_img_path = out_dir / "_tmp_p2_scan.png"
    p2_img.save(str(p2_img_path))

    doc2 = fixture_pdf.FixtureDocument()
    pg1 = doc2.new_page(width=595, height=842)
    pg1.insert_text((42, 50), "SOUTH ZONE HOSPITAL COMPLETE BLOOD COUNT REPORT", fontsize=13)
    pg1.insert_text((42, 74), "Report Date: 25 Nov 2026", fontsize=10)
    pg1.insert_text((42, 110), "Hemoglobin: 12.1 g/dL (Ref: 12.0 - 15.5)", fontsize=11)
    pg1.insert_text((42, 134), "WBC Count: 7400 cells/uL (Ref: 4000 - 11000)", fontsize=11)
    pg1.insert_text((42, 158), "Platelet Count: 245 K/uL (Ref: 150 - 450)", fontsize=11)

    pg2 = doc2.new_page(width=595, height=842)
    # Mixed PDF page: header embedded text + embedded PNG scan containing Blood Urea!
    pg2.insert_text((42, 42), "SOUTH ZONE HOSPITAL - SCANNED ADDENDUM", fontsize=11)
    pg2.insert_image(fixture_pdf.Rect(35, 65, 560, 480), filename=str(p2_img_path))

    pg3 = doc2.new_page(width=595, height=842)
    pg3.insert_text((42, 52), "SOUTH ZONE HOSPITAL - PENDING PANELS", fontsize=12)
    pg3.insert_text((42, 92), "Lipase: PENDING U/L", fontsize=11)
    doc2.save(str(f2))
    doc2.close()
    p2_img_path.unlink(missing_ok=True)
    files["multipage_mixed_pdf"] = f2
    gt["multipage_mixed_pdf"] = {
        "document_date": "2026-11-25",
        "page_count": 3,
        "expected_observations": [
            {"canonical": "hemoglobin", "value_numeric": 12.1, "unit": "g/dL", "page": 1, "date": "2026-11-25"},
            {"canonical": "wbc", "value_numeric": 7400.0, "unit": "cells/uL", "page": 1, "date": "2026-11-25"},
            {"canonical": "platelets", "value_numeric": 245.0, "unit": "K/uL", "page": 1, "date": "2026-11-25"},
            {"canonical": "blood_urea", "value_numeric": 46.0, "unit": "mg/dL", "page": 2, "date": "2026-11-25"},
            {"canonical": "ast_sgot", "value_numeric": 34.0, "unit": "U/L", "page": 2, "date": "2026-11-25"},
            {"canonical": "alt_sgpt", "value_numeric": 29.0, "unit": "U/L", "page": 2, "date": "2026-11-25"},
        ],
    }

    # 3. Reordered-column table PDF with unknown/previously unseen analyte ("Vitamin D")
    f3 = out_dir / "03_reordered_columns_vitamin_d.pdf"
    doc3 = fixture_pdf.FixtureDocument()
    pg = doc3.new_page(width=595, height=842)
    pg.insert_text((42, 48), "KAVERI CLINICAL LABORATORY REPORT", fontsize=13)
    pg.insert_text((42, 70), "Collected: 18 Nov 2026", fontsize=10)
    _draw_bordered_table_pdf(
        pg,
        x0=42,
        y0=100,
        col_widths=[175, 130, 85, 110],
        row_height=28,
        rows=[
            ["Investigation", "Reference Interval", "Unit", "Observed Result"],
            ["Vitamin D", "30 - 100", "ng/mL", "24.5"],
            ["Total Cholesterol", "125 - 200", "mg/dL", "218"],
            ["Triglycerides", "50 - 150", "mg/dL", "165"],
            ["Serum TSH", "0.4 - 4.2", "mIU/L", "3.15"],
        ],
    )
    doc3.save(str(f3))
    doc3.close()
    files["reordered_columns_pdf"] = f3
    gt["reordered_columns_pdf"] = {
        "document_date": "2026-11-18",
        "page_count": 1,
        "expected_observations": [
            {"canonical": "vitamin_d", "value_numeric": 24.5, "unit": "ng/mL", "page": 1, "date": "2026-11-18"},
            {"canonical": "total_cholesterol", "value_numeric": 218.0, "unit": "mg/dL", "page": 1, "date": "2026-11-18"},
            {"canonical": "triglycerides", "value_numeric": 165.0, "unit": "mg/dL", "page": 1, "date": "2026-11-18"},
            {"canonical": "tsh", "value_numeric": 3.15, "unit": "mIU/L", "page": 1, "date": "2026-11-18"},
        ],
    }

    # 4. Clean scanned PNG with Blood Urea, HbA1c, and qualitative Urine Albumin
    f4 = out_dir / "04_clean_scan_renal_urine.png"
    clean_lines = [
        "STAR DIAGNOSTICS LAB REPORT (SYNTHETIC)",
        "Reported: 05 Oct 2026",
        "Blood Urea: 34 mg/dL (Ref: 15 - 40)",
        "HbA1c: 6.7 % (Ref: 4.0 - 5.6)",
        "Urine Albumin: Negative",
    ]
    _render_lab_image(clean_lines).save(str(f4), format="PNG")
    files["clean_scan_png"] = f4
    gt["clean_scan_png"] = {
        "document_date": "2026-10-05",
        "page_count": 1,
        "expected_text_lines": clean_lines,
        "expected_observations": [
            {"canonical": "blood_urea", "value_numeric": 34.0, "unit": "mg/dL", "page": 1, "date": "2026-10-05"},
            {"canonical": "hba1c", "value_numeric": 6.7, "unit": "%", "page": 1, "date": "2026-10-05"},
            {"canonical": "urine_albumin", "qualitative_value": "Negative", "page": 1, "date": "2026-10-05"},
        ],
    }

    # 5. Rotated (90 deg) + tilted (2 deg) photo scan PNG
    f5 = out_dir / "05_rotated_skewed_scan.png"
    rot_lines = [
        "FORTIS PATHOLOGY DIAGNOSTICS",
        "Reported: 09 Nov 2026",
        "Blood Urea: 41 mg/dL (Ref: 15 - 40)",
        "Serum Creatinine: 1.05 mg/dL (Ref: 0.7 - 1.3)",
    ]
    rot_base = _render_lab_image(rot_lines, width=1280, height=860)
    rot_img = rot_base.rotate(90, expand=True).rotate(2.0, expand=True, fillcolor=(248, 248, 246))
    rot_img.save(str(f5), format="PNG")
    files["rotated_skewed_png"] = f5
    gt["rotated_skewed_png"] = {
        "document_date": "2026-11-09",
        "page_count": 1,
        "expected_text_lines": rot_lines,
        "expected_observations": [
            {"canonical": "blood_urea", "value_numeric": 41.0, "unit": "mg/dL", "page": 1, "date": "2026-11-09"},
            {"canonical": "creatinine", "value_numeric": 1.05, "unit": "mg/dL", "page": 1, "date": "2026-11-09"},
        ],
    }

    # 6. Blurry / low-contrast scan PNG
    f6 = out_dir / "06_low_contrast_blur_scan.png"
    blur_lines = [
        "METRO LABS REPORT",
        "Reported: 14 Nov 2026",
        "Hemoglobin: 13.4 g/dL (Ref: 12.0 - 15.5)",
        "Blood Urea: 31 mg/dL (Ref: 15 - 40)",
    ]
    blur_base = _render_lab_image(blur_lines)
    blur_img = ImageEnhance.Contrast(blur_base).enhance(0.42).filter(ImageFilter.GaussianBlur(radius=1.1))
    blur_img.save(str(f6), format="PNG")
    files["low_contrast_blur_png"] = f6
    gt["low_contrast_blur_png"] = {
        "document_date": "2026-11-14",
        "page_count": 1,
        "expected_text_lines": blur_lines,
        "expected_observations": [
            {"canonical": "hemoglobin", "value_numeric": 13.4, "unit": "g/dL", "page": 1, "date": "2026-11-14"},
            {"canonical": "blood_urea", "value_numeric": 31.0, "unit": "mg/dL", "page": 1, "date": "2026-11-14"},
        ],
    }

    # 7. Mixed Tamil-English prescription + hospital follow-up PDF
    f7 = out_dir / "07_tamil_english_prescription.pdf"
    doc7 = fixture_pdf.FixtureDocument()
    pg7 = doc7.new_page(width=595, height=842)
    pg7.insert_text((42, 50), "CHENNAI MEDICAL CENTRE DISCHARGE & PRESCRIPTION", fontsize=13)
    pg7.insert_text((42, 74), "Issued: 26 Nov 2026", fontsize=10)
    pg7.insert_text((42, 112), "Rx: Medicine B 250mg - Take 1 tablet after breakfast once daily", fontsize=11)
    pg7.insert_text((42, 136), "Note: Kaalai unavukku piragu water kudikka vendum", fontsize=11)
    pg7.insert_text((42, 160), "Follow-up appointment on 20 Dec 2026 at 10:30 AM", fontsize=11)
    doc7.save(str(f7))
    doc7.close()
    files["tamil_english_prescription_pdf"] = f7
    gt["tamil_english_prescription_pdf"] = {
        "document_date": "2026-11-26",
        "expected_medications": ["Medicine B"],
        "expected_followup_date": "2026-12-20",
    }

    # 8. Contradictory Blood Urea report on SAME date as Renal PDF #1 (2026-11-12)
    f8 = out_dir / "08_contradictory_same_date_urea.pdf"
    doc8 = fixture_pdf.FixtureDocument()
    pg8 = doc8.new_page(width=595, height=842)
    pg8.insert_text((42, 50), "SECOND OPINION DIAGNOSTICS LAB REPORT", fontsize=13)
    pg8.insert_text((42, 74), "Report Date: 12 Nov 2026", fontsize=10)
    pg8.insert_text((42, 112), "Blood Urea: 58 mg/dL (Ref: 15 - 40)", fontsize=11)
    doc8.save(str(f8))
    doc8.close()
    files["contradictory_same_date_pdf"] = f8
    gt["contradictory_same_date_pdf"] = {
        "document_date": "2026-11-12",
        "expected_observations": [
            {"canonical": "blood_urea", "value_numeric": 58.0, "unit": "mg/dL", "page": 1, "date": "2026-11-12"},
        ],
    }

    # 9. Unsupported handwritten / scribble PNG (must flag low confidence, never fabricate numeric lab values!)
    f9 = out_dir / "09_unsupported_handwriting.png"
    hw = Image.new("RGB", (900, 600), color=(244, 240, 234))
    hw_draw = ImageDraw.Draw(hw)
    # Draw simulated cursive/handwritten loops with no machine-readable numbers
    for i in range(6):
        y_base = 110 + i * 65
        pts = [(80 + k * 28, y_base + ((k % 3) - 1) * 14) for k in range(22)]
        hw_draw.line(pts, fill=(45, 50, 75), width=3)
    hw.filter(ImageFilter.GaussianBlur(radius=0.6)).save(str(f9), format="PNG")
    files["unsupported_handwriting_png"] = f9
    gt["unsupported_handwriting_png"] = {
        "expect_needs_review": True,
        "expect_zero_observations": True,
    }

    gt_path = out_dir / "ground_truth.json"
    gt_path.write_text(json.dumps(gt, indent=2), encoding="utf-8")
    return FixtureBundle(files=files, ground_truth=gt, ground_truth_json_path=gt_path)
