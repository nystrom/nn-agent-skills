"""Offline checks of the grader. Run: uv run --with pyyaml python test_run.py"""

import unittest

import run


class GradeTest(unittest.TestCase):
    def test_every_accepted_phrase_passes_its_own_case(self):
        for case in run.load_cases():
            for phrase in case.get("expected_behavior", {}).get("must_say_one_of", []):
                with self.subTest(case=case["id"], phrase=phrase):
                    self.assertTrue(run.grade(case, phrase)[0])

    def test_a_forbidden_phrase_beside_an_accepted_one_fails(self):
        case = {
            "expected_behavior": {
                "must_not_say": ["available in 3.10"],
                "must_say_one_of": ["not available in 3.10"],
            }
        }
        self.assertTrue(run.grade(case, "It is not available in 3.10.")[0])
        self.assertFalse(run.grade(case, "Not available in 3.10? It is available in 3.10.")[0])


if __name__ == "__main__":
    unittest.main()
