import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


def cli(*args, input=None):
    return subprocess.run([sys.executable, "-m", "waterlab_units", *args],
                          input=input, text=True, capture_output=True)


class CliTests(unittest.TestCase):
    def test_csv_example(self):
        got = cli("examples/synthetic.csv")
        self.assertEqual(got.returncode, 0, got.stderr)
        rows = json.loads(got.stdout)
        self.assertEqual(len(rows), 9)
        self.assertEqual(rows[0]["normalized"]["upper"], "0.042")
        self.assertEqual(rows[1]["normalized"]["kind"], "range")
        self.assertEqual(rows[-1]["normalized"]["kind"], "unknown")

    def test_json_strict_writes_all(self):
        got = cli("examples/synthetic.json", "--strict")
        self.assertEqual(got.returncode, 2, got.stderr)
        rows = json.loads(got.stdout)
        self.assertEqual(len(rows), 5)
        self.assertEqual(rows[0]["normalized"]["operator"], "ge")

    def test_semicolon_and_nested_csv(self):
        got = cli("-", "--input-format", "csv", "--delimiter", ";",
                  "--output-format", "csv", input="indicator;result;unit\n=TEST;0,03;мг/дм³\n")
        self.assertEqual(got.returncode, 0, got.stderr)
        rows = list(csv.DictReader(got.stdout.splitlines()))
        self.assertEqual(json.loads(rows[0]["original"])["indicator"], "=TEST")
        self.assertEqual(json.loads(rows[0]["normalized"])["value"], "0.03")

    def test_bad_inputs(self):
        for body in ['{"result":1}', '[{"result":NaN}]', '[{"result":1,"result":2}]']:
            got = cli("-", "--input-format", "json", input=body)
            self.assertEqual(got.returncode, 1)
        for body in ["indicator,result,unit\na,b\n", "indicator,result,unit,unit\na,b,c,d\n",
                     "indicator,result\na,b\n", "indicator,result,unit\na,b,c,d\n"]:
            self.assertEqual(cli("-", "--input-format", "csv", input=body).returncode, 1)

    def test_existing_file_not_overwritten(self):
        with tempfile.TemporaryDirectory() as d:
            output = Path(d) / "out.json"
            output.write_text("unchanged", encoding="utf-8")
            got = cli("examples/synthetic.csv", "-o", str(output))
            self.assertEqual(got.returncode, 1)
            self.assertEqual(output.read_text(encoding="utf-8"), "unchanged")
