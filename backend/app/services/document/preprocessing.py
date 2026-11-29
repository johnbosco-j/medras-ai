"""
Document preprocessing, high-DPI PDF/image rendering, multi-pass OCR with bounding boxes,
and honest OCR engine capability inspection for MEDRAS Document Intelligence 2.0.
"""
from __future__ import annotations

import importlib.util
import re
import shutil
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

from app.core.config import get_settings

try:
    import cv2
except ImportError:
    cv2 = None  # type: ignore

try:
    import pytesseract
except ImportError:
    pytesseract = None  # type: ignore


@dataclass
class LineWithBox:
    text: str
    bbox: Dict[str, float]  # normalized {x0, y0, x1, y1} in [0..1]
    confidence: float
    words: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class OcrPassResult:
    raw_text: str
    confidence: float
    engine: str
    width: int
    height: int
    lines: List[LineWithBox] = field(default_factory=list)
    details: Dict[str, Any] = field(default_factory=dict)


def ocr_engine_capabilities() -> Dict[str, Any]:
    """Report actual local OCR engines installed in this runtime without fabricating."""
    settings = get_settings()
    tess_path = shutil.which(settings.TESSERACT_CMD)
    tess_ok = bool(tess_path and pytesseract is not None)
    langs: List[str] = []
    if tess_ok:
        try:
            langs = list(pytesseract.get_languages(config=""))
        except Exception:
            langs = []

    paddle_spec = importlib.util.find_spec("paddleocr")
    return {
        "tesseract": {
            "available": tess_ok,
            "languages": langs,
        },
        "opencv_preprocessing": {"available": cv2 is not None},
        "pdfplumber_pdf_text": {"available": True},
        "pdfplumber_tables": {"available": importlib.util.find_spec("pdfplumber") is not None},
        "paddleocr_pp_structure": {
            "available": paddle_spec is not None,
            "note": (
                "Installed and available."
                if paddle_spec is not None
                else "Not installed in keyless lightweight runtime; using PDFium + pdfplumber + multi-pass Tesseract."
            ),
        },
    }


def _crop_dark_scanner_border(gray: Image.Image) -> Image.Image:
    """Trim narrow dark border margins from scanned photos without clipping text."""
    arr = np.asarray(gray, dtype=np.uint8)
    h, w = arr.shape
    if h < 120 or w < 120:
        return gray
    row_means = arr.mean(axis=1)
    col_means = arr.mean(axis=0)
    dark_thresh = 45.0
    max_trim_y = max(4, int(h * 0.06))
    max_trim_x = max(4, int(w * 0.06))

    top = 0
    while top < max_trim_y and row_means[top] < dark_thresh:
        top += 1
    bottom = h
    while bottom > h - max_trim_y and row_means[bottom - 1] < dark_thresh:
        bottom -= 1
    left = 0
    while left < max_trim_x and col_means[left] < dark_thresh:
        left += 1
    right = w
    while right > w - max_trim_x and col_means[right - 1] < dark_thresh:
        right -= 1

    if (right - left) >= int(w * 0.75) and (bottom - top) >= int(h * 0.75):
        if top > 0 or left > 0 or bottom < h or right < w:
            return gray.crop((left, top, right, bottom))
    return gray


def _estimate_small_skew_angle(gray: Image.Image) -> float:
    """
    Estimate slight document tilt (-5.0 to +5.0 degrees) using horizontal row projection variance.
    Returns 0.0 when no tilt correction is needed.
    """
    # Downscale for fast variance sweep
    small = gray.copy()
    small.thumbnail((500, 500), Image.Resampling.BILINEAR)
    arr = np.asarray(small, dtype=np.float32)
    # Invert ink darkness so text rows spike variance when horizontal
    ink = 255.0 - arr
    ink[ink < 40.0] = 0.0
    if float(ink.sum()) < 1000.0:
        return 0.0

    best_angle = 0.0
    best_score = float(ink.mean(axis=1).var())
    for angle in (-4.0, -3.0, -2.0, -1.0, 1.0, 2.0, 3.0, 4.0):
        rot = Image.fromarray(ink).rotate(angle, resample=Image.Resampling.BILINEAR, fillcolor=0)
        score = float(np.asarray(rot, dtype=np.float32).mean(axis=1).var())
        if score > best_score * 1.04:
            best_score = score
            best_angle = angle
    return best_angle


def _adaptive_binarize(gray: Image.Image) -> Image.Image:
    """OpenCV adaptive Gaussian thresholding (with Pillow local-mean fallback)."""
    arr = np.asarray(gray, dtype=np.uint8)
    if cv2 is not None:
        return Image.fromarray(
            cv2.adaptiveThreshold(
                arr, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 41, 8
            )
        )
    bg = np.asarray(gray.filter(ImageFilter.BoxBlur(radius=18)), dtype=np.float32)
    mask = arr.astype(np.float32) < (bg - 12.0)
    out = np.where(mask, 0, 255).astype(np.uint8)
    return Image.fromarray(out)


def preprocess_image_for_ocr_v2(img: Image.Image, enable_deskew: bool = True) -> Tuple[Image.Image, Image.Image, Dict[str, Any]]:
    """
    Produce (enhanced_gray, adaptive_binary, metadata) for robust OCR.
    Handles EXIF transpose, Tesseract OSD 90/180/270 rotation, border cleanup,
    upscaling, OpenCV CLAHE + unsharp masking (or Pillow fallback), and slight skew correction.
    """
    meta: Dict[str, Any] = {"osd_rotation": 0, "deskew_angle": 0.0, "upscaled": False, "opencv": cv2 is not None}
    img = ImageOps.exif_transpose(img)

    # OSD orientation check (90/180/270) when Tesseract is available
    if pytesseract is not None and min(img.width, img.height) >= 120:
        try:
            osd = pytesseract.image_to_osd(img, output_type=pytesseract.Output.DICT)
            rotation = int(osd.get("rotate", 0) or 0)
            osd_conf = float(osd.get("orientation_conf", 0.0) or 0.0)
            if rotation in {90, 180, 270} and osd_conf >= 0.8:
                img = img.rotate(-rotation, expand=True)
                meta["osd_rotation"] = rotation
        except Exception:
            pass

    gray = ImageOps.grayscale(img)
    gray = _crop_dark_scanner_border(gray)

    w, h = gray.size
    if max(w, h) < 1800:
        scale = 1800.0 / max(w, h)
        gray = gray.resize((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS)
        meta["upscaled"] = True

    if enable_deskew:
        angle = _estimate_small_skew_angle(gray)
        if abs(angle) >= 1.0:
            gray = gray.rotate(angle, expand=True, resample=Image.Resampling.BICUBIC, fillcolor=255)
            meta["deskew_angle"] = angle

    arr = np.asarray(gray, dtype=np.uint8)
    std_val = float(arr.std())
    if cv2 is not None and std_val < 36.0:
        # Reserve CLAHE + denoising for genuinely washed-out / low-contrast scans so crisp dots/dashes aren't halo-erased
        work = cv2.fastNlMeansDenoising(arr, h=5, templateWindowSize=7, searchWindowSize=21)
        clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8))
        clahe_img = clahe.apply(work)
        blurred = cv2.GaussianBlur(clahe_img, (0, 0), sigmaX=1.3)
        unsharp = cv2.addWeighted(clahe_img, 1.35, blurred, -0.35, 0)
        sharpened = Image.fromarray(unsharp)
        binary = _adaptive_binarize(sharpened)
        return sharpened, binary, meta

    contrasted = ImageOps.autocontrast(gray, cutoff=0)
    enhanced = ImageEnhance.Contrast(contrasted).enhance(1.15)
    binary = _adaptive_binarize(contrasted)
    return enhanced, binary, meta


def cluster_words_into_spatial_lines(
    word_boxes: List[Dict[str, Any]],
    page_w: float,
    page_h: float,
) -> List[LineWithBox]:
    """
    Reconstruct multi-column layout rows from word bounding boxes:
    1. Group words into horizontal Y bands.
    2. Split intra-row phrases by gap and discovered table column X-anchors.
    3. Merge vertically wrapped single-column analyte labels into the parent table row.
    """
    if not word_boxes or page_w <= 0 or page_h <= 0:
        return []

    sorted_words = sorted(word_boxes, key=lambda item: (round(item["y0"], 1), item["x0"]))
    y_bands: List[List[Dict[str, Any]]] = []
    for item in sorted_words:
        yc = (item["y0"] + item["y1"]) / 2.0
        wh = max(4.0, item["y1"] - item["y0"])
        placed = False
        for band in y_bands:
            by0 = min(b["y0"] for b in band)
            by1 = max(b["y1"] for b in band)
            by = (by0 + by1) / 2.0
            bh = max(wh, by1 - by0)
            if abs(yc - by) <= bh * 0.60 or (by0 - 2.0 <= yc <= by1 + 2.0):
                band.append(item)
                placed = True
                break
        if not placed:
            y_bands.append([item])

    # Sort bands top-to-bottom and words left-to-right
    y_bands.sort(key=lambda b: min(x["y0"] for x in b))
    for band in y_bands:
        band.sort(key=lambda x: x["x0"])

    # Pass 1: discover strong column start X-anchors from wide gaps across multi-cell rows
    raw_anchor_xs: List[float] = []
    for band in y_bands:
        if len(band) < 2:
            continue
        raw_anchor_xs.append(band[0]["x0"])
        for prev_w, cur_w in zip(band, band[1:]):
            wh = max(4.0, cur_w["y1"] - cur_w["y0"])
            if (cur_w["x0"] - prev_w["x1"]) > max(wh * 0.95, page_w * 0.015):
                raw_anchor_xs.append(cur_w["x0"])

    anchors: List[float] = []
    for ax in sorted(raw_anchor_xs):
        if not anchors or abs(ax - anchors[-1]) > page_w * 0.03:
            anchors.append(ax)

    # Pass 2: segment each row respecting both whitespace gap and column X-anchors
    structured_rows: List[Dict[str, Any]] = []
    for band in y_bands:
        segments: List[Dict[str, Any]] = []
        for item in band:
            txt = (item.get("text") or "").strip()
            if not txt:
                continue
            wh = max(4.0, item["y1"] - item["y0"])
            if not segments:
                segments.append(
                    {
                        "words": [item],
                        "x0": item["x0"],
                        "y0": item["y0"],
                        "x1": item["x1"],
                        "y1": item["y1"],
                    }
                )
                continue
            prev_seg = segments[-1]
            prev_last_txt = (prev_seg["words"][-1].get("text") or "").strip()
            is_continued_range_or_op = (
                prev_last_txt in {"-", "–", "—", "=", "~", "to", "<", ">", "<=", ">="}
                and bool(re.match(r"^[0-9]+(?:\.[0-9]+)?$", txt))
            )
            gap = item["x0"] - prev_seg["x1"]
            hits_anchor = any(abs(item["x0"] - a) <= page_w * 0.015 for a in anchors)
            is_table_break = (not is_continued_range_or_op) and (
                gap > max(wh * 0.72, page_w * 0.011)
                or (hits_anchor and item["x0"] > prev_seg["x0"] + page_w * 0.04 and gap >= -wh * 0.4)
            )
            if is_table_break:
                segments.append(
                    {
                        "words": [item],
                        "x0": item["x0"],
                        "y0": item["y0"],
                        "x1": item["x1"],
                        "y1": item["y1"],
                    }
                )
            else:
                prev_seg["words"].append(item)
                prev_seg["x1"] = max(prev_seg["x1"], item["x1"])
                prev_seg["y0"] = min(prev_seg["y0"], item["y0"])
                prev_seg["y1"] = max(prev_seg["y1"], item["y1"])

        for seg in segments:
            seg["text"] = " ".join(w["text"].strip() for w in seg["words"] if w["text"].strip())
            seg["conf"] = sum(float(w.get("conf", 0.9)) for w in seg["words"]) / len(seg["words"])

        if segments:
            structured_rows.append(
                {
                    "segments": segments,
                    "x0": min(s["x0"] for s in segments),
                    "y0": min(s["y0"] for s in segments),
                    "x1": max(s["x1"] for s in segments),
                    "y1": max(s["y1"] for s in segments),
                }
            )

    # Pass 3: merge vertically wrapped single-column continuation lines (e.g. "Glycated\nHemoglobin (HbA1c)")
    merged_rows: List[Dict[str, Any]] = []
    for row in structured_rows:
        if merged_rows and len(merged_rows[-1]["segments"]) >= 3 and len(row["segments"]) <= 2:
            prev_row = merged_rows[-1]
            prev_h = max(6.0, prev_row["y1"] - prev_row["y0"])
            dy = row["y0"] - prev_row["y1"]
            if -prev_h * 0.4 <= dy <= prev_h * 2.2:
                col_idx = min(
                    range(len(prev_row["segments"])),
                    key=lambda idx: abs(prev_row["segments"][idx]["x0"] - row["x0"]),
                )
                target_seg = prev_row["segments"][col_idx]
                next_col_x0 = (
                    prev_row["segments"][col_idx + 1]["x0"]
                    if col_idx + 1 < len(prev_row["segments"])
                    else page_w * 2.0
                )
                joined_cont = " ".join(s["text"] for s in row["segments"] if s["text"]).strip()
                if (
                    abs(target_seg["x0"] - row["x0"]) <= page_w * 0.055
                    and row["x1"] < next_col_x0 - page_w * 0.015
                    and not re.search(r"\b(?:mg/dL|g/dL|mmol/L|mIU/L|U/L|mEq/L)\b", joined_cont, re.I)
                ):
                    target_seg["text"] = f"{target_seg['text']} {joined_cont}".strip()
                    for s in row["segments"]:
                        target_seg["words"].extend(s["words"])
                    target_seg["x1"] = max(target_seg["x1"], row["x1"])
                    target_seg["y1"] = max(target_seg["y1"], row["y1"])
                    prev_row["y1"] = max(prev_row["y1"], row["y1"])
                    continue
        merged_rows.append(row)

    lines: List[LineWithBox] = []
    for row in merged_rows:
        segs = row["segments"]
        non_empty_segs = [s for s in segs if s["text"]]
        line_text = " | ".join(s["text"] for s in non_empty_segs).strip()
        if not line_text:
            continue
        all_words: List[Tuple[int, Dict[str, Any]]] = [
            (seg_i, w) for seg_i, s in enumerate(non_empty_segs) for w in s["words"]
        ]
        line_conf = sum(float(w.get("conf", 0.9)) for _, w in all_words) / max(1, len(all_words))
        lines.append(
            LineWithBox(
                text=line_text,
                bbox={
                    "x0": round(row["x0"] / page_w, 4),
                    "y0": round(row["y0"] / page_h, 4),
                    "x1": round(row["x1"] / page_w, 4),
                    "y1": round(row["y1"] / page_h, 4),
                },
                confidence=round(line_conf, 3),
                words=[
                    {
                        "text": x["text"],
                        "conf": float(x.get("conf", 0.9)),
                        "seg_idx": seg_i,
                        "bbox": {
                            "x0": round(x["x0"] / page_w, 4),
                            "y0": round(x["y0"] / page_h, 4),
                            "x1": round(x["x1"] / page_w, 4),
                            "y1": round(x["y1"] / page_h, 4),
                        },
                    }
                    for seg_i, x in all_words
                ],
            )
        )
    return lines


def _tesseract_data_pass(img: Image.Image, lang: str, config: str, engine_label: str) -> OcrPassResult:
    w, h = img.size
    data = pytesseract.image_to_data(
        img,
        lang=lang,
        config=config,
        output_type=pytesseract.Output.DICT,
    )
    n = len(data.get("text", []))
    word_boxes: List[Dict[str, Any]] = []
    confs: List[float] = []

    for i in range(n):
        word = (data["text"][i] or "").strip()
        try:
            conf = float(data["conf"][i])
        except (ValueError, TypeError):
            conf = -1.0
        if not word or conf < 0:
            continue
        confs.append(conf / 100.0)
        left = int(data["left"][i])
        top = int(data["top"][i])
        ww = int(data["width"][i])
        hh = int(data["height"][i])
        word_boxes.append(
            {
                "text": word,
                "x0": float(left),
                "y0": float(top),
                "x1": float(left + ww),
                "y1": float(top + hh),
                "conf": round(conf / 100.0, 3),
            }
        )

    lines = cluster_words_into_spatial_lines(word_boxes, float(w), float(h))
    raw_text = "\n".join(ln.text for ln in lines)
    mean_conf = round(sum(confs) / len(confs), 3) if confs else 0.0
    return OcrPassResult(
        raw_text=raw_text,
        confidence=mean_conf,
        engine=engine_label,
        width=w,
        height=h,
        lines=lines,
        details={"word_count": len(confs), "line_count": len(lines)},
    )


def _count_tamil_chars(text: str) -> int:
    return sum(1 for ch in text if "\u0b80" <= ch <= "\u0bff")


_ROI_CLEAN_NUMERIC_RE = re.compile(r"^(?:[<>]=?\s*)?\d+(?:\.\d+)?(?:[Ee][+-]?\d+)?$")
_ROI_SKIP_LINE_RE = re.compile(
    r"\b(?:parameter|investigation|examination|analyte|observed|reference\s*interval|"
    r"report\s*date|sample\s*date|collected\s*date|patient\s*name|doctor|physician|page\s*\d+)\b",
    re.I,
)
_ROI_KNOWN_NON_VALUE_RE = re.compile(
    r"^(?:mg/dl|g/dl|mmol/l|miu/l|uiu/ml|u/l|iu/l|meq/l|ng/ml|pg/ml|mm/hr|fl|pg|%|"
    r"high|low|normal|abnormal|critical|borderline|positive|negative|absent|present|trace|"
    r"n/?a|nil|none|pending|nd|jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)$",
    re.I,
)


def _cross_check_low_conf_value_rois(
    roi_img: Image.Image,
    ocr_result: OcrPassResult,
    lang: str = "eng",
) -> int:
    """
    Re-read isolated low-confidence scalar table cells using 3x LANCZOS ROI zoom
    and a strict numeric Tesseract pass (--psm 8 and --psm 7).

    Returns the number of corrected cells. Never touches table headers, units,
    date fields, flags, qualitative words, or multi-word labels/ranges.
    """
    if pytesseract is None or not ocr_result.lines:
        return 0

    img_w, img_h = roi_img.size
    if img_w <= 0 or img_h <= 0:
        return 0

    corrected = 0
    for line in ocr_result.lines:
        if line.text.count("|") < 2 or _ROI_SKIP_LINE_RE.search(line.text):
            continue

        segs = [s.strip() for s in line.text.split("|")]
        if len(segs) < 3 or not line.words:
            continue

        # Only run numeric ROI recovery on rows whose sibling segments establish lab structure
        has_table_context = any(
            re.search(r"\d+(?:\.\d+)?\s*[-–=~]\s*\d+(?:\.\d+)?", s)
            or re.search(r"\b(?:mg/dL|g/dL|mmol/L|mIU/L|U/L|IU/L|mEq/L|ng/mL|pg/mL|mm/hr|HIGH|LOW|NORMAL)\b", s, re.I)
            or s.strip() == "%"
            for s in segs
        )
        if not has_table_context:
            continue

        seg_words_map: Dict[int, List[Dict[str, Any]]] = {}
        for wd in line.words:
            si = wd.get("seg_idx")
            if isinstance(si, int):
                seg_words_map.setdefault(si, []).append(wd)

        line_changed = False
        for seg_idx, seg_words in seg_words_map.items():
            if len(seg_words) != 1 or seg_idx >= len(segs):
                continue
            wd = seg_words[0]
            orig_txt = (wd.get("text") or "").strip()
            orig_conf = float(wd.get("conf", 1.0))
            if not orig_txt or orig_conf >= 0.76:
                continue
            if _ROI_KNOWN_NON_VALUE_RE.match(orig_txt):
                continue
            if orig_txt.startswith("(") or "/" in orig_txt:
                continue
            orig_is_num = bool(_ROI_CLEAN_NUMERIC_RE.match(orig_txt))
            if not orig_is_num and (len(orig_txt) > 5 or orig_conf >= 0.65):
                continue

            bbox = wd.get("bbox") or {}
            px0 = int(round(float(bbox.get("x0", 0.0)) * img_w))
            py0 = int(round(float(bbox.get("y0", 0.0)) * img_h))
            px1 = int(round(float(bbox.get("x1", 0.0)) * img_w))
            py1 = int(round(float(bbox.get("y1", 0.0)) * img_h))
            if px1 <= px0 or py1 <= py0:
                continue

            crop = roi_img.crop((max(0, px0 - 12), max(0, py0 - 10), min(img_w, px1 + 12), min(img_h, py1 + 10)))
            cw, ch = crop.size
            if cw <= 0 or ch <= 0:
                continue
            zoomed = crop.resize((cw * 3, ch * 3), Image.Resampling.LANCZOS)

            best_cand_txt: Optional[str] = None
            best_cand_conf: float = -1.0
            for psm in ("--psm 8", "--psm 7"):
                try:
                    data = pytesseract.image_to_data(
                        zoomed,
                        lang=lang,
                        config=f"{psm} -c tessedit_char_whitelist=0123456789.<>=-+Ee",
                        output_type=pytesseract.Output.DICT,
                    )
                except Exception:
                    continue
                tokens: List[Tuple[str, float]] = []
                for tok_raw, conf_raw in zip(data.get("text", []), data.get("conf", [])):
                    tok = (tok_raw or "").strip()
                    try:
                        c = float(conf_raw)
                    except (TypeError, ValueError):
                        c = -1.0
                    if tok and c >= 0:
                        tokens.append((tok, c / 100.0))
                if len(tokens) != 1:
                    continue
                cand_txt, cand_conf = tokens[0]
                if not _ROI_CLEAN_NUMERIC_RE.match(cand_txt):
                    continue
                if cand_conf > best_cand_conf:
                    best_cand_txt = cand_txt
                    best_cand_conf = cand_conf

            if best_cand_txt is None:
                continue
            accept = (not orig_is_num and best_cand_conf >= 0.45) or (
                orig_is_num and best_cand_txt != orig_txt and best_cand_conf >= orig_conf + 0.12
            )
            if accept:
                wd["text"] = best_cand_txt
                wd["conf"] = round(best_cand_conf, 3)
                segs[seg_idx] = best_cand_txt
                line_changed = True
                corrected += 1

        if line_changed:
            line.text = " | ".join(s for s in segs if s).strip()
            line.confidence = round(
                sum(float(w.get("conf", 0.9)) for w in line.words) / max(1, len(line.words)),
                3,
            )

    if corrected > 0:
        ocr_result.raw_text = "\n".join(ln.text for ln in ocr_result.lines)
    return corrected


def run_multi_pass_ocr(img: Image.Image, lang: Optional[str] = None) -> OcrPassResult:
    """
    Run preprocessed multi-pass Tesseract OCR:
    1. Run clean English pass first when mixed lang (eng+tam) is configured so Tamil glyph confusion
       cannot corrupt Latin numbers or '%' in English lab tables.
    2. Only run eng+tam / secondary PSM 4 / adaptive-binary passes when English confidence is low
       or genuine Tamil script is detected.
    """
    settings = get_settings()
    if shutil.which(settings.TESSERACT_CMD) is None or pytesseract is None:
        w, h = img.size
        return OcrPassResult(
            raw_text="",
            confidence=0.0,
            engine="unavailable",
            width=w,
            height=h,
            lines=[],
            details={"reason": "tesseract_not_installed"},
        )

    use_lang = lang or settings.TESSERACT_LANG
    enhanced, binary, meta = preprocess_image_for_ocr_v2(img)

    # Prefer pure English first if '+' multi-script pack configured, preventing stray Tamil glyph swaps on digits/%
    primary_lang = "eng" if "+" in use_lang else use_lang
    try:
        primary = _tesseract_data_pass(enhanced, primary_lang, "--psm 6", f"tesseract_{primary_lang}_psm6")
    except Exception:
        primary = _tesseract_data_pass(enhanced, "eng", "--psm 6", "tesseract_eng_psm6")

    best = primary
    passes = [{"engine": primary.engine, "confidence": primary.confidence, "chars": len(primary.raw_text)}]

    # Run secondary passes only when primary grayscale pass is weak (< 0.78) or sparse
    if primary.confidence < 0.78 or len(primary.raw_text.strip()) < 80:
        candidates: List[OcrPassResult] = [primary]
        extra_configs = [
            ("tesseract_psm4", enhanced, primary_lang, "--psm 4"),
            ("tesseract_binary_psm6", binary, primary_lang, "--psm 6"),
        ]
        if "+" in use_lang and (primary.confidence < 0.72 or len(primary.raw_text.strip()) < 50):
            extra_configs.append((f"tesseract_{use_lang}_psm6", enhanced, use_lang, "--psm 6"))

        for label, target_img, cand_lang, cfg in extra_configs:
            try:
                cand = _tesseract_data_pass(target_img, cand_lang, cfg, label)
                if "+" in cand_lang and _count_tamil_chars(cand.raw_text) < 4 and cand.confidence <= primary.confidence:
                    continue
                candidates.append(cand)
                passes.append({"engine": cand.engine, "confidence": cand.confidence, "chars": len(cand.raw_text)})
            except Exception:
                continue

        def _score(r: OcrPassResult) -> float:
            non_ws = len("".join(r.raw_text.split()))
            # Slight preference for grayscale over binary when confidences are very close
            bin_penalty = -2.0 if "binary" in r.engine else 0.0
            return (r.confidence * 100.0) + min(non_ws, 400) * 0.12 + bin_penalty

        best = max(candidates, key=_score)

    roi_corrections = _cross_check_low_conf_value_rois(enhanced, best, lang=primary_lang)
    best.details.update({"preprocessing": meta, "passes": passes, "roi_corrections": roi_corrections})
    return best
