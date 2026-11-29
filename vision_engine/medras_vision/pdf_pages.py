"""Bounded PDF rasterization for local document readers."""
from contextlib import closing
from typing import Iterator, Tuple

import pypdfium2 as pdfium
from PIL import Image

MAX_PDF_PAGES = 40


def _render_page(document: pdfium.PdfDocument, index: int, dpi: int) -> Image.Image:
    with closing(document[index]) as page:
        width, height = page.get_size()
        if min(width, height) <= 0 or max(width, height) > 10000:
            raise ValueError("PDF page dimensions exceed the supported reader limits.")
        scale = min(dpi / 72, (16_000_000 / (width * height)) ** 0.5)
        with closing(page.render(scale=scale)) as bitmap:
            return bitmap.to_pil().convert("RGB")


def pdf_page_image(file_path, index: int, dpi: int) -> Image.Image:
    with pdfium.PdfDocument(file_path) as document:
        if len(document) > MAX_PDF_PAGES:
            raise ValueError("PDF exceeds the supported page count.")
        return _render_page(document, index, dpi)


def render_pdf_pages(file_path, dpi: int) -> Iterator[Tuple[int, Image.Image]]:
    with pdfium.PdfDocument(file_path) as document:
        if len(document) > MAX_PDF_PAGES:
            raise ValueError("PDF exceeds the supported page count.")
        for index in range(len(document)):
            yield index + 1, _render_page(document, index, dpi)
