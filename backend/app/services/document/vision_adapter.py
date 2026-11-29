"""Run the local spatial reader and preserve its table provenance."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from medras_vision import get_vision_capabilities, read_document

from app.core.config import get_settings


def get_vision_provider_status() -> dict[str, Any]:
    capabilities = get_vision_capabilities()["engines"]["spatial_table_v1"]
    enabled = get_settings().MEDRAS_VISION_ENABLED
    return {
        "enabled": enabled,
        "available": capabilities["available"],
        "mode": "medras_spatial_table" if enabled and capabilities["available"] else "disabled",
        "fallback_active": True,
        "fallback_engines": ["pdfplumber", "pdfium", "opencv_tesseract"],
    }


def reconstruct_tables(
    file_path: Path, mime_type: str, document_id: str, pages: list[dict[str, Any]],
) -> tuple[dict[int, list[dict[str, Any]]], bool]:
    if not get_settings().MEDRAS_VISION_ENABLED:
        return {}, False

    result = read_document(file_path, mime_type, document_id=document_id, engine="spatial_table")
    source_pages = {page["page_number"]: page for page in pages}
    observations: dict[int, list[dict[str, Any]]] = {}
    supported_tables = {
        observation.table_id for observation in result.observations
        if observation.table_id and observation.confidence >= 0.60
        and (observation.value_numeric is not None or observation.qualitative_value is not None)
    }
    for observation in result.observations:
        if observation.table_id not in supported_tables:
            continue
        record = observation.to_backend_observation()
        for field in ("table_id", "row_index", "column_identifiers", "review_reasons"):
            record.pop(field, None)
        if record["bbox_json"] is not None:
            record["bbox_json"] = json.dumps(record["bbox_json"])
        observations.setdefault(observation.page_number, []).append(record)

    for page in result.pages:
        if page.page_number not in observations:
            continue
        source_page = source_pages[page.page_number]
        source_page["tables"] = [
            [
                [
                    cells.get(index, "")
                    for index in range(len(table.headers))
                ]
                for row in table.rows
                for cells in [{cell.col_index: cell.text for cell in row.cells}]
            ]
            for table in page.tables
            if table.table_id in supported_tables
        ]
    return observations, bool(observations)
