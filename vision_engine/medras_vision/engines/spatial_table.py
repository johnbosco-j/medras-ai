"""
MEDRAS Vision Spatial Table-First Document Reader.

Never flattens a lab report into a single string before determining table structure:
1. Preserves native PDF word coordinates (pdfplumber) and scanned word coordinates (multi-pass Tesseract).
2. Segments pages into individual tables (bordered or borderless, multiple tables per page).
3. Clusters X-intervals per table to align reordered/sparse columns accurately.
4. Merges multiline analyte labels (top-aligned or bottom-aligned continuations).
5. Uses MEDRAS Vision's column-role intelligence (supervised + deterministic) and critical validator.
"""
from __future__ import annotations

import re
import shutil
from contextlib import closing
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Sequence, Tuple

import pdfplumber
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

from medras_vision.cell_classifier import assign_table_column_roles
from medras_vision.pdf_pages import MAX_PDF_PAGES, pdf_page_image
from medras_vision.schema import (
    BoundingBox,
    ColumnRole,
    ExtractedTable,
    TableCell,
    TableRow,
    VisionDocumentResult,
    VisionObservation,
    VisionPage,
    WordToken,
)
from medras_vision.terminology import canonicalize_analyte
from medras_vision.validation import (
    MISSING_TOKENS,
    UNIT_RE,
    extract_dates_from_text,
    has_result_flag_conflict,
    normalize_flag,
    normalize_reference_range,
    normalize_unit,
    parse_result_cell,
)

try:
    import pytesseract
except ImportError:
    pytesseract = None  # type: ignore

_HEADER_KEYWORDS = (
    "test", "investigation", "examination", "parameter", "analyte", "bio-marker",
    "reference", "interval", "range", "normal", "result", "observed", "measured",
    "value", "unit", "uom", "flag", "status",
)


def _preprocess_scan_image(img: Image.Image) -> Tuple[Image.Image, Dict[str, Any]]:
    meta: Dict[str, Any] = {"osd_rotation": 0, "upscaled": False, "contrast_normalized": False}
    img = ImageOps.exif_transpose(img)
    if pytesseract is not None and shutil.which("tesseract") and min(img.width, img.height) >= 120:
        try:
            osd = pytesseract.image_to_osd(img, output_type=pytesseract.Output.DICT)
            rot = int(osd.get("rotate", 0) or 0)
            conf = float(osd.get("orientation_conf", 0.0) or 0.0)
            if rot in {90, 180, 270} and conf >= 1.5:
                img = img.rotate(-rot, expand=True)
                meta["osd_rotation"] = rot
        except Exception:
            pass

    gray = ImageOps.grayscale(img)
    w, h = gray.size
    if max(w, h) < 1200:
        scale = 1600.0 / max(w, h)
        gray = gray.resize((int(w * scale), int(h * scale)), Image.Resampling.BICUBIC)
        meta["upscaled"] = True

    lo, hi = gray.getextrema()
    if (hi - lo) < 140:
        gray = ImageOps.autocontrast(gray, cutoff=1)
        meta["contrast_normalized"] = True
    return gray, meta


def _ocr_word_tokens(
    img: Image.Image, target_long_edge: Optional[int] = None,
) -> Tuple[List[WordToken], float, str, Optional[Image.Image]]:
    if pytesseract is None or not shutil.which("tesseract"):
        return [], 0.0, "tesseract_unavailable", None

    proc_img, _ = _preprocess_scan_image(img)
    if target_long_edge is not None and max(proc_img.size) != target_long_edge:
        scale = target_long_edge / max(proc_img.size)
        dimensions = (max(1, round(proc_img.width * scale)), max(1, round(proc_img.height * scale)))
        proc_img = proc_img.resize(dimensions, Image.Resampling.LANCZOS)
    w, h = proc_img.size

    def _run_psm(target_img: Image.Image, psm: int) -> Tuple[List[WordToken], float]:
        data = pytesseract.image_to_data(
            target_img,
            lang="eng",
            config=f"--oem 1 --psm {psm}",
            output_type=pytesseract.Output.DICT,
        )
        tokens: List[WordToken] = []
        confs: List[float] = []
        n = len(data.get("text", []))
        for i in range(n):
            txt = (data["text"][i] or "").strip()
            try:
                conf = float(data["conf"][i])
            except (TypeError, ValueError):
                conf = -1.0
            if not txt or conf < 0:
                continue
            left = int(data["left"][i])
            top = int(data["top"][i])
            ww = max(1, int(data["width"][i]))
            hh = max(1, int(data["height"][i]))
            tokens.append(
                WordToken(
                    text=txt,
                    bbox=BoundingBox(
                        x0=left / max(1, w),
                        y0=top / max(1, h),
                        x1=(left + ww) / max(1, w),
                        y1=(top + hh) / max(1, h),
                    ),
                    confidence=round(conf / 100.0, 3),
                )
            )
            confs.append(conf / 100.0)
        mean_c = round(sum(confs) / len(confs), 3) if confs else 0.0
        return tokens, mean_c

    tokens_6, conf_6 = _run_psm(proc_img, 6)
    best_tokens, best_conf, best_eng = tokens_6, conf_6, "tesseract_psm6"
    if conf_6 < 0.78 or len(tokens_6) < 15:
        tokens_4, conf_4 = _run_psm(proc_img, 4)
        if (conf_4 * 100 + len(tokens_4) * 0.5) > (conf_6 * 100 + len(tokens_6) * 0.5):
            best_tokens, best_conf, best_eng = tokens_4, conf_4, "tesseract_psm4"
    return best_tokens, best_conf, best_eng, proc_img


def _read_cell_crop(image: Image.Image, box: BoundingBox) -> Optional[Tuple[str, float]]:
    """Read only the detected cell and require agreement on two binarizations."""
    x0, y0, x1, y1 = (
        round(box.x0 * image.width), round(box.y0 * image.height),
        round(box.x1 * image.width), round(box.y1 * image.height),
    )
    if x1 <= x0 or y1 <= y0:
        return None
    pad = max(2, round((y1 - y0) * 0.14))
    bounds = (
        max(0, x0 - pad), max(0, y0 - pad),
        min(image.width, x1 + pad), min(image.height, y1 + pad),
    )
    if bounds[2] <= bounds[0] or bounds[3] <= bounds[1]:
        return None
    cropped = ImageOps.autocontrast(image.crop(bounds))
    width = round(cropped.width * 64 / cropped.height)
    if width < 1 or width > 512:
        return None
    crop = ImageOps.expand(cropped.resize((width, 64), Image.Resampling.LANCZOS), border=12, fill=255)
    readings = []
    for threshold in (160, 180):
        variant = crop.point(lambda pixel: 255 if pixel >= threshold else 0)
        try:
            data = pytesseract.image_to_data(
                variant, lang="eng", config="--oem 1 --psm 7",
                output_type=pytesseract.Output.DICT, timeout=2,
            )
        except (OSError, RuntimeError):
            return None
        words = [(text.strip(), float(conf)) for text, conf in zip(data["text"], data["conf"]) if text.strip()]
        if not words or min(conf for _, conf in words) < 60:
            return None
        readings.append((" ".join(text for text, _ in words), min(conf for _, conf in words)))
    if readings[0][0] != readings[1][0]:
        return None
    return readings[0][0], min(readings[0][1], readings[1][1]) / 100


def _retry_unreadable_cells(table: ExtractedTable, image: Image.Image, budget: Iterator[int]) -> None:
    for row in table.rows:
        if row.is_header:
            continue
        for cell in row.cells:
            if cell.bbox is None or cell.confidence >= 0.60 or cell.text.casefold() in MISSING_TOKENS:
                continue
            if cell.role == "result":
                if not parse_result_cell(cell.text).is_missing:
                    continue
            elif cell.role == "unit":
                if UNIT_RE.fullmatch(normalize_unit(cell.text)[1] or ""):
                    continue
            else:
                continue
            if next(budget, None) is None:
                return
            reading = _read_cell_crop(image, cell.bbox)
            if reading is None:
                continue
            text, confidence = reading
            valid = (
                parse_result_cell(text).value_numeric is not None
                if cell.role == "result" else UNIT_RE.fullmatch(normalize_unit(text)[1] or "") is not None
            )
            if valid:
                cell.text, cell.confidence = text, confidence
                if not table.engine.endswith("+cell_recheck"):
                    table.engine += "+cell_recheck"


def _pdf_word_tokens(page: pdfplumber.page.Page) -> List[WordToken]:
    width = max(1.0, float(page.width))
    height = max(1.0, float(page.height))
    offset_x, offset_y, _, _ = page.bbox
    return [
        WordToken(
            text=word["text"],
            bbox=BoundingBox(
                x0=(word["x0"] - offset_x) / width,
                y0=(word["top"] - offset_y) / height,
                x1=(word["x1"] - offset_x) / width,
                y1=(word["bottom"] - offset_y) / height,
            ),
            confidence=0.98,
        )
        for word in page.extract_words(x_tolerance=1.5, y_tolerance=2, expand_ligatures=False)
        if word["text"].strip()
    ]


def _estimate_skew_slope(tokens: List[WordToken]) -> float:
    """Estimate vertical skew slope dy/dx across nearby horizontal token pairs (for tilted scans/photos)."""
    slopes: List[float] = []
    n = len(tokens)
    for i in range(n):
        a = tokens[i]
        ay = (a.bbox.y0 + a.bbox.y1) / 2.0
        ax = (a.bbox.x0 + a.bbox.x1) / 2.0
        for j in range(i + 1, n):
            b = tokens[j]
            dx = b.bbox.x0 - a.bbox.x1
            if 0.001 <= dx <= 0.12:
                by = (b.bbox.y0 + b.bbox.y1) / 2.0
                dy = by - ay
                if abs(dy) <= 0.025:
                    bx = (b.bbox.x0 + b.bbox.x1) / 2.0
                    span = bx - ax
                    if span >= 0.02:
                        slopes.append(dy / span)
    if len(slopes) < 4:
        return 0.0
    slopes.sort()
    med = slopes[len(slopes) // 2]
    # Guard against noisy outlier angles (> 5 deg ~ 0.087)
    if abs(med) > 0.087 or abs(med) < 0.0015:
        return 0.0
    return med


def _group_tokens_into_bands(tokens: List[WordToken]) -> List[List[WordToken]]:
    if not tokens:
        return []
    heights = sorted((t.bbox.y1 - t.bbox.y0) for t in tokens)
    med_h = max(0.006, heights[len(heights) // 2])
    y_tol = med_h * 0.55
    slope = _estimate_skew_slope(tokens)

    def _deskew_y(t: WordToken) -> float:
        yc = (t.bbox.y0 + t.bbox.y1) / 2.0
        xc = (t.bbox.x0 + t.bbox.x1) / 2.0
        return yc - slope * (xc - 0.5)

    sorted_toks = sorted(tokens, key=lambda t: (_deskew_y(t), t.bbox.x0))
    bands: List[List[WordToken]] = []
    band_y_means: List[float] = []
    for tok in sorted_toks:
        yc = _deskew_y(tok)
        placed = False
        for bi, band in enumerate(bands):
            if abs(yc - band_y_means[bi]) <= y_tol:
                band.append(tok)
                band_y_means[bi] = (band_y_means[bi] * (len(band) - 1) + yc) / len(band)
                placed = True
                break
        if not placed:
            bands.append([tok])
            band_y_means.append(yc)

    for band in bands:
        band.sort(key=lambda t: t.bbox.x0)
    bands.sort(key=lambda b: min(t.bbox.y0 for t in b))
    return bands


def _band_to_cells(band: List[WordToken], gap_thresh: float = 0.011) -> List[Tuple[str, BoundingBox, float]]:
    """Split a horizontal band of words into visual cell spans using X-gap gutters and collision splits."""
    if not band:
        return []
    cells: List[Tuple[str, BoundingBox, float]] = []
    cur_words: List[WordToken] = [band[0]]
    for tok in band[1:]:
        if not cur_words:
            if tok.text != "|":
                cur_words.append(tok)
            continue
        prev = cur_words[-1]
        gap = tok.bbox.x0 - prev.bbox.x1
        # Keep numeric range expressions like '7.0 - 20.0' or '15 - 40' in one cell
        is_range_join = (
            (tok.text in {"-", "–", "—", "to"} and any(ch.isdigit() for ch in prev.text) and gap <= 0.030)
            or (prev.text in {"-", "–", "—", "to"} and any(ch.isdigit() for ch in tok.text) and gap <= 0.030)
        )
        # Split on explicit pipe separators, horizontal column gutters, OR horizontally colliding tokens
        if not is_range_join and (tok.text == "|" or prev.text == "|" or gap > gap_thresh or gap < -0.002):
            words_clean = [w for w in cur_words if w.text != "|"]
            if words_clean:
                cells.append(
                    (
                        " ".join(w.text for w in words_clean),
                        BoundingBox.merge([w.bbox for w in words_clean]) or words_clean[0].bbox,
                        sum(w.confidence for w in words_clean) / len(words_clean),
                    )
                )
            cur_words = [] if tok.text == "|" else [tok]
        else:
            cur_words.append(tok)

    words_clean = [w for w in cur_words if w.text != "|"]
    if words_clean:
        cells.append(
            (
                " ".join(w.text for w in words_clean),
                BoundingBox.merge([w.bbox for w in words_clean]) or words_clean[0].bbox,
                sum(w.confidence for w in words_clean) / len(words_clean),
            )
        )
    return cells


def _is_header_band(cells: List[Tuple[str, BoundingBox, float]]) -> bool:
    if len(cells) < 3:
        return False
    hits = 0
    for txt, _, _ in cells:
        low = txt.lower()
        if any(k in low for k in _HEADER_KEYWORDS):
            hits += 1
    return hits >= 2


def _segment_table_blocks(
    bands_cells: List[List[Tuple[str, BoundingBox, float]]]
) -> List[List[List[Tuple[str, BoundingBox, float]]]]:
    """Segment page bands into distinct table blocks (supports multiple tables per page)."""
    if not bands_cells:
        return []

    band_ys = [min(c[1].y0 for c in b) for b in bands_cells if b]
    pitches = [band_ys[i + 1] - band_ys[i] for i in range(len(band_ys) - 1) if band_ys[i + 1] > band_ys[i]]
    # Typical row pitch ignores small multiline sub-gaps (< 0.016)
    major_pitches = [p for p in pitches if p >= 0.016]
    med_pitch = sorted(major_pitches)[len(major_pitches) // 2] if major_pitches else 0.035

    blocks: List[List[List[Tuple[str, BoundingBox, float]]]] = []
    current: List[List[Tuple[str, BoundingBox, float]]] = []
    in_table = False

    for idx, cells in enumerate(bands_cells):
        if not cells:
            continue
        is_hdr = _is_header_band(cells)
        prev_y = max(c[1].y1 for c in current[-1]) if current else None
        curr_y = min(c[1].y0 for c in cells)
        y_gap = (curr_y - prev_y) if prev_y is not None else 0.0

        if is_hdr:
            if current and in_table:
                blocks.append(current)
            current = [cells]
            in_table = True
            continue

        if in_table:
            # Large vertical gap starts a new table/section block
            if y_gap > max(0.055, med_pitch * 1.65) and len(current) >= 2:
                blocks.append(current)
                current = []
                in_table = len(cells) >= 3
            if in_table or len(cells) >= 3:
                current.append(cells)
                in_table = True
        else:
            # Borderless/headerless table fallback: >=3 separated cells on consecutive bands
            if len(cells) >= 3:
                current.append(cells)
                in_table = True

    if current and in_table:
        blocks.append(current)
    return blocks


def _align_block_columns(
    block: List[List[Tuple[str, BoundingBox, float]]]
) -> Tuple[List[List[Optional[Tuple[str, BoundingBox, float]]]], List[float]]:
    """
    Discover X-column intervals from all cells in a table block and align every row
    into a uniform K-column matrix.
    """
    # Collect x0 anchors from multi-cell rows (>=2 cells) to avoid single-cell full-width titles skewing columns
    anchors: List[Tuple[float, float]] = []
    for row in block:
        if len(row) >= 2:
            for _txt, bb, _c in row:
                anchors.append((bb.x0, bb.x1))
    if not anchors:
        return [], []

    anchors.sort(key=lambda pair: pair[0])
    col_clusters: List[List[Tuple[float, float]]] = []
    for x0, x1 in anchors:
        xc = (x0 + x1) / 2.0
        placed = False
        for cl in col_clusters:
            cl_x0 = sum(p[0] for p in cl) / len(cl)
            cl_xc = sum((p[0] + p[1]) / 2.0 for p in cl) / len(cl)
            # Keep distinct x0 columns separate even when one wide cell overflows horizontally
            if abs(x0 - cl_x0) <= 0.028 or (abs(xc - cl_xc) <= 0.024 and abs(x0 - cl_x0) <= 0.045):
                cl.append((x0, x1))
                placed = True
                break
        if not placed:
            col_clusters.append([(x0, x1)])

    col_clusters.sort(key=lambda cl: sum(p[0] for p in cl) / len(cl))
    col_centers = [
        sum((p[0] + p[1]) / 2.0 for p in cl) / len(cl) for cl in col_clusters
    ]
    col_x0s = [sum(p[0] for p in cl) / len(cl) for cl in col_clusters]
    num_cols = len(col_clusters)

    grid: List[List[Optional[Tuple[str, BoundingBox, float]]]] = []
    for row in block:
        aligned: List[Optional[Tuple[str, BoundingBox, float]]] = [None] * num_cols
        for txt, bb, conf in row:
            # Find best matching column by closest x0 + center distance
            xc = (bb.x0 + bb.x1) / 2.0
            best_ci = min(
                range(num_cols),
                key=lambda ci: abs(bb.x0 - col_x0s[ci]) * 0.7 + abs(xc - col_centers[ci]) * 0.3,
            )
            if aligned[best_ci] is None:
                aligned[best_ci] = (txt, bb, conf)
            else:
                prev_txt, prev_bb, prev_c = aligned[best_ci]  # type: ignore[misc]
                aligned[best_ci] = (
                    f"{prev_txt} {txt}".strip(),
                    BoundingBox.merge([prev_bb, bb]) or prev_bb,
                    min(prev_c, conf),
                )
        grid.append(aligned)
    return grid, col_centers


def _merge_multiline_rows(
    grid: List[List[Optional[Tuple[str, BoundingBox, float]]]]
) -> List[List[Optional[Tuple[str, BoundingBox, float]]]]:
    """
    Merge multiline analyte continuations (e.g., 'Glycated' on line 1,
    'Hemoglobin (HbA1c)' on line 2 just ~9pt below, with values on line 1 or line 2).
    """
    if len(grid) <= 1:
        return grid

    def _row_y_bounds(r: List[Optional[Tuple[str, BoundingBox, float]]]) -> Tuple[float, float]:
        bbs = [c[1] for c in r if c is not None]
        return min(b.y0 for b in bbs), max(b.y1 for b in bbs)

    def _non_empty_cols(r: List[Optional[Tuple[str, BoundingBox, float]]]) -> List[int]:
        return [i for i, c in enumerate(r) if c is not None and c[0].strip()]

    # Estimate typical inter-row distance across full rows (>=3 cells)
    full_ys = [_row_y_bounds(r)[0] for r in grid if len(_non_empty_cols(r)) >= 3]
    full_pitches = [full_ys[i + 1] - full_ys[i] for i in range(len(full_ys) - 1) if full_ys[i + 1] > full_ys[i]]
    med_row_pitch = sorted(full_pitches)[len(full_pitches) // 2] if full_pitches else 0.035

    merged: List[List[Optional[Tuple[str, BoundingBox, float]]]] = []
    i = 0
    while i < len(grid):
        curr = list(grid[i])
        if i + 1 < len(grid):
            nxt = grid[i + 1]
            curr_cols = _non_empty_cols(curr)
            nxt_cols = _non_empty_cols(nxt)
            _, curr_y1 = _row_y_bounds(curr)
            nxt_y0, _ = _row_y_bounds(nxt)
            v_gap = nxt_y0 - curr_y1

            # Case A: curr is full data row, nxt is a single-column text continuation right below it
            if len(curr_cols) >= 3 and len(nxt_cols) == 1 and v_gap <= med_row_pitch * 0.55:
                ci = nxt_cols[0]
                if curr[ci] is not None and nxt[ci] is not None:
                    c_txt, c_bb, c_conf = curr[ci]  # type: ignore[misc]
                    n_txt, n_bb, n_conf = nxt[ci]  # type: ignore[misc]
                    curr[ci] = (
                        f"{c_txt} {n_txt}".strip(),
                        BoundingBox.merge([c_bb, n_bb]) or c_bb,
                        min(c_conf, n_conf),
                    )
                    merged.append(curr)
                    i += 2
                    continue

            # Case B: curr is a single-column label line right above a full data row nxt
            if len(curr_cols) == 1 and len(nxt_cols) >= 3 and v_gap <= med_row_pitch * 0.55:
                ci = curr_cols[0]
                merged_row = list(nxt)
                if merged_row[ci] is not None and curr[ci] is not None:
                    c_txt, c_bb, c_conf = curr[ci]  # type: ignore[misc]
                    n_txt, n_bb, n_conf = merged_row[ci]  # type: ignore[misc]
                    merged_row[ci] = (
                        f"{c_txt} {n_txt}".strip(),
                        BoundingBox.merge([c_bb, n_bb]) or n_bb,
                        min(c_conf, n_conf),
                    )
                    merged.append(merged_row)
                    i += 2
                    continue
                if merged_row[ci] is None and curr[ci] is not None:
                    merged_row[ci] = curr[ci]
                    merged.append(merged_row)
                    i += 2
                    continue

        merged.append(curr)
        i += 1
    return merged


def _build_extracted_table(
    table_id: str,
    page_num: int,
    grid: List[List[Optional[Tuple[str, BoundingBox, float]]]],
    col_centers: List[float],
    bordered: bool,
    engine_name: str,
    model_version: str,
    use_supervised: bool = True,
) -> Optional[ExtractedTable]:
    if not grid:
        return None

    first_row_texts = [c[0] if c else "" for c in grid[0]]
    has_header = _is_header_band([c for c in grid[0] if c is not None])
    headers = first_row_texts if has_header else [f"col_{i}" for i in range(len(col_centers))]
    data_grid = grid[1:] if has_header else grid
    if not data_grid:
        return None

    body_text_rows = [[c[0] if c else "" for c in row] for row in data_grid]
    col_roles, col_scores = assign_table_column_roles(
        headers=headers,
        body_rows=body_text_rows,
        col_x_centers=col_centers,
        use_supervised=use_supervised,
    )

    table_rows: List[TableRow] = []
    all_boxes: List[BoundingBox] = []
    for r_idx, raw_row in enumerate(grid):
        is_hdr = has_header and r_idx == 0
        cells: List[TableCell] = []
        row_boxes: List[BoundingBox] = []
        for ci, item in enumerate(raw_row):
            txt = item[0] if item else ""
            bb = item[1] if item else None
            conf = item[2] if item else 1.0
            if bb:
                row_boxes.append(bb)
                all_boxes.append(bb)
            role: ColumnRole = col_roles.get(ci, "unknown")
            cells.append(
                TableCell(
                    row_index=r_idx,
                    col_index=ci,
                    text=txt,
                    bbox=bb,
                    confidence=conf,
                    role=role,
                    role_confidence=col_scores.get(ci, 0.0),
                )
            )
        table_rows.append(
            TableRow(
                row_index=r_idx,
                cells=cells,
                is_header=is_hdr,
                bbox=BoundingBox.merge(row_boxes),
            )
        )

    return ExtractedTable(
        table_id=table_id,
        page_number=page_num,
        bordered=bordered,
        headers=headers,
        column_roles=col_roles,
        column_role_scores=col_scores,
        rows=table_rows,
        bbox=BoundingBox.merge(all_boxes),
        engine=engine_name,
        model_version=model_version,
    )


def observations_from_table(
    table: ExtractedTable,
    *,
    document_id: str,
    patient_id: Optional[str],
    report_date: Optional[str],
    collection_date: Optional[str],
) -> List[VisionObservation]:
    """Convert a structured ExtractedTable into validated VisionObservations."""
    role_to_col: Dict[ColumnRole, int] = {}
    for ci, role in table.column_roles.items():
        if role != "unknown" and role not in role_to_col:
            role_to_col[role] = ci

    if "analyte" not in role_to_col or "result" not in role_to_col:
        return []

    observations: List[VisionObservation] = []
    for row in table.rows:
        if row.is_header:
            continue
        cells_by_col = {c.col_index: c for c in row.cells}
        ana_cell = cells_by_col.get(role_to_col["analyte"])
        res_cell = cells_by_col.get(role_to_col["result"])
        if ana_cell is None or not ana_cell.text.strip():
            continue

        raw_analyte = ana_cell.text.strip()
        # Reject header-like residue
        if any(k in raw_analyte.lower() for k in ("test name", "test / investigation", "reference interval", "observed result")):
            continue

        canonical_metric, _ = canonicalize_analyte(raw_analyte)
        raw_res_text = res_cell.text.strip() if res_cell else ""
        parsed = parse_result_cell(raw_res_text)

        unit_cell = cells_by_col.get(role_to_col["unit"]) if "unit" in role_to_col else None
        raw_unit = (unit_cell.text.strip() if unit_cell and unit_cell.text.strip() else parsed.extracted_inline_unit)
        orig_unit, norm_unit = normalize_unit(raw_unit)

        ref_cell = cells_by_col.get(role_to_col["reference_range"]) if "reference_range" in role_to_col else None
        ref_range = normalize_reference_range(ref_cell.text if ref_cell else None)

        flag_cell = cells_by_col.get(role_to_col["flag"]) if "flag" in role_to_col else None
        orig_flag, status_flag = normalize_flag(
            flag_cell.text if flag_cell else None,
            parsed.value_numeric,
            parsed.operator_symbol,
            parsed.qualitative_value,
            ref_range,
        )

        # Confidence combines cell OCR confidence + column-role confidence
        cell_confs = [
            c.confidence
            for c in row.cells
            if c.text.strip()
        ]
        min_cell_conf = min(cell_confs) if cell_confs else 0.5
        review_reasons: List[str] = []
        if parsed.is_missing:
            review_reasons.append("missing_or_unreadable_result")
        if min_cell_conf < 0.60:
            review_reasons.append("low_ocr_confidence")
        if parsed.value_numeric is not None and not orig_unit:
            review_reasons.append("missing_unit")

        result_conflicts = has_result_flag_conflict(parsed, orig_flag, ref_range)
        if result_conflicts:
            review_reasons.append("result_flag_conflict")

        needs_review = bool(review_reasons)
        ver_state = "needs_review" if needs_review else "unverified"
        excerpt = " | ".join(c.text.strip() for c in row.cells if c.text.strip())

        observations.append(
            VisionObservation(
                patient_id=patient_id,
                document_id=document_id,
                page_number=table.page_number,
                table_id=table.table_id,
                row_index=row.row_index,
                column_identifiers={
                    "headers": table.headers,
                    "roles": {str(k): v for k, v in table.column_roles.items()},
                },
                original_analyte_name=raw_analyte,
                canonical_metric=canonical_metric,
                exact_raw_result=parsed.exact_raw,
                value_numeric=None if result_conflicts else parsed.value_numeric,
                qualitative_value=parsed.qualitative_value,
                operator_symbol=parsed.operator_symbol,
                original_unit=orig_unit,
                normalized_unit=norm_unit,
                recorded_reference_range=ref_range,
                original_flag=orig_flag,
                status_flag=status_flag,
                collection_date=collection_date,
                report_date=report_date,
                source_excerpt=excerpt,
                bbox=row.bbox or res_cell.bbox if res_cell else ana_cell.bbox,
                extraction_engine=table.engine,
                model_version=table.model_version,
                confidence=round(min_cell_conf, 3),
                verification_state=ver_state,
                needs_review=needs_review,
                review_reasons=review_reasons,
            )
        )
    return observations


def _fallback_kv_observations(
    raw_text: str,
    page_num: int,
    page_conf: float,
    engine: str,
    model_version: str,
    document_id: str,
    patient_id: Optional[str],
    report_date: Optional[str],
    collection_date: Optional[str],
    existing_metrics: set[str],
) -> List[VisionObservation]:
    """Fallback key:value extraction for prose/non-tabular lines not captured inside tables."""
    kv_re = re.compile(
        r"^(?P<metric>[A-Za-z][A-Za-z0-9\s\(\)\-\./,%+]{1,56}?)\s*[:=]\s*"
        r"(?P<val>(?:<=|>=|<|>)?\s*[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?|negative|positive|pending|missing)\s*"
        r"(?P<unit>g/dL|g/L|mg/dL|mg/L|mmol/L|%|mIU/L|U/L|mEq/L|/uL|K/uL|ng/mL|mL/min(?:/1\.73\s*m2)?)?\s*"
        r"(?:\((?:Ref(?:erence)?[:\s]*)?(?P<ref>[^)]+)\))?$",
        re.I,
    )
    out: List[VisionObservation] = []
    for line in raw_text.splitlines():
        s = line.strip()
        if not s or "|" in s:
            continue
        m = kv_re.match(s)
        if not m:
            continue
        raw_m = m.group("metric").strip()
        if any(k in raw_m.lower() for k in ("patient", "date", "reported", "collected", "hospital", "lab")):
            continue
        canonical, _ = canonicalize_analyte(raw_m)
        if canonical in existing_metrics:
            continue
        parsed = parse_result_cell(m.group("val"))
        orig_u, norm_u = normalize_unit(m.group("unit"))
        ref = normalize_reference_range(m.group("ref"))
        orig_f, st_f = normalize_flag(None, parsed.value_numeric, parsed.operator_symbol, parsed.qualitative_value, ref)
        needs_rev = parsed.is_missing or page_conf < 0.6
        out.append(
            VisionObservation(
                patient_id=patient_id,
                document_id=document_id,
                page_number=page_num,
                table_id=None,
                row_index=None,
                column_identifiers={},
                original_analyte_name=raw_m,
                canonical_metric=canonical,
                exact_raw_result=parsed.exact_raw,
                value_numeric=parsed.value_numeric,
                qualitative_value=parsed.qualitative_value,
                operator_symbol=parsed.operator_symbol,
                original_unit=orig_u,
                normalized_unit=norm_u,
                recorded_reference_range=ref,
                original_flag=orig_f,
                status_flag=st_f,
                collection_date=collection_date,
                report_date=report_date,
                source_excerpt=s,
                bbox=None,
                extraction_engine=engine,
                model_version=model_version,
                confidence=round(page_conf, 3),
                verification_state="needs_review" if needs_rev else "unverified",
                needs_review=needs_rev,
            )
        )
    return out


class SpatialTableVisionEngine:
    """
    Table-first visual document engine using native PDF coordinates (pdfplumber)
    for digital pages and multi-pass OCR coordinates (Tesseract) for scanned pages.
    """

    name = "medras_spatial_table"
    model_version = "0.1.0"

    def __init__(self, use_supervised_roles: bool = True) -> None:
        self.use_supervised_roles = use_supervised_roles

    def is_available(self) -> bool:
        return True

    def read_document(
        self,
        file_path: Path | str,
        mime_type: str,
        *,
        document_id: str,
        patient_id: str | None = None,
    ) -> VisionDocumentResult:
        file_path = Path(file_path)
        pages: List[VisionPage] = []
        all_obs: List[VisionObservation] = []
        low_conf: List[str] = []
        retry_budget = iter(range(8))

        if mime_type == "application/pdf":
            with pdfplumber.open(file_path) as pdf:
                if len(pdf.pages) > MAX_PDF_PAGES:
                    raise ValueError("PDF exceeds the supported page count.")
                for idx, pdf_page in enumerate(pdf.pages):
                    page_num = idx + 1
                    raw_emb = (pdf_page.extract_text() or "").strip()
                    has_emb = len(raw_emb) >= 20
                    has_imgs = bool(pdf_page.images)
                    is_mixed = has_emb and has_imgs
                    bordered = len(pdf_page.rects) + len(pdf_page.lines) >= 4

                    ocr_image = None
                    if has_emb and not has_imgs:
                        tokens = _pdf_word_tokens(pdf_page)
                        p_conf = 0.98
                        p_eng = "medras_spatial_pdf"
                        pix_w = int(pdf_page.width)
                        pix_h = int(pdf_page.height)
                    else:
                        with closing(pdf_page_image(file_path, idx, dpi=300)) as img:
                            tokens, p_conf, ocr_eng, ocr_image = _ocr_word_tokens(img)
                            pix_w, pix_h = img.size
                        p_eng = f"medras_spatial+{ocr_eng}"

                    vp = self._process_page_tokens(
                        tokens=tokens,
                        page_num=page_num,
                        width=pix_w,
                        height=pix_h,
                        has_emb=has_emb,
                        has_imgs=has_imgs,
                        is_mixed=is_mixed,
                        bordered=bordered,
                        engine_name=p_eng,
                        page_conf=p_conf,
                        document_id=document_id,
                        patient_id=patient_id,
                        ocr_image=ocr_image,
                        retry_budget=retry_budget,
                    )
                    pages.append(vp)
                    all_obs.extend(vp.observations)
                    pdf_page.close()
        else:
            with Image.open(file_path) as origin:
                img = origin.convert("RGB")
            tokens, p_conf, ocr_eng, ocr_image = _ocr_word_tokens(img, target_long_edge=2000)
            vp = self._process_page_tokens(
                tokens=tokens,
                page_num=1,
                width=img.width,
                height=img.height,
                has_emb=False,
                has_imgs=True,
                is_mixed=False,
                bordered=False,
                engine_name=f"medras_spatial+{ocr_eng}",
                page_conf=p_conf,
                document_id=document_id,
                patient_id=patient_id,
                ocr_image=ocr_image,
                retry_budget=retry_budget,
            )
            pages.append(vp)
            all_obs.extend(vp.observations)

        for obs in all_obs:
            if obs.needs_review:
                low_conf.append(f"observation:{obs.original_analyte_name}={obs.exact_raw_result}")
        for vp in pages:
            if vp.confidence < 0.60:
                low_conf.append(f"page_{vp.page_number}:low_ocr_confidence")

        confs = [p.confidence for p in pages]
        overall_conf = round(sum(confs) / len(confs), 3) if confs else 0.0
        doc_rep_date = next((p.report_date for p in pages if p.report_date), None)
        doc_col_date = next((p.collection_date for p in pages if p.collection_date), None)

        if not all_obs and not any(p.raw_text.strip() for p in pages):
            status = "needs_review"
            stage = "FAILED"
        elif low_conf or overall_conf < 0.60:
            status = "needs_review"
            stage = "PARTIAL" if all_obs else "REVIEW_REQUIRED"
        else:
            status = "ready"
            stage = "READY"

        first_title = next(
            (ln.strip() for p in pages for ln in p.raw_text.splitlines() if len(ln.strip()) > 4),
            file_path.stem,
        )

        return VisionDocumentResult(
            document_id=document_id,
            patient_id=patient_id,
            document_type="lab_report" if all_obs else "clinical_document",
            title=first_title[:140],
            facility=None,
            report_date=doc_rep_date,
            collection_date=doc_col_date,
            page_count=len(pages),
            overall_confidence=overall_conf,
            status=status,
            processing_stage=stage,
            engine_used=self.name,
            model_version=self.model_version,
            extraction_version="3.0-vision",
            pages=pages,
            observations=all_obs,
            low_confidence_fields=low_conf,
        )

    def _process_page_tokens(
        self,
        *,
        tokens: List[WordToken],
        page_num: int,
        width: int,
        height: int,
        has_emb: bool,
        has_imgs: bool,
        is_mixed: bool,
        bordered: bool,
        engine_name: str,
        page_conf: float,
        document_id: str,
        patient_id: Optional[str],
        ocr_image: Optional[Image.Image],
        retry_budget: Iterator[int],
    ) -> VisionPage:
        bands = _group_tokens_into_bands(tokens)
        gap_thresh = 0.011 if (has_emb and not has_imgs) else 0.016
        bands_cells = [_band_to_cells(b, gap_thresh=gap_thresh) for b in bands]
        raw_text = "\n".join(" | ".join(c[0] for c in bc) for bc in bands_cells if bc)
        rep_date, col_date = extract_dates_from_text(raw_text)

        blocks = _segment_table_blocks(bands_cells)
        tables: List[ExtractedTable] = []
        observations: List[VisionObservation] = []

        for t_idx, block in enumerate(blocks, start=1):
            grid, col_centers = _align_block_columns(block)
            grid = _merge_multiline_rows(grid)
            tbl = _build_extracted_table(
                table_id=f"tbl-p{page_num}-{t_idx}",
                page_num=page_num,
                grid=grid,
                col_centers=col_centers,
                bordered=bordered,
                engine_name=engine_name,
                model_version=self.model_version,
                use_supervised=self.use_supervised_roles,
            )
            if tbl is not None:
                if ocr_image is not None:
                    _retry_unreadable_cells(tbl, ocr_image, retry_budget)
                tables.append(tbl)
                observations.extend(
                    observations_from_table(
                        tbl,
                        document_id=document_id,
                        patient_id=patient_id,
                        report_date=rep_date,
                        collection_date=col_date,
                    )
                )

        # Supplement with non-table key:value observations only for metrics not already extracted from tables
        seen_metrics = {o.canonical_metric for o in observations}
        observations.extend(
            _fallback_kv_observations(
                raw_text=raw_text,
                page_num=page_num,
                page_conf=page_conf,
                engine=engine_name,
                model_version=self.model_version,
                document_id=document_id,
                patient_id=patient_id,
                report_date=rep_date,
                collection_date=col_date,
                existing_metrics=seen_metrics,
            )
        )

        return VisionPage(
            page_number=page_num,
            width=width,
            height=height,
            has_embedded_text=has_emb,
            has_images=has_imgs,
            is_mixed_page=is_mixed,
            engine=engine_name,
            model_version=self.model_version,
            confidence=page_conf,
            raw_text=raw_text,
            report_date=rep_date,
            collection_date=col_date,
            tables=tables,
            observations=observations,
        )
