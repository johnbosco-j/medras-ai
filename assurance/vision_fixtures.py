"""Independent synthetic table-reading fixtures for MEDRAS Vision acceptance."""
from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO


@dataclass(frozen=True)
class ExpectedTableField:
    metric: str
    label: str
    value: float
    unit: str
    report_date: str
    page: int
    reference_range: str
    flag: str


@dataclass(frozen=True)
class TableReadingFixture:
    name: str
    media_type: str
    contents: bytes
    page_count: int
    expected_fields: tuple[ExpectedTableField, ...]


_PREVIOUS = (
    ("Blood Urea", "15 - 40", "34.6", "mg/dL", "NORMAL"),
    ("Blood Urea Nitrogen (BUN)", "7.0 - 20.0", "16.8", "mg/dL", "NORMAL"),
    ("Creatinine", "0.60 - 1.20", "0.92", "mg/dL", "NORMAL"),
    ("Hemoglobin", "12.0 - 15.5", "11.8", "g/dL", "LOW"),
)
_PREVIOUS_CBC = (
    ("Glycated\nHemoglobin (HbA1c)", "4.0 - 5.6", "5.8", "%", "HIGH"),
    ("Platelet count", "150 - 450", "2.45E5", "/uL", "NORMAL"),
)
_CURRENT = (
    ("Blood Urea", "15 - 40", "42.1", "mg/dL", "HIGH"),
    ("Blood Urea Nitrogen (BUN)", "7.0 - 20.0", "19.5", "mg/dL", "NORMAL"),
    ("Creatinine", "0.60 - 1.20", "1.07", "mg/dL", "NORMAL"),
    ("Hemoglobin", "12.0 - 15.5", "13.2", "g/dL", "NORMAL"),
)
_CURRENT_CBC = (
    ("Glycated\nHemoglobin (HbA1c)", "4.0 - 5.6", "5.4", "%", "NORMAL"),
    ("Platelet count", "150 - 450", "2.61E5", "/uL", "NORMAL"),
)
_BORDERLESS = (
    ("15 - 40", "mg/dL", "37.4", "Blood Urea", "NORMAL"),
    ("7.0 - 20.0", "mg/dL", "17.9", "BUN", "NORMAL"),
    ("135 - 145", "mmol/L", "1.39e2", "Sodium", "NORMAL"),
    ("70 - 100", "mg/dL", "6.8e1", "Glucose", "LOW"),
)
_SCAN_PAGE_ONE = (
    ("Test name", "Result", "Reference interval", "Unit", "Flag"),
    ("Blood Urea", "35.8", "15 - 40", "mg/dL", "NORMAL"),
    ("BUN", "16.9", "7.0 - 20.0", "mg/dL", "NORMAL"),
)
_SCAN_PAGE_TWO = (
    ("Test name", "Result", "Reference interval", "Unit", "Flag"),
    ("Blood Urea", "40.7", "15 - 40", "mg/dL", "HIGH"),
    ("BUN", "19.1", "7.0 - 20.0", "mg/dL", "NORMAL"),
    ("Glycated\nHemoglobin (HbA1c)", "5.7", "4.0 - 5.6", "%", "HIGH"),
)
_PHOTO_ROWS = (
    ("Reference interval", "Observed result", "Unit", "Investigation", "Flag"),
    ("0.60 - 1.20", "1.02", "mg/dL", "Creatinine", "NORMAL"),
    ("15 - 40", "39.3", "mg/dL", "Blood Urea", "NORMAL"),
    ("7.0 - 20.0", "18.4", "mg/dL", "BUN", "NORMAL"),
)


def _expected(
    rows: tuple[tuple[str, ...], ...], date: str, page: int
) -> tuple[ExpectedTableField, ...]:
    fields = []
    for row in rows:
        label = row[0].replace("\n", " ")
        raw_range, raw_value, unit, flag = row[1], row[2], row[3], row[4]
        metric = {
            "blood urea": "blood_urea",
            "blood urea nitrogen (bun)": "bun",
            "bun": "bun",
            "creatinine": "creatinine",
            "hemoglobin": "hemoglobin",
            "glycated hemoglobin (hba1c)": "hba1c",
            "platelet count": "platelets",
            "sodium": "sodium",
            "glucose": "glucose",
        }[label.casefold()]
        fields.append(
            ExpectedTableField(
                metric=metric,
                label=label,
                value=float(raw_value),
                unit=unit,
                report_date=date,
                page=page,
                reference_range=raw_range,
                flag=flag,
            )
        )
    return tuple(fields)


def _page(
    page,
    title: str,
    date: str,
    tables: tuple[tuple[tuple[str, ...], tuple[tuple[str, ...], ...], bool], ...],
) -> None:
    page.insert_text((38, 40), title, fontname="helv", fontsize=13)
    page.insert_text((38, 61), f"Report date: {date}", fontname="helv", fontsize=10)
    y = 91
    for headers, rows, bordered in tables:
        xs = (38, 185, 302, 383, 485)
        row_height = 30
        all_rows = (headers,) + rows
        for row_index, row in enumerate(all_rows):
            height = row_height
            for col_index, cell in enumerate(row):
                lines = cell.splitlines() or [""]
                for line_index, line in enumerate(lines):
                    page.insert_text(
                        (xs[col_index], y + 13 + line_index * 9),
                        line,
                        fontname="cour",
                        fontsize=8.2,
                    )
                if bordered:
                    x1 = xs[col_index + 1] - 4 if col_index < 4 else 556
                    page.draw_rect(
                        (xs[col_index] - 2, y, x1, y + height),
                        color=(0.45, 0.45, 0.45),
                        width=0.35,
                    )
            y += height
        y += 14


def _native_pdf(
    pages: tuple[
        tuple[
            str,
            str,
            tuple[tuple[tuple[str, ...], tuple[tuple[str, ...], ...], bool], ...],
        ],
        ...,
    ],
) -> bytes:
    from backend.app.services.document import fixture_pdf

    with fixture_pdf.FixtureDocument() as document:
        for title, date, tables in pages:
            page = document.new_page(width=595, height=842)
            _page(page, title, date, tables)
        return document.tobytes()


def _scan_pdf(source: bytes) -> bytes:
    from backend.app.services.document import fixture_pdf
    from PIL import Image

    with fixture_pdf.InspectedDocument(source) as native:
        images = [page.render(scale=1.7) for page in native]
    with fixture_pdf.FixtureDocument() as scanned:
        for pixmap in images:
            image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
            encoded = BytesIO()
            image.save(encoded, format="JPEG", quality=88, optimize=True)
            page = scanned.new_page(width=595, height=842)
            page.insert_image(page.rect, stream=encoded.getvalue())
        return scanned.tobytes()


def _photo_jpeg(source: bytes) -> bytes:
    from backend.app.services.document import fixture_pdf
    from PIL import Image, ImageEnhance

    with fixture_pdf.InspectedDocument(source) as document:
        pixmap = document[0].render(scale=2.4)
    image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
    image = ImageEnhance.Contrast(image).enhance(0.91)
    image = image.rotate(0.8, expand=True, fillcolor=(242, 240, 234))
    output = BytesIO()
    image.save(output, format="JPEG", quality=91)
    return output.getvalue()


def table_reading_fixtures() -> dict[str, TableReadingFixture]:
    """Build unseen files; expected fields are authored below, never inferred from OCR output."""
    previous_headers = (
        "Test / investigation",
        "Reference interval",
        "Observed result",
        "Unit",
        "Flag",
    )
    current_headers = (
        "Reference interval",
        "Observed result",
        "Unit",
        "Investigation",
        "Flag",
    )
    history_contents = _native_pdf(
        (
            (
                "SYNTHETIC LAB REPORT - HISTORICAL PANEL",
                "02 Oct 2026",
                (
                    (previous_headers, _PREVIOUS, False),
                    (("Test name", "Result", "Reference interval", "Unit", "Flag"),
                     tuple(tuple(row[i] for i in (0, 2, 1, 3, 4)) for row in _PREVIOUS_CBC), True),
                ),
            ),
            (
                "SYNTHETIC LAB REPORT - CURRENT PANEL",
                "09 Nov 2026",
                (
                    (current_headers, tuple(tuple(row[i] for i in (1, 2, 3, 0, 4)) for row in _CURRENT), False),
                    (("Reference interval", "Result", "Unit", "Test name", "Flag"),
                     tuple(tuple(row[i] for i in (1, 2, 3, 0, 4)) for row in _CURRENT_CBC), False),
                ),
            ),
        )
    )
    history_expected = (
        *_expected(_PREVIOUS, "2026-10-02", 1),
        *_expected(
            _PREVIOUS_CBC,
            "2026-10-02",
            1,
        ),
        *_expected(
            _CURRENT,
            "2026-11-09",
            2,
        ),
        *_expected(
            _CURRENT_CBC,
            "2026-11-09",
            2,
        ),
    )

    borderless_rows = _BORDERLESS
    borderless_contents = _native_pdf(
        ((
            "SYNTHETIC BORDERLESS MULTI-COLUMN PANEL",
            "18 Nov 2026",
            ((
                ("Reference range", "Unit", "Measured value", "Examination", "Flag"),
                borderless_rows,
                False,
            ),),
        ),)
    )
    borderless_expected = _expected(
        tuple((row[3], row[0], row[2], row[1], row[4]) for row in borderless_rows),
        "2026-11-18",
        1,
    )

    scanned_native = _native_pdf(
        (
            (
                "SYNTHETIC SCANNED REPORT - PAGE ONE",
                "04 Sep 2026",
                ((_SCAN_PAGE_ONE[0], _SCAN_PAGE_ONE[1:], False),),
            ),
            (
                "SYNTHETIC SCANNED REPORT - PAGE TWO",
                "12 Nov 2026",
                ((_SCAN_PAGE_TWO[0], _SCAN_PAGE_TWO[1:], False),),
            ),
        )
    )
    scanned_expected = (
        *_expected(
            tuple(tuple(row[i] for i in (0, 2, 1, 3, 4)) for row in _SCAN_PAGE_ONE[1:]),
            "2026-09-04",
            1,
        ),
        *_expected(
            tuple(tuple(row[i] for i in (0, 2, 1, 3, 4)) for row in _SCAN_PAGE_TWO[1:]),
            "2026-11-12",
            2,
        ),
    )

    photo_native = _native_pdf(
        ((
            "SYNTHETIC PHOTO-STYLE LAB CAPTURE",
            "21 Nov 2026",
            ((_PHOTO_ROWS[0], _PHOTO_ROWS[1:], False),),
        ),)
    )
    photo_expected = _expected(
        tuple((row[3], row[0], row[1], row[2], row[4]) for row in _PHOTO_ROWS[1:]),
        "2026-11-21",
        1,
    )

    return {
        "renal_history": TableReadingFixture(
            "vision-renal-history.pdf",
            "application/pdf",
            history_contents,
            2,
            history_expected,
        ),
        "borderless_reordered": TableReadingFixture(
            "vision-borderless-reordered.pdf",
            "application/pdf",
            borderless_contents,
            1,
            borderless_expected,
        ),
        "scanned_multipage": TableReadingFixture(
            "vision-scanned-multipage.pdf",
            "application/pdf",
            _scan_pdf(scanned_native),
            2,
            scanned_expected,
        ),
        "photographed_table": TableReadingFixture(
            "vision-photo-style-table.jpg",
            "image/jpeg",
            _photo_jpeg(photo_native),
            1,
            photo_expected,
        ),
    }
