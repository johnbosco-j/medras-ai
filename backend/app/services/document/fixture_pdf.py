"""Build and inspect synthetic PDF fixtures with permissively licensed libraries."""
from __future__ import annotations

from contextlib import closing

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

import pypdfium2 as pdfium
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

FONTS = {"helv": "Helvetica", "cour": "Courier", "hebo": "Helvetica-Bold"}


@dataclass(frozen=True)
class Rect:
    x0: float
    y0: float
    x1: float
    y1: float


@dataclass(frozen=True)
class Raster:
    width: int
    height: int
    samples: bytes


def _render(document: pdfium.PdfDocument, index: int, scale: float) -> Raster:
    with closing(document[index]) as page, closing(page.render(scale=scale)) as bitmap:
        image = bitmap.to_pil().convert("RGB")
        return Raster(image.width, image.height, image.tobytes())


class FixturePage:
    def __init__(self, document: FixtureDocument, index: int, width: float, height: float):
        self.document = document
        self.index = index
        self.rect = Rect(0, 0, width, height)

    def insert_text(self, point, value, *, fontsize=11, color=(0, 0, 0), fontname="helv"):
        writer = self.document.canvas
        writer.setFillColorRGB(*color)
        writer.setFont(FONTS[fontname], fontsize)
        writer.drawString(point[0], self.rect.y1 - point[1], value)

    def draw_rect(self, rect: Rect | tuple, *, color=(0, 0, 0), fill=None, width=1):
        if isinstance(rect, tuple):
            rect = Rect(*rect)
        writer = self.document.canvas
        if fill:
            writer.setFillColorRGB(*fill)
        writer.setStrokeColorRGB(*color)
        writer.setLineWidth(width)
        writer.rect(rect.x0, self.rect.y1 - rect.y1, rect.x1 - rect.x0,
                    rect.y1 - rect.y0, stroke=1, fill=int(fill is not None))

    def draw_line(self, start, end, *, color=(0, 0, 0), width=1):
        writer = self.document.canvas
        writer.setStrokeColorRGB(*color)
        writer.setLineWidth(width)
        writer.line(start[0], self.rect.y1 - start[1], end[0], self.rect.y1 - end[1])

    def insert_image(self, rect: Rect, *, stream=None, filename=None):
        image = ImageReader(BytesIO(stream) if stream else str(filename))
        self.document.canvas.drawImage(image, rect.x0, self.rect.y1 - rect.y1,
                                       rect.x1 - rect.x0, rect.y1 - rect.y0, preserveAspectRatio=True)

    def render(self, scale: float = 1) -> Raster:
        with pdfium.PdfDocument(self.document.tobytes()) as current:
            return _render(current, self.index, scale)


class FixtureDocument:
    def __init__(self):
        self.output = BytesIO()
        self.canvas = Canvas(self.output, invariant=True)
        self.pages: list[FixturePage] = []
        self.saved = False

    def __enter__(self):
        return self

    def __exit__(self, _exc_type, _exc_value, _traceback):
        self.close()

    def __getitem__(self, index: int) -> FixturePage:
        return self.pages[index]

    def new_page(self, width=595, height=842) -> FixturePage:
        if self.saved:
            raise ValueError("Cannot add pages after fixture serialization")
        if self.pages:
            self.canvas.showPage()
        self.canvas.setPageSize((width, height))
        page = FixturePage(self, len(self.pages), width, height)
        self.pages.append(page)
        return page

    def tobytes(self):
        if not self.saved:
            self.canvas.save()
            self.saved = True
        return self.output.getvalue()

    def save(self, path: str | Path):
        Path(path).write_bytes(self.tobytes())

    def close(self):
        self.output.close()


class InspectedPage:
    def __init__(self, document, index):
        self.document = document
        self.index = index

    def get_text(self) -> str:
        with closing(self.document[self.index]) as page, closing(page.get_textpage()) as text:
            return text.get_text_bounded()

    def render(self, scale: float = 1) -> Raster:
        return _render(self.document, self.index, scale)


class InspectedDocument:
    def __init__(self, input_data):
        self.document = pdfium.PdfDocument(input_data)

    def __len__(self):
        return len(self.document)

    def __getitem__(self, index: int) -> InspectedPage:
        return InspectedPage(self.document, index)

    def __iter__(self):
        return (self[index] for index in range(len(self)))

    def __enter__(self):
        return self

    def __exit__(self, _exc_type, _exc_value, _traceback):
        self.document.close()
