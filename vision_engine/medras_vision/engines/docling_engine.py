"""
IBM Docling (TableFormer accurate mode) and Granite-Docling 258M (MLX / HF) adapters
for MEDRAS Vision.
"""
from __future__ import annotations

import importlib.util
import platform
import re
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image

from medras_vision.cell_classifier import assign_table_column_roles
from medras_vision.engines.spatial_table import observations_from_table
from medras_vision.pdf_pages import render_pdf_pages
from medras_vision.schema import (
    BoundingBox,
    ColumnRole,
    ExtractedTable,
    TableCell,
    TableRow,
    VisionDocumentResult,
    VisionObservation,
    VisionPage,
)
from medras_vision.validation import extract_dates_from_text


class _HTMLTableParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.tables: List[List[List[str]]] = []
        self._cur_table: Optional[List[List[str]]] = None
        self._cur_row: Optional[List[str]] = None
        self._cur_cell: Optional[List[str]] = None

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        t = tag.lower()
        if t == "table":
            self._cur_table = []
        elif t == "tr" and self._cur_table is not None:
            self._cur_row = []
        elif t in ("td", "th") and self._cur_row is not None:
            self._cur_cell = []

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in ("td", "th") and self._cur_cell is not None and self._cur_row is not None:
            self._cur_row.append(re.sub(r"\s+", " ", "".join(self._cur_cell)).strip())
            self._cur_cell = None
        elif t == "tr" and self._cur_row is not None and self._cur_table is not None:
            if any(c for c in self._cur_row):
                self._cur_table.append(self._cur_row)
            self._cur_row = None
        elif t == "table" and self._cur_table is not None:
            if self._cur_table:
                self.tables.append(self._cur_table)
            self._cur_table = None

    def handle_data(self, data: str) -> None:
        if self._cur_cell is not None:
            self._cur_cell.append(data)


def parse_html_tables(html: str) -> List[List[List[str]]]:
    parser = _HTMLTableParser()
    parser.feed(html or "")
    return parser.tables


def parse_doctags_tables(doctags: str) -> List[List[List[str]]]:
    """Parse DocTags <otsl>...</otsl> table blocks emitted by Granite-Docling 258M."""
    tables: List[List[List[str]]] = []
    for block in re.findall(r"<otsl>(.*?)</otsl>", doctags or "", re.S | re.I):
        rows: List[List[str]] = []
        for raw_row in re.split(r"<nl>", block, flags=re.I):
            cells = re.findall(r"<(?:fcel|ched|rhed|srow)>(.*?)(?=<(?:fcel|ched|rhed|srow|ecel|lcel|ucel|xcel)>|$)", raw_row, re.S | re.I)
            cleaned = [re.sub(r"<[^>]+>", " ", c).strip() for c in cells]
            if any(cleaned):
                rows.append(cleaned)
        if rows:
            tables.append(rows)
    return tables


def _grid_to_extracted_table(
    rows_text: List[List[str]],
    *,
    table_id: str,
    page_num: int,
    engine_name: str,
    model_version: str,
    bbox: Optional[BoundingBox] = None,
) -> Optional[ExtractedTable]:
    if not rows_text:
        return None
    max_cols = max(len(r) for r in rows_text)
    if max_cols < 2:
        return None
    padded = [r + [""] * (max_cols - len(r)) for r in rows_text]
    headers = padded[0]
    body = padded[1:] if len(padded) > 1 else padded
    col_x_centers = [(i + 0.5) / max_cols for i in range(max_cols)]
    col_roles, col_scores = assign_table_column_roles(
        headers=headers,
        body_rows=body,
        col_x_centers=col_x_centers,
        use_supervised=True,
    )

    table_rows: List[TableRow] = []
    for r_idx, r_cells in enumerate(padded):
        is_hdr = r_idx == 0 and len(padded) > 1
        t_cells = [
            TableCell(
                row_index=r_idx,
                col_index=c_idx,
                text=txt,
                bbox=bbox,
                confidence=0.90,
                role=col_roles.get(c_idx, "unknown"),
                role_confidence=col_scores.get(c_idx, 0.0),
            )
            for c_idx, txt in enumerate(r_cells)
        ]
        table_rows.append(TableRow(row_index=r_idx, cells=t_cells, is_header=is_hdr, bbox=bbox))

    return ExtractedTable(
        table_id=table_id,
        page_number=page_num,
        bordered=True,
        headers=headers,
        column_roles=col_roles,
        column_role_scores=col_scores,
        rows=table_rows,
        bbox=bbox,
        engine=engine_name,
        model_version=model_version,
    )


class DoclingTableFormerEngine:
    """IBM Docling with TableFormer (accurate mode) document reader."""

    name = "docling_tableformer"
    model_version = "docling-2.x-accurate"

    def __init__(self, artifacts_path: Optional[str] = None) -> None:
        self.artifacts_path = artifacts_path
        self._converter: Any = None

    def is_available(self) -> bool:
        return importlib.util.find_spec("docling") is not None

    def _get_converter(self) -> Any:
        if self._converter is not None:
            return self._converter
        from docling.datamodel.base_models import InputFormat
        from docling.datamodel.pipeline_options import PdfPipelineOptions, TableFormerMode
        from docling.document_converter import DocumentConverter, ImageFormatOption, PdfFormatOption

        pdf_opts = PdfPipelineOptions(do_table_structure=True, do_ocr=True)
        pdf_opts.table_structure_options.mode = TableFormerMode.ACCURATE
        if self.artifacts_path:
            pdf_opts.artifacts_path = self.artifacts_path

        img_opts = PdfPipelineOptions(do_table_structure=True, do_ocr=True)
        img_opts.table_structure_options.mode = TableFormerMode.ACCURATE
        if self.artifacts_path:
            img_opts.artifacts_path = self.artifacts_path

        self._converter = DocumentConverter(
            format_options={
                InputFormat.PDF: PdfFormatOption(pipeline_options=pdf_opts),
                InputFormat.IMAGE: ImageFormatOption(pipeline_options=img_opts),
            }
        )
        return self._converter

    def read_document(
        self,
        file_path: Path,
        mime_type: str,
        *,
        document_id: str,
        patient_id: str | None = None,
    ) -> VisionDocumentResult:
        conv = self._get_converter()
        res = conv.convert(str(file_path))
        doc = res.document
        md_text = doc.export_to_markdown()

        page_count = len(doc.pages) if getattr(doc, "pages", None) else 1
        page_texts: Dict[int, str] = {}
        for p_no in range(1, page_count + 1):
            try:
                page_texts[p_no] = doc.export_to_markdown(page_no=p_no)
            except Exception:
                page_texts[p_no] = md_text if p_no == 1 else ""

        tables_by_page: Dict[int, List[ExtractedTable]] = {p: [] for p in range(1, page_count + 1)}
        for idx, tbl in enumerate(getattr(doc, "tables", []) or [], start=1):
            p_no = 1
            bbox_obj: Optional[BoundingBox] = None
            if getattr(tbl, "prov", None):
                prov0 = tbl.prov[0]
                p_no = int(getattr(prov0, "page_no", 1) or 1)
                if getattr(prov0, "bbox", None) and p_no in doc.pages:
                    psize = doc.pages[p_no].size
                    b = prov0.bbox
                    pw = max(1.0, float(psize.width))
                    ph = max(1.0, float(psize.height))
                    # Docling bottom-left or top-left coords -> normalize conservatively
                    bbox_obj = BoundingBox(
                        x0=min(1.0, max(0.0, float(b.l) / pw)),
                        y0=min(1.0, max(0.0, 1.0 - float(b.t) / ph)),
                        x1=min(1.0, max(0.0, float(b.r) / pw)),
                        y1=min(1.0, max(0.0, 1.0 - float(b.b) / ph)),
                    )
            try:
                df = tbl.export_to_dataframe(doc=doc)
                rows_text = [list(map(str, df.columns.tolist()))] + [
                    [str(v) for v in row] for row in df.values.tolist()
                ]
            except Exception:
                html = tbl.export_to_html(doc=doc)
                parsed_html = parse_html_tables(html)
                rows_text = parsed_html[0] if parsed_html else []

            ext_tbl = _grid_to_extracted_table(
                rows_text,
                table_id=f"docling-tbl-{idx}",
                page_num=p_no,
                engine_name=self.name,
                model_version=self.model_version,
                bbox=bbox_obj,
            )
            if ext_tbl:
                tables_by_page.setdefault(p_no, []).append(ext_tbl)

        pages: List[VisionPage] = []
        all_obs: List[VisionObservation] = []
        for p_no in range(1, page_count + 1):
            p_txt = page_texts.get(p_no, "")
            rep_d, col_d = extract_dates_from_text(p_txt)
            p_obs: List[VisionObservation] = []
            for ext_tbl in tables_by_page.get(p_no, []):
                p_obs.extend(
                    observations_from_table(
                        ext_tbl,
                        document_id=document_id,
                        patient_id=patient_id,
                        report_date=rep_d,
                        collection_date=col_d,
                    )
                )
            all_obs.extend(p_obs)
            pages.append(
                VisionPage(
                    page_number=p_no,
                    width=0,
                    height=0,
                    has_embedded_text=mime_type == "application/pdf",
                    has_images=mime_type != "application/pdf",
                    is_mixed_page=False,
                    engine=self.name,
                    model_version=self.model_version,
                    confidence=0.92 if p_obs else 0.70,
                    raw_text=p_txt,
                    report_date=rep_d,
                    collection_date=col_d,
                    tables=tables_by_page.get(p_no, []),
                    observations=p_obs,
                )
            )

        doc_rep = next((p.report_date for p in pages if p.report_date), None)
        doc_col = next((p.collection_date for p in pages if p.collection_date), None)
        return VisionDocumentResult(
            document_id=document_id,
            patient_id=patient_id,
            document_type="lab_report" if all_obs else "clinical_document",
            title=file_path.stem,
            facility=None,
            report_date=doc_rep,
            collection_date=doc_col,
            page_count=len(pages),
            overall_confidence=0.92 if all_obs else 0.65,
            status="ready" if all_obs else "needs_review",
            processing_stage="READY" if all_obs else "REVIEW_REQUIRED",
            engine_used=self.name,
            model_version=self.model_version,
            extraction_version="3.0-docling",
            pages=pages,
            observations=all_obs,
        )


class GraniteDoclingEngine:
    """
    IBM Granite-Docling 258M direct visual document converter.
    Uses Apple Silicon MLX (`ibm-granite/granite-docling-258M-mlx`) on macOS arm64
    when `mlx_vlm` is installed, or Hugging Face Transformers CPU/MPS otherwise.
    """

    name = "granite_docling_258m"
    model_version = "ibm-granite/granite-docling-258M-mlx"

    def __init__(self, model_id: Optional[str] = None) -> None:
        self.is_apple_silicon = platform.system() == "Darwin" and platform.machine() == "arm64"
        self.model_id = model_id or (
            "ibm-granite/granite-docling-258M-mlx"
            if self.is_apple_silicon and importlib.util.find_spec("mlx_vlm") is not None
            else "ibm-granite/granite-docling-258M"
        )
        self.model_version = self.model_id
        self._mlx_loaded: Any = None

    def is_available(self) -> bool:
        if self.is_apple_silicon and importlib.util.find_spec("mlx_vlm") is not None:
            return True
        return (
            importlib.util.find_spec("transformers") is not None
            and importlib.util.find_spec("torch") is not None
        )

    def _infer_page_doctags_mlx(self, image_path: Path) -> str:
        from mlx_vlm import generate, load
        from mlx_vlm.prompt_utils import apply_chat_template

        if self._mlx_loaded is None:
            model, processor = load(self.model_id)
            self._mlx_loaded = (model, processor)
        model, processor = self._mlx_loaded

        prompt = apply_chat_template(
            processor,
            model.config,
            "Convert this page to docling.",
            num_images=1,
        )
        out = generate(model, processor, prompt, [str(image_path)], max_tokens=2048, temp=0.0, verbose=False)
        return out.text if hasattr(out, "text") else str(out)

    def read_document(
        self,
        file_path: Path,
        mime_type: str,
        *,
        document_id: str,
        patient_id: str | None = None,
    ) -> VisionDocumentResult:
        import tempfile

        if mime_type == "application/pdf":
            page_images = render_pdf_pages(file_path, dpi=200)
        else:
            with Image.open(file_path) as image:
                page_images = iter([(1, image.convert("RGB"))])

        pages: List[VisionPage] = []
        all_obs: List[VisionObservation] = []
        with tempfile.TemporaryDirectory() as tmpdir:
            for p_no, img in page_images:
                img_path = Path(tmpdir) / f"page_{p_no}.png"
                img.save(str(img_path), format="PNG")
                doctags = self._infer_page_doctags_mlx(img_path)
                plain = re.sub(r"<[^>]+>", " ", doctags)
                plain = re.sub(r"\s+", " ", plain).strip()
                rep_d, col_d = extract_dates_from_text(plain)

                # Extract tables from DocTags <otsl> or HTML <table>
                raw_tables = parse_doctags_tables(doctags) or parse_html_tables(doctags)
                ext_tables: List[ExtractedTable] = []
                p_obs: List[VisionObservation] = []
                for t_idx, r_grid in enumerate(raw_tables, start=1):
                    et = _grid_to_extracted_table(
                        r_grid,
                        table_id=f"granite-tbl-p{p_no}-{t_idx}",
                        page_num=p_no,
                        engine_name=self.name,
                        model_version=self.model_version,
                    )
                    if et:
                        ext_tables.append(et)
                        p_obs.extend(
                            observations_from_table(
                                et,
                                document_id=document_id,
                                patient_id=patient_id,
                                report_date=rep_d,
                                collection_date=col_d,
                            )
                        )
                all_obs.extend(p_obs)
                pages.append(
                    VisionPage(
                        page_number=p_no,
                        width=img.width,
                        height=img.height,
                        has_embedded_text=False,
                        has_images=True,
                        is_mixed_page=False,
                        engine=self.name,
                        model_version=self.model_version,
                        confidence=0.88 if p_obs else 0.65,
                        raw_text=plain,
                        report_date=rep_d,
                        collection_date=col_d,
                        tables=ext_tables,
                        observations=p_obs,
                        doctags=doctags,
                    )
                )

        doc_rep = next((p.report_date for p in pages if p.report_date), None)
        doc_col = next((p.collection_date for p in pages if p.collection_date), None)
        return VisionDocumentResult(
            document_id=document_id,
            patient_id=patient_id,
            document_type="lab_report" if all_obs else "clinical_document",
            title=file_path.stem,
            facility=None,
            report_date=doc_rep,
            collection_date=doc_col,
            page_count=len(pages),
            overall_confidence=0.88 if all_obs else 0.65,
            status="ready" if all_obs else "needs_review",
            processing_stage="READY" if all_obs else "REVIEW_REQUIRED",
            engine_used=self.name,
            model_version=self.model_version,
            extraction_version="3.0-granite-docling",
            pages=pages,
            observations=all_obs,
        )
