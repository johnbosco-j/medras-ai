"""Truthful runtime capability, license, and hardware reporting for MEDRAS Vision."""
from __future__ import annotations

import importlib.util
import platform
import shutil
from typing import Any, Dict


def get_vision_capabilities() -> Dict[str, Any]:
    """Inspect installed visual document readers, accelerators, and licenses truthfully."""
    sys_name = platform.system()
    machine = platform.machine()
    is_apple_silicon = sys_name == "Darwin" and machine == "arm64"

    tess_cmd = shutil.which("tesseract")
    has_pytesseract = importlib.util.find_spec("pytesseract") is not None
    has_docling = importlib.util.find_spec("docling") is not None
    has_mlx_vlm = importlib.util.find_spec("mlx_vlm") is not None
    has_transformers = importlib.util.find_spec("transformers") is not None
    has_torch = importlib.util.find_spec("torch") is not None
    has_paddleocr = importlib.util.find_spec("paddleocr") is not None
    has_pdfplumber = importlib.util.find_spec("pdfplumber") is not None
    has_pdfium = importlib.util.find_spec("pypdfium2") is not None
    has_cv2 = importlib.util.find_spec("cv2") is not None

    return {
        "platform": {
            "system": sys_name,
            "machine": machine,
            "python_version": platform.python_version(),
            "apple_silicon": is_apple_silicon,
        },
        "engines": {
            "spatial_table_v1": {
                "available": has_pdfium and has_pdfplumber,
                "license": "MIT (MEDRAS Vision)",
                "weight_download_mb": 0,
                "cpu_compatible": True,
                "docker_ready": True,
                "notes": "2D word-coordinate grid reconstruction + multiline merge + supervised column-role classifier.",
            },
            "tesseract_ocr": {
                "available": bool(tess_cmd and has_pytesseract),
                "binary_path": tess_cmd,
                "license": "Apache-2.0",
                "cpu_compatible": True,
                "docker_ready": True,
            },
            "docling_tableformer": {
                "available": has_docling,
                "license": "MIT (Docling + TableFormer)",
                "weight_download_mb": 550,
                "cpu_compatible": True,
                "docker_ready": has_docling,
                "notes": "Requires Python >=3.10; downloads TableFormer/layout weights on first use unless cached.",
            },
            "granite_docling_258m": {
                "available": (is_apple_silicon and has_mlx_vlm) or (has_transformers and has_torch),
                "mlx_available": is_apple_silicon and has_mlx_vlm,
                "hf_transformers_available": has_transformers and has_torch,
                "license": "Apache-2.0 (ibm-granite/granite-docling-258M)",
                "weight_download_mb": 520,
                "cpu_compatible": has_transformers and has_torch,
                "docker_ready": False,
                "notes": "MLX runs on Apple Silicon macOS only (never Linux Docker); HF CPU inference is optional.",
            },
            "paddleocr_pp_structure": {
                "available": has_paddleocr,
                "license": "Apache-2.0",
                "cpu_compatible": True,
                "docker_ready": has_paddleocr,
            },
            "pdfplumber": {"available": has_pdfplumber},
            "opencv": {"available": has_cv2},
        },
    }
