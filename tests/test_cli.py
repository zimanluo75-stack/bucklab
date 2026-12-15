import csv
import io
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
COMMAND = [
    sys.executable, "-B", "-m", "bucklab",
    "--vin-v", "24", "--duty", "0.5", "--l-h", "50e-6", "--c-f", "100e-6", "--fs-hz", "100000",
]


class BuckCliTests(unittest.TestCase):
    def call_cli(self, *options):
        return subprocess.run(
            [*COMMAND, *options], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
            check=False, timeout=10,
        )

    def test_batch_is_ordered_and_json_fields_match_csv(self):
        opts = ("--r-ohm", "40", "20", "10")
        js = self.call_cli(*opts, "--format", "json")
        cv = self.call_cli(*opts, "--format", "csv")
        self.assertEqual(js.returncode, 0, js.stderr)
        self.assertEqual(cv.returncode, 0, cv.stderr)
        payload = json.loads(js.stdout)
        cases = payload["cases"]
        csv_cases = list(csv.DictReader(io.StringIO(cv.stdout)))
        self.assertEqual(payload["schema_version"], 1)
        self.assertEqual([c["mode"] for c in cases], ["DCM", "BOUNDARY", "CCM"])
        self.assertEqual([c["mode"] for c in csv_cases], ["DCM", "BOUNDARY", "CCM"])
        self.assertEqual(list(cases[0]), list(csv_cases[0]))
        self.assertAlmostEqual(cases[0]["output_voltage_v"], float(csv_cases[0]["output_voltage_v"]))

    def test_default_report(self):
        result = self.call_cli("--r-ohm", "10")
        self.assertEqual(result.returncode, 0, result.stderr)
        for snippet in ("ideal steady state", "CCM", "12 V", "0.015 V p-p"):
            self.assertIn(snippet, result.stdout)

    def test_rejected_batch_has_no_partial_report(self):
        result = self.call_cli("--r-ohm", "10", "-1", "--format", "json")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("r_ohm must be greater than 0", result.stderr)

    def test_checked_in_example_matches_cli(self):
        result = self.call_cli("--r-ohm", "10", "20", "40", "--format", "csv")
        self.assertEqual(result.returncode, 0, result.stderr)
        example = ROOT / "examples/boundary-cases.csv"
        expected = list(csv.DictReader(io.StringIO(example.read_text(encoding="utf-8"))))
        actual = list(csv.DictReader(io.StringIO(result.stdout)))
        self.assertEqual(len(actual), len(expected))
        for actual_row, expected_row in zip(actual, expected):
            self.assertEqual(list(actual_row), list(expected_row))
            for key, value in expected_row.items():
                with self.subTest(r=expected_row["r_ohm"], field=key):
                    if key in {"mode", "small_ripple_caution"}:
                        self.assertEqual(actual_row[key], value)
                    else:
                        expected_number = float(value)
                        self.assertAlmostEqual(float(actual_row[key]), expected_number,
                                               delta=max(1e-14, abs(expected_number) * 1e-12))


if __name__ == "__main__":
    unittest.main()
