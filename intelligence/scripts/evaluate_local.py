#!/usr/bin/env python3
"""Measure the optional GGUF selector on synthetic multilingual quote selection."""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import resource
import sys
from pathlib import Path
from statistics import median
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from medras_intelligence import LlamaQuoteSelector


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gguf", type=Path)
    parser.add_argument("--gpu-layers", type=int, default=0)
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--output", type=Path, default=ROOT / "benchmarks/local_gguf.json")
    args = parser.parse_args()
    import llama_cpp

    cases = json.loads((ROOT / "datasets/gguf_probe.json").read_text(encoding="utf-8"))
    digest = hashlib.sha256()
    with args.gguf.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    start = perf_counter()
    selector = LlamaQuoteSelector(args.gguf, threads=args.threads, gpu_layers=args.gpu_layers)
    startup = perf_counter() - start
    rows = []
    for case in cases:
        start = perf_counter()
        selected = selector(case["query"], tuple(case["quotes"]))
        rows.append({"language": case["language"], "expected": case["expected"], "selected": selected,
                     "correct": case["expected"] == selected, "milliseconds": round((perf_counter() - start) * 1000, 3)})
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    report = {
        "synthetic": True, "platform": platform.platform(), "python": platform.python_version(),
        "llama_cpp_python": llama_cpp.__version__, "gpu_layers": args.gpu_layers, "threads": args.threads,
        "context": 2048, "weight_bytes": args.gguf.stat().st_size, "weight_sha256": digest.hexdigest(),
        "startup_seconds": round(startup, 3), "median_ms": median(row["milliseconds"] for row in rows),
        "process_peak_rss_bytes": rss if sys.platform == "darwin" else rss * 1024,
        "valid_selections": sum(row["selected"] is not None for row in rows),
        "correct": sum(row["correct"] for row in rows), "n": len(rows), "cases": rows,
        "by_language": {language: {"correct": sum(row["correct"] for row in rows if row["language"] == language),
                                   "n": sum(row["language"] == language for row in rows)}
                        for language in sorted({row["language"] for row in rows})},
    }
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f'{report["correct"]}/{report["n"]} correct; {report["median_ms"]:.1f} ms median; report {args.output.name}')


if __name__ == "__main__":
    main()
