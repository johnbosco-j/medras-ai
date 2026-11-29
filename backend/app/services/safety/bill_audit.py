"""
Deterministic medical bill arithmetic verification & duplicate line-item screening.
Flags mathematical inconsistencies or duplicates for human review — never accuses fraud.
"""
from __future__ import annotations

from collections import Counter
from typing import Any, Dict, List


def audit_bill_items(items: List[Dict[str, Any]], stated_total: float | None = None) -> Dict[str, Any]:
    """Deterministically verify line-item arithmetic and repeated entries."""
    computed_sum = 0.0
    line_mismatches: List[Dict[str, Any]] = []
    seen_counts = Counter()

    for idx, item in enumerate(items):
        desc = str(item.get("description", "")).strip()
        qty = float(item.get("quantity", 1.0) or 1.0)
        unit_price = float(item.get("unit_price", 0.0) or 0.0)
        line_total = float(item.get("line_total", 0.0) or 0.0)
        expected = round(qty * unit_price, 2)
        computed_sum += line_total
        seen_counts[(desc.lower(), round(line_total, 2))] += 1

        if abs(expected - line_total) > 0.05:
            line_mismatches.append(
                {
                    "index": idx,
                    "description": desc,
                    "expected_line_total": expected,
                    "stated_line_total": line_total,
                    "difference": round(line_total - expected, 2),
                }
            )

    duplicates = [
        {"description": desc, "line_total": total, "count": count}
        for (desc, total), count in seen_counts.items()
        if count > 1
    ]

    computed_sum = round(computed_sum, 2)
    total_mismatch = None
    if stated_total is not None and abs(computed_sum - stated_total) > 0.05:
        total_mismatch = {
            "computed_sum": computed_sum,
            "stated_total": round(stated_total, 2),
            "difference": round(stated_total - computed_sum, 2),
        }

    needs_review = bool(line_mismatches or duplicates or total_mismatch)
    return {
        "computed_sum": computed_sum,
        "stated_total": stated_total,
        "line_mismatches": line_mismatches,
        "duplicate_candidates": duplicates,
        "total_mismatch": total_mismatch,
        "needs_review": needs_review,
        "notice": (
            "Deterministic arithmetic review flagged discrepancies or repeated line items. "
            "Please ask the hospital billing desk for an itemized clarification."
            if needs_review
            else "All parsed line items and totals match arithmetically."
        ),
    }
