"""Verify reordered and multi-date synthetic tables against the running API."""
from __future__ import annotations

import argparse
import json
from datetime import date

from app.services.document.fixture_pdf import FixtureDocument
from assurance.checks import Client, expect
from assurance.fixtures import Fixture

REPORTS = {
    "right-aligned-results": [
        ("2026-11-19", [
            ("Serum Creatinine", "creatinine", "0.84", "mg/dL", "0.60 - 1.20", "NORMAL"),
            ("Serum Potassium", "potassium", "4.20", "mmol/L", "3.50 - 5.10", "NORMAL"),
            ("Uric Acid", "uric_acid", "6.32", "mg/dL", "2.40 - 5.70", "HIGH"),
        ]),
    ],
    "two-dated-panels": [
        ("2026-11-17", [
            ("Haemoglobin", "hemoglobin", "12.83", "g/dL", "12.0 - 16.0", "NORMAL"),
            ("Blood Urea Nitrogen (BUN)", "bun", "19.3", "mg/dL", "7.0 - 20.0", "NORMAL"),
        ]),
        ("2026-11-22", [
            ("Haemoglobin", "hemoglobin", "13.24", "g/dL", "12.0 - 16.0", "NORMAL"),
            ("Blood Urea", "blood_urea", "3.36e1", "mg/dL", "15 - 40", "NORMAL"),
        ]),
    ],
}


def verify(origin: str) -> dict:
    client = Client(origin.rstrip("/"), [])
    client.session()
    verified = []
    for layout, pages in REPORTS.items():
        with FixtureDocument() as document:
            for number, (reported_on, rows) in enumerate(pages, 1):
                page = document.new_page(width=790, height=612)
                page.insert_text((41, 46), f"SYNTHETIC INDEPENDENT PANEL {layout} - {number}", fontsize=15)
                page.insert_text((41, 81), f"Report date: {reported_on}", fontsize=12)
                headers = ("Examination", "", "Observed result", "Unit", "Reference range", "Flag")
                columns = (2, 5, 0, 3, 4) if layout == "right-aligned-results" else (0, 3, 4, 2, 5)
                for index, row in enumerate([headers, *rows]):
                    for x, column in zip((41, 205, 315, 526, 648), columns, strict=True):
                        page.insert_text((x, 132 + index * 38), row[column], fontsize=12,
                                         fontname="hebo" if index == 0 else "helv")
            payload = document.tobytes()

        fixture = Fixture(f"{layout}.pdf", "application/pdf", payload)
        upload = expect(client.api("/documents", "POST", upload=fixture), 201).json()
        document_id = upload["document_id"]
        path = f"/documents/{document_id}"
        try:
            details = expect(client.api(f"{path}/status"), 200).json()
            assert details["extraction_version"] == "3.0-vision", details["extraction_version"]
            observations = details["observations"]
            assert len(observations) == sum(len(rows) for _, rows in pages), observations
            actual = {(item["page_number"], item["canonical_metric"]): item for item in observations}
            assert expect(client.api(f"{path}/source"), 200).data == payload
            for number, (reported_on, rows) in enumerate(pages, 1):
                spoken_date = date.fromisoformat(reported_on).strftime("%d %B %Y")
                for name, metric, reading, unit, interval, flag in rows:
                    item = actual[number, metric]
                    actual_fields = (item["metric_name"], item["value_numeric"], item["value_text"],
                                     item["unit"], item["reference_range"], item["observed_date"],
                                     item["status_flag"])
                    assert actual_fields == (name, float(reading), reading, unit, interval,
                                             reported_on, flag.lower()), actual_fields
                    question = f"What did the lab record for my {name} on {spoken_date}?"
                    reply = client.api("/query", "POST", body={"question": question, "language": "en"})
                    answer = expect(reply, 200).json()
                    assert answer["grounded"] and f"{reading} {unit}" in answer["answer"], answer["answer"]
                    assert any(cite["document_id"] == document_id and cite["page"] == number
                               for cite in answer["citations"]), answer["citations"]
                    verified.append({"layout": layout, "metric": metric, "source_page": number})
        finally:
            expect(client.api(path, "DELETE"), 200)
    return {"fields": len(verified), "questions": len(verified), "verified": verified}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://localhost:3000")
    print(json.dumps(verify(parser.parse_args().url), indent=2))
