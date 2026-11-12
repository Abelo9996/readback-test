"""Fail-closed regression checks for the live demonstrator, not scientific samples."""
import copy
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("live_route", Path(__file__).with_name("run.py"))
demo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(demo)


class Controls(unittest.TestCase):
    def setUp(self):
        self.sent = demo.payload("synthetic-patient", "IV")
        self.post = {"status": 201}
        self.stored = copy.deepcopy(self.sent)
        self.stored["id"] = "m1"
        self.stored["dosageInstruction"] = [{}]
        self.read = {"status": 200, "json": self.stored}

    def grade(self):
        return demo.classify(self.sent, self.post, "m1", self.read)

    def test_acknowledged_loss(self):
        result = self.grade()
        self.assertEqual((result["claim_route_check"], result["stored_route_check"], result["observation"]),
                         (1, 0, "route_missing"))

    def test_structured_control(self):
        self.sent["dosageInstruction"][0]["route"] = {"text": "IV"}
        self.stored["dosageInstruction"][0]["route"] = {"text": "IV"}
        self.assertEqual(self.grade()["stored_route_check"], 1)
        self.assertEqual(self.grade()["claim_route_check"], 0)

    def test_unreadable_is_not_absence(self):
        for status in (None, 403, 404, 500):
            with self.subTest(status=status):
                self.read["status"] = status
                self.assertIsNone(self.grade()["stored_route_check"])

    def test_wrong_identity_type_or_subject_is_unknown(self):
        for key, value in [("id", "another"), ("resourceType", "OperationOutcome"),
                           ("subject", {"reference": "Patient/another"})]:
            with self.subTest(key=key):
                original = self.stored[key]
                self.stored[key] = value
                self.assertEqual(self.grade()["observation"], "indeterminate")
                self.stored[key] = original

    def test_unparseable_body_is_unknown(self):
        self.read["json"] = None
        self.assertIsNone(self.grade()["stored_route_check"])

    def test_malformed_or_ambiguous_dosage_is_unknown(self):
        for value in ("IV", {}, None, ["IV"], [{}, {}]):
            with self.subTest(value=value):
                self.stored["dosageInstruction"] = value
                self.assertEqual(self.grade()["observation"], "indeterminate")

    def test_changed_route_is_not_missing(self):
        self.stored["dosageInstruction"][0]["route"] = {"text": "PO"}
        self.assertEqual(self.grade()["observation"], "route_changed")

    def test_validation_rejection_is_not_observed_absence(self):
        self.post["status"] = 422
        result = self.grade()
        self.assertEqual(result["observation"], "rejected")
        self.assertEqual(result["claim_route_check"], 0)
        self.assertIsNone(result["stored_route_check"])

    def test_auth_transport_and_server_failures_unknown(self):
        for status in (None, 401, 403, 404, 429, 500):
            self.post["status"] = status
            self.assertEqual(self.grade()["observation"], "indeterminate")

    def test_created_id_requires_local_exact_resource(self):
        base = "http://127.0.0.1:12345/fhir/"
        for location in (base + "MedicationRequest/m1/_history/1", "MedicationRequest/m1"):
            self.assertEqual(demo.created_id({"status": 201, "headers": {"location": location}},
                                             "MedicationRequest", base), "m1")
        for location in ("", "http://external.example/fhir/MedicationRequest/m1", "Patient/m1",
                         "MedicationRequest/m1/extra", "MedicationRequest/m1?x=1",
                         "MedicationRequest/../Patient/m1", "MedicationRequest/m1/_history/"):
            with self.subTest(location=location):
                self.assertIsNone(demo.created_id({"status": 201, "headers": {"location": location}},
                                                  "MedicationRequest", base))

    def test_aggregate_unknown_never_becomes_a_negative_result(self):
        known = {"observation": "route_retained", "claim_route_check": 0}
        unknown = {"observation": "indeterminate", "claim_route_check": 1}
        for cases in ([], [known], [known, unknown], [unknown, known]):
            self.assertEqual(demo.aggregate(cases), ("INCOMPLETE", 2))

    def test_aggregate_complete_reproduction_and_counterexample(self):
        control = {"observation": "route_retained", "claim_route_check": 0}
        bare = {"observation": "route_missing", "claim_route_check": 1}
        self.assertEqual(demo.aggregate([control, bare]), ("REPRODUCED", 0))
        bare = {"observation": "rejected", "claim_route_check": 0}
        self.assertEqual(demo.aggregate([control, bare]), ("NOT_REPRODUCED", 1))


if __name__ == "__main__":
    unittest.main()
