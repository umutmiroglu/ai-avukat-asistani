"""Offline decision checks. Run with python -m unittest discover -s tests -p test_decision_inputs.py -v."""
import unittest
from moduller.computable_law.api_computable_law import _dava_gec


class DecisionInputs(unittest.TestCase):
    nodes = [
        dict(id="D1", soru="First?", evet="D2", hayir="N"),
        dict(id="D2", soru="Second?", evet="Y", hayir="N"),
    ]
    leaves = [{"id": "Y"}, {"id": "N"}]

    def run_case(self, answers):
        return _dava_gec(self.nodes, self.leaves, answers)

    def test_ambiguous_input_does_not_choose_a_branch(self):
        for value in ("bilmiyorum", "", " ", None, False, 0, {}, [], "maybe"):
            with self.subTest(value=value):
                result = self.run_case({"D1": "evet", "D2": value})
                self.assertFalse(result["tamamlandi"])
                self.assertIsNone(result["sonuc"])
                self.assertEqual(result["mevcut_dugum"]["id"], "D2")
                self.assertEqual(result["hata"], "invalid_answer")
                self.assertEqual([s["dugum_id"] for s in result["gecilen_yol"]], ["D1"])

    def test_missing_answer_waits_without_error(self):
        result = self.run_case({})
        self.assertEqual(result["mevcut_dugum"]["id"], "D1")
        self.assertFalse(result["tamamlandi"])
        self.assertNotIn("hata", result)

    def test_explicit_answers(self):
        for value, expected in [(" EVET ", "Y"), ("evet", "Y"), ("hayir", "N"), ("Hayır", "N")]:
            with self.subTest(value=value):
                result = self.run_case({"D1": "evet", "D2": value})
                self.assertTrue(result["tamamlandi"])
                self.assertEqual(result["sonuc"]["id"], expected)
