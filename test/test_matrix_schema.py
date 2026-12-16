"""Hostile tests for matrix input validation before shell interpolation."""

import json
import pathlib
import random
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from generate_install_matrix import generate
from matrix_schema import load_cases
sys.path.pop(0)


class MatrixSchemaTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.path = pathlib.Path(self.temporary.name) / "cases.jsonl"

    def tearDown(self):
        self.temporary.cleanup()

    def write(self, rows):
        cases = [{"id": f"case-{index:04d}", **row} for index, row in enumerate(rows, 1)]
        self.path.write_text("\n".join(json.dumps(row) for row in cases), encoding="utf-8")

    def test_accepts_generated_pairwise_and_random_cases(self):
        rows = generate(400)
        self.write(rows)
        loaded = load_cases(self.path)
        self.assertEqual(len(loaded), len(rows))
        self.assertEqual(loaded[0]["id"], "case-0001")

    def test_rejects_missing_extra_and_malformed_records(self):
        valid = generate(1)[0]
        for mutation, message in (
            (lambda row: row.pop("sun"), "missing fields"),
            (lambda row: row.update(extra="unexpected"), "unexpected fields"),
        ):
            row = valid.copy()
            mutation(row)
            self.write([row])
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                load_cases(self.path)
        self.path.write_text("{broken json", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "invalid JSON"):
            load_cases(self.path)

    def test_rejects_hostile_shell_values_before_the_runner_sees_them(self):
        rng = random.Random(20261216)
        tokens = ["; touch", "$(id)", "' ;", "\n", "../../"]
        payloads = [f"sol{rng.choice(tokens)} /tmp/pwned" for _ in range(64)]
        for value in payloads:
            row = generate(1)[0]
            row["sun"] = value
            self.write([row])
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "invalid sun"):
                load_cases(self.path)

    def test_rejects_wrong_expected_outcome_or_reason(self):
        row = next(item for item in generate(100) if item["expected"] == "success")
        row["expected"] = "failure"
        row["reason"] = "disk-too-small"
        self.write([row])
        with self.assertRaisesRegex(ValueError, "outcome/reason"):
            load_cases(self.path)

    def test_rejects_duplicate_ids_and_unknown_moon_bundles(self):
        rows = generate(2)
        rows[0]["id"] = "duplicate"
        rows[1]["id"] = "duplicate"
        self.write(rows)
        with self.assertRaisesRegex(ValueError, "duplicate case id"):
            load_cases(self.path)
        row = generate(1)[0]
        row["moons"] = "luna;touch /tmp/pwned"
        self.write([row])
        with self.assertRaisesRegex(ValueError, "invalid moons"):
            load_cases(self.path)


if __name__ == "__main__":
    unittest.main()
