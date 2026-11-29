"""Runnable MEDRAS Vision inference example."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from medras_vision import get_vision_capabilities, read_document


def main() -> None:
    print("=== MEDRAS Vision Capabilities ===")
    print(json.dumps(get_vision_capabilities(), indent=2))

    if len(sys.argv) < 2:
        print("\nUsage: python scripts/demo_vision.py <path-to-pdf-or-image> [engine]")
        return

    file_path = Path(sys.argv[1])
    engine = sys.argv[2] if len(sys.argv) > 2 else "auto"
    mime = "application/pdf" if file_path.suffix.lower() == ".pdf" else "image/jpeg"

    res = read_document(file_path, mime_type=mime, document_id="demo-doc", patient_id="DEMO-001", engine=engine)
    print(f"\n=== Extracted {len(res.observations)} observations via {res.engine_used} ({res.latency_ms} ms) ===")
    for obs in res.observations:
        print(
            f"p.{obs.page_number} | {obs.canonical_metric} ({obs.original_analyte_name}): "
            f"{obs.exact_raw_result} {obs.original_unit or ''} | ref={obs.recorded_reference_range} | "
            f"flag={obs.status_flag} | date={obs.report_date} | review={obs.needs_review}"
        )


if __name__ == "__main__":
    main()
