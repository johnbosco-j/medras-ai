"""Local scan quality heuristics on a bounded thumbnail."""
from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from PIL.Image import Image
else:
    Image = Any


@dataclass(frozen=True)
class DocumentQuality:
    width: int
    height: int
    luminance: float
    contrast: float
    edge_strength: float
    document_orientation_applied: bool
    flags: tuple[str, ...]
    suggestions: tuple[str, ...]


def assess_document_quality(image: bytes | Image) -> DocumentQuality:
    from PIL import Image, ImageOps, ImageStat, UnidentifiedImageError

    if isinstance(image, bytes) and len(image) > 20 * 1024 * 1024:
        raise ValueError("image exceeds 20 MiB")
    try:
        opened = Image.open(BytesIO(image), formats=("PNG", "JPEG")) if isinstance(image, bytes) else image
        try:
            if opened.width * opened.height > 25_000_000 or min(opened.size) < 3:
                raise ValueError("image dimensions outside supported limits")
            orientation = opened.getexif().get(274, 1)
            gray = ImageOps.exif_transpose(opened).convert("L")
        finally:
            if isinstance(image, bytes):
                opened.close()
    except (OSError, Image.DecompressionBombError, UnidentifiedImageError) as error:
        raise ValueError("invalid or oversized PNG/JPEG") from error

    width, height = gray.size
    gray.thumbnail((384, 384))
    lum = ImageStat.Stat(gray)
    w, h = gray.size
    pixels = gray.load()
    area = max(1, (w - 2) * (h - 2))
    gradient = sum((4 * pixels[x, y] - pixels[x+1, y] - pixels[x-1, y]
                    - pixels[x, y+1] - pixels[x, y-1]) ** 2
                   for y in range(1, h - 1) for x in range(1, w - 1)) / area
    border = ([pixels[x, y] for y in (0, h - 1) for x in range(w)]
              + [pixels[x, y] for x in (0, w - 1) for y in range(h)])
    dark_border_fraction = sum(pixel < 95 for pixel in border) / len(border)
    flags = []
    if min(width, height) < 600:
        flags.append("low_resolution")
    if lum.mean[0] < 75:
        flags.append("low_light")
    if lum.stddev[0] < 13:
        flags.append("low_contrast")
    if gradient < 40:
        flags.append("possible_blur_or_blank")
    if 0.08 < dark_border_fraction < 0.6:
        flags.append("possible_clipped_edges")
    if orientation in (2, 3, 4, 5, 6, 7, 8):
        flags.append("exif_orientation_corrected")
    elif width > height * 1.2:
        flags.append("verify_landscape_orientation")
    suggestions = {
        "low_resolution": "Move closer while keeping the page edges visible.",
        "low_light": "Use brighter, even light.",
        "low_contrast": "Use a plain background and reduce glare or shadows.",
        "possible_blur_or_blank": "Hold the camera still and focus on the print.",
        "possible_clipped_edges": "Check that all four corners and margins are visible.",
        "exif_orientation_corrected": "Check the displayed orientation before reviewing extracted fields.",
        "verify_landscape_orientation": "Check that the text is upright.",
    }
    return DocumentQuality(width, height, lum.mean[0], lum.stddev[0], gradient,
                           "exif_orientation_corrected" in flags, tuple(flags),
                           tuple(suggestions[flag] for flag in flags))
