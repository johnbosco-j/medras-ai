from dataclasses import replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from io import BytesIO
import unittest

from medras_intelligence import (
    BillItem, Facility, LlamaQuoteSelector, Location, PassportField, Visit, analyze_bill,
    assess_document_quality, compare_bill_totals, distance_km, plan_appointments, predict_specialized,
    prepare_emergency_information, rank_appointment_date_candidates, rank_healthcare_facilities,
    screen_healthcare_message,
)
from test_core import ref


class BillingTests(unittest.TestCase):
    def test_tax_discount_and_rounding(self):
        line = BillItem("Consultation", ref("Consultation 1 × 99.995, discount 10, tax 9, stated 99"),
                        1, "99.995", 99, discount=10, tax_percent=10, tax_amount=9)
        result = analyze_bill([line], "93.50", total_source=ref("Total INR 93.50", span="total"),
                              bill_discount=10, bill_tax="4.50")
        self.assertEqual(result.calculated_total, Decimal("93.50"))
        self.assertEqual(result.issues, ())

    def test_discrepancies_link_sources_and_missing_nullifies_calculation(self):
        line = BillItem("Consultation", ref("Consultation 2 × 50, stated 150"), 2, 50, 150)
        missing = BillItem("Clean-up", ref("Clean-up 10", span="2"), None, 10, 10)
        declared = ref("Total 170", span="total")
        result = analyze_bill([line, missing], 170, total_source=declared)
        self.assertIsNone(result.calculated_total)
        self.assertEqual(result.stated_line_sum, Decimal(160))
        issues = {issue.code: issue for issue in result.issues}
        self.assertEqual(issues["line_total_mismatch"].sources, (line.source,))
        self.assertEqual(issues["declared_total_mismatch"].sources[-1], declared)
        self.assertIn("missing_quantity_or_unit_price", issues)

    def test_repeated_legitimate_service_ids(self):
        a = BillItem("Dressing", ref("Dressing × 1: 50"), 1, 50, 50, service_id="day-1")
        b = replace(a, source=ref(a.source.snippet, span="2"), service_id="day-2")
        self.assertFalse(analyze_bill([a, b]).issues)
        result = analyze_bill([a, replace(b, service_id="day-1")])
        self.assertEqual(result.issues[0].code, "potential_duplicate_review_service_dates")
        self.assertEqual(result.issues[0].sources, (a.source, b.source))

    def test_estimate_and_final_link_both_sources(self):
        a, b = ref("Estimate 800"), ref("Final 825", document="b")
        self.assertEqual(compare_bill_totals(800, 825, a, b).sources, (a, b))
        with self.assertRaises(ValueError):
            compare_bill_totals(800, 825, a, b, final_currency="USD")
        with self.assertRaises(ValueError):
            analyze_bill([], 100)


class ReachTests(unittest.TestCase):
    def test_facilities_and_distance(self):
        origin = Location(13.08, 80.27)
        clinics = [
            Facility("a", "Synthetic Clinic A", Location(13.085, 80.27), "", frozenset({"lab"}), True),
            Facility("b", "Synthetic Clinic B", Location(13.08, 80.28), "SYNTHETIC SEED", frozenset({"lab"}), None),
            Facility("c", "Synthetic Clinic C", Location(13.08, 80.29), "SYNTHETIC SEED", frozenset({"lab"}), True),
        ]
        found = rank_healthcare_facilities(origin, clinics, require_services=frozenset({"lab"}), require_wheelchair=True)
        self.assertEqual([item.facility.id for item in found], ["c"])
        self.assertAlmostEqual(distance_km(Location(0, 0), Location(0, 1)), 111.195, places=3)
        self.assertLess(distance_km(Location(0, 179.9), Location(0, -179.9)), 23)
        with self.assertRaises(ValueError):
            Location(float("nan"), 1)

    def test_route_optimizes_against_time_windows(self):
        start = datetime(2026, 12, 1, 8, tzinfo=timezone(timedelta(hours=5, minutes=30)))
        a = Visit("A", start, start + timedelta(minutes=90), 10)
        b = Visit("B", start, start + timedelta(minutes=20), 10)
        matrix = [[0, 5, 12], [5, 0, 18], [12, 18, 0]]
        result = plan_appointments([a, b], start, matrix)
        self.assertEqual([s.visit_id for s in result.stops], ["B", "A"])
        self.assertEqual(result.finished_at, start + timedelta(minutes=50))
        late = replace(b, latest=start + timedelta(minutes=10))
        self.assertEqual(plan_appointments([a, late], start, matrix).status, "infeasible")
        with self.assertRaises(ValueError):
            plan_appointments([a], start, [[0]])

    def test_route_uses_absolute_travel_time_at_clock_changes(self):
        from zoneinfo import ZoneInfo

        zone = ZoneInfo("America/New_York")
        origin = datetime(2026, 11, 1, 1, 55, tzinfo=zone)
        start = datetime(2026, 11, 1, 1, 10, tzinfo=zone, fold=1)
        visit = Visit("A", start, start + timedelta(minutes=5), 5)
        # Specify the closing time explicitly in the later repeated hour.
        visit = replace(visit, latest=visit.latest.replace(fold=1))
        route = plan_appointments([visit], origin, [[0, 10], [10, 0]])
        self.assertEqual(route.stops[0].arrival.fold, 1)
        self.assertEqual(route.stops[0].arrival.minute, 5)
        self.assertEqual(route.finished_at.fold, 1)
        self.assertEqual(route.finished_at.minute, 15)

    def test_emergency_information_requires_share_approval_and_scope(self):
        now = datetime(2027, 1, 15, tzinfo=timezone.utc)
        safe = PassportField("SYNTHETIC", "Confirmed sample detail", ref("Confirmed sample detail"), now, True)
        unsafe = replace(safe, share_approved=False)
        foreign = replace(safe, source=replace(safe.source, patient_id="foreign"))
        self.assertEqual(prepare_emergency_information("demo", [safe, unsafe, foreign]), (safe,))


class OptionalComponentTests(unittest.TestCase):
    def test_shield_indicators_and_no_network(self):
        result = screen_healthcare_message("Send your bank password to release your clinic refund https://test.example.invalid")
        self.assertEqual(result.status, "review")
        self.assertIn("credential_request", result.indicators)
        self.assertIn("link_present_unverified", result.indicators)
        self.assertNotIn("http", str(result))
        self.assertEqual(screen_healthcare_message("").status, "uncertain")
        mixed = screen_healthcare_message("No payment needed. Send your bank password for a clinic refund")
        self.assertIn("credential_request", mixed.indicators)

    def test_all_six_models_load(self):
        for task in ("intent", "document", "care", "shield", "date_candidate", "ambiguity"):
            with self.subTest(task=task):
                result = predict_specialized("follow-up appointment after breakfast", task)
                self.assertGreater(result.known_features, 0)
                self.assertAlmostEqual(sum(result.scores.values()), 1.0)
        with self.assertRaises(ValueError):
            predict_specialized("test", "unsupported")

    def test_date_model_returns_original_candidate_offsets(self):
        text = "Specimen collection date 24/02/2027\nFollow-up scheduled for 12/03/2027"
        ranked = rank_appointment_date_candidates(text)
        self.assertEqual(len(ranked), 2)
        self.assertEqual(ranked[0].text, "12/03/2027")
        for candidate in ranked:
            self.assertEqual(candidate.text, text[candidate.start:candidate.end])

    def test_local_adapter_fails_without_weights(self):
        with self.assertRaises(ValueError):
            LlamaQuoteSelector("/does-not-exist.gguf")

    def test_image_dark_image_and_exif_orientation(self):
        try:
            from PIL import Image, ImageDraw
        except ImportError:
            self.skipTest("image extra is not installed")
        result = assess_document_quality(Image.new("L", (720, 960), 12))
        self.assertIn("low_light", result.flags)
        self.assertIn("possible_blur_or_blank", result.flags)
        scan = Image.new("RGB", (900, 650), "white")
        draw = ImageDraw.Draw(scan)
        for row in range(20):
            draw.text((65, 30 + row * 20), "SYNTHETIC record, image test only", fill="black")
        exif = scan.getexif()
        exif[274] = 6
        payload = BytesIO()
        scan.save(payload, "JPEG", exif=exif)
        rotated = assess_document_quality(payload.getvalue())
        self.assertEqual((rotated.width, rotated.height), (650, 900))
        self.assertTrue(rotated.document_orientation_applied)
        with self.assertRaises(ValueError):
            assess_document_quality(b"invalid PNG")
