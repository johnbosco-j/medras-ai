"""Auditable bill arithmetic using explicit monetary inputs."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Sequence

from .evidence import SourceRef
from .medical import Numeric, decimal_number
from .nlp import words

CENT = Decimal("0.01")


def _money(value: Numeric) -> Decimal:
    return decimal_number(value).quantize(CENT, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class BillItem:
    description: str
    source: SourceRef
    quantity: Numeric | None
    unit_price: Numeric | None
    stated_total: Numeric | None
    discount: Numeric = 0
    tax_amount: Numeric | None = None
    tax_percent: Numeric | None = None
    service_id: str | None = None


@dataclass(frozen=True)
class BillIssue:
    code: str
    sources: tuple[SourceRef, ...]
    expected: Decimal | None = None
    recorded: Decimal | None = None


@dataclass(frozen=True)
class BillAnalysis:
    calculated_total: Decimal | None
    stated_line_sum: Decimal | None
    declared_total: Decimal | None
    issues: tuple[BillIssue, ...]
    currency: str


def analyze_bill(items: Sequence[BillItem], declared_total: Numeric | None = None, *,
                 total_source: SourceRef | None = None, currency: str = "INR",
                 bill_discount: Numeric = 0, bill_tax: Numeric = 0) -> BillAnalysis:
    from re import fullmatch

    if not fullmatch(r"[A-Z]{3}", currency):
        raise ValueError("currency must be an ISO-style uppercase currency code")
    if declared_total is not None and total_source is None:
        raise ValueError("declared total requires provenance")
    refs = tuple(item.source for item in items)
    identities = {(ref.patient_id, ref.document_id) for ref in refs + ((total_source,) if total_source else ())}
    if len(identities) > 1:
        raise ValueError("bill inputs must belong to one patient/document")

    issues: list[BillIssue] = []
    group: dict[tuple, list[SourceRef]] = defaultdict(list)
    service_groups: dict[tuple, list[SourceRef]] = defaultdict(list)
    stated = []
    calculated = []
    for item in items:
        source = (item.source,)
        amount = _money(item.stated_total) if item.stated_total is not None else None
        if amount is None:
            issues.append(BillIssue("missing_line_total", source))
        else:
            stated.append(amount)
        if item.quantity is None or item.unit_price is None:
            issues.append(BillIssue("missing_quantity_or_unit_price", source))
            continue
        quantity, price = map(decimal_number, (item.quantity, item.unit_price))
        discount = _money(item.discount)
        if quantity <= 0 or price < 0 or not 0 <= discount <= quantity * price:
            issues.append(BillIssue("unsupported_credit_or_invalid_line", source))
            continue
        base = _money(quantity * price - discount)
        stated_tax = _money(item.tax_amount) if item.tax_amount is not None else None
        rate = decimal_number(item.tax_percent) if item.tax_percent is not None else None
        if rate is not None and not 0 <= rate <= 100 or stated_tax is not None and stated_tax < 0:
            issues.append(BillIssue("invalid_tax", source))
            continue
        tax = _money(base * rate / 100) if rate is not None else stated_tax or Decimal(0)
        if stated_tax is not None and stated_tax != tax:
            issues.append(BillIssue("line_tax_mismatch", source, tax, stated_tax))
        expected = base + tax
        calculated.append(expected)
        if amount is not None and expected != amount:
            issues.append(BillIssue("line_total_mismatch", source, expected, amount))
        description = tuple(words(item.description))
        key = (description, quantity, price, discount, tax, amount)
        if description and amount is not None:
            (service_groups if item.service_id else group)[(key, item.service_id)].append(item.source)

    for collection in (group, service_groups):
        for sources in collection.values():
            if len(sources) > 1:
                issues.append(BillIssue("potential_duplicate_review_service_dates", tuple(sources)))

    discount, tax = map(_money, (bill_discount, bill_tax))
    if discount < 0 or tax < 0:
        raise ValueError("bill-level discount and tax must be nonnegative")
    total = sum(calculated, Decimal(0)) - discount + tax if items and len(calculated) == len(items) else None
    line_sum = sum(stated, Decimal(0)) - discount + tax if items and len(stated) == len(items) else None
    declared = _money(declared_total) if declared_total is not None else None
    if declared is not None and line_sum is not None and line_sum != declared:
        issues.append(BillIssue("declared_total_mismatch", refs + (total_source,), line_sum, declared))
    if declared is not None and total is not None and total != declared and total != line_sum:
        issues.append(BillIssue("calculated_total_differs", refs + (total_source,), total, declared))
    return BillAnalysis(total, line_sum, declared, tuple(issues), currency)


def compare_bill_totals(estimate: Numeric, final: Numeric, estimate_source: SourceRef,
                        final_source: SourceRef, *, estimate_currency: str = "INR",
                        final_currency: str = "INR") -> BillIssue:
    if (estimate_source.patient_id != final_source.patient_id or estimate_currency != final_currency):
        raise ValueError("comparison requires one patient and currency")
    original, current = _money(estimate), _money(final)
    return BillIssue("estimate_final_difference" if original != current else "estimate_final_match",
                     (estimate_source, final_source), original, current)
