from PIL import Image
import pytest

from medras_vision.engines import spatial_table
from medras_vision.schema import BoundingBox


@pytest.mark.parametrize(
    ("readings", "expected"),
    [
        ([("5.7", 91), ("5.7", 82)], ("5.7", 0.82)),
        ([("5.7", 91), ("57", 88)], None),
        ([("%", 52), ("%", 51)], None),
    ],
)
def test_cell_crop_requires_matching_confident_reads(monkeypatch, readings, expected):
    outputs = iter(readings)

    def image_to_data(*args, **kwargs):
        text, confidence = next(outputs)
        return {"text": [text], "conf": [confidence]}

    monkeypatch.setattr(spatial_table.pytesseract, "image_to_data", image_to_data)
    image = Image.new("L", (96, 64), 255)
    bbox = BoundingBox(0.2, 0.3, 0.7, 0.6)
    assert spatial_table._read_cell_crop(image, bbox) == expected
