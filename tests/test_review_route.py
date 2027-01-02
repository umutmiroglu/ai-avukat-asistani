import unittest
from itertools import product
from tools.review_route import route


class Routing(unittest.TestCase):
    def test_fail_closed(self):
        states = ["success", "failure", "skipped", "cancelled", "unknown", ""]
        for values in product(states, repeat=3):
            with self.subTest(statuses=values):
                result = route("abc123", *values)
                self.assertEqual(result["technical_status"] == "review_requested",
                                 all(s == "success" for s in values))
                self.assertEqual(result["revision"], "abc123")
                self.assertFalse(result["release_approved"])
                self.assertEqual(result["legal_status"], "not_assessed")

    def test_install_failure_is_not_a_failed_test(self):
        result = route("abc123", "success", "failure", "skipped")
        self.assertEqual(len(result["actions"]), 1)
        self.assertIn("environment owner", result["actions"][0])

    def test_success_without_revision_is_blocked(self):
        for revision in (None, "", " ", "unknown", " UNKNOWN "):
            with self.subTest(revision=revision):
                result = route(revision, "success", "success", "success")
                self.assertEqual(result["technical_status"], "blocked")
                self.assertIn("revision", result["actions"][0])
                self.assertFalse(result["release_approved"])
