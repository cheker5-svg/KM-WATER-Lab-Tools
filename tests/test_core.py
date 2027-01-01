import unittest
from waterlab_units import parse_value, normalize_record


def row(result="1", unit="mg/L", indicator="Trace analyte", **extra):
    return normalize_record(dict(result=result, unit=unit, indicator=indicator, **extra), row=4)


class ParseTests(unittest.TestCase):
    def test_exact_precision(self):
        for raw, expected in [("0,0720", "0.0720"), ("1.20", "1.20"), ("−0,5", "-0.5"), (0, "0"), ("=2", "2")]:
            with self.subTest(raw=raw):
                p, w = parse_value(raw)
                self.assertEqual((p["kind"], p["value"], w), ("exact", expected, []))

    def test_bounds_not_exact(self):
        for symbol, op, field in [("<", "lt", "upper"), ("≤", "le", "upper"), ("<=", "le", "upper"),
                                  (">", "gt", "lower"), ("≥", "ge", "lower"), (">=", "ge", "lower")]:
            p, w = parse_value(symbol + "0,07")
            self.assertEqual((p["kind"], p["operator"], p[field], p["value"], w),
                             ("bound", op, "0.07", None, []))

    def test_ranges(self):
        for raw in ["1,2–2,8", "1,2-2,8", "1,2 — 2,8"]:
            p, w = parse_value(raw)
            self.assertEqual((p["kind"], p["lower"], p["upper"], p["value"], w),
                             ("range", "1.2", "2.8", None, []))
        self.assertIn("range_reversed", parse_value("8-2")[1])
        self.assertEqual(parse_value("-3--1")[0]["upper"], "-1")

    def test_uncertainty(self):
        for raw in ["1,50 ± 0,10", "1.50+/-0.10"]:
            p, w = parse_value(raw)
            self.assertEqual((p["kind"], p["value"], p["uncertainty"], p["lower"], w),
                             ("uncertain", "1.50", "0.10", None, []))
        self.assertIn("uncertainty_negative", parse_value("1±-0.1")[1])

    def test_no_guessing(self):
        for raw in [None, "", "неизвестно", "ND", "не обнаружено", "1,2.3", "12 000", "NaN",
                    "Infinity", True, {}, "2±0.1 mg/L", "<0.2–0.5", "1e-4", "1"*257]:
            with self.subTest(raw=raw):
                p, w = parse_value(raw)
                self.assertEqual(p["kind"], "unknown")
                self.assertIsNone(p["value"])
                self.assertTrue(w)


class UnitTests(unittest.TestCase):
    def test_exact_volume_identity(self):
        r = row("<0,071", "мг/дм³", sample="synthetic")
        self.assertEqual(r["normalized"]["unit"], "mg/L")
        self.assertEqual(r["normalized"]["upper"], "0.071")
        self.assertEqual(r["original"]["unit"], "мг/дм³")
        self.assertEqual(r["provenance"]["row"], 4)
        self.assertIn("volume_identity_1L_equals_1dm3", r["provenance"]["transformations"])
        self.assertEqual(r["original"]["sample"], "synthetic")

    def test_oxygen_basis_retained(self):
        for unit in ["мгО₂/л", "mg O2/dm^3"]:
            r = row(unit=unit)
            self.assertEqual(r["normalized"]["unit"], "mg O2/L")
            self.assertEqual(r["normalized"]["basis"], "O2")

    def test_hardness_separate(self):
        for unit, canonical in [("°Ж", "°Ж"), ("°dH", "°dH"), ("°fH", "°fH"),
                                ("°eH", "°eH"), ("ммоль/л", "mmol/L"), ("mmol/dm3", "mmol/L")]:
            self.assertEqual(row(unit=unit)["normalized"]["unit"], canonical)
        self.assertIn("amount_basis_not_equivalent_hardness", row(unit="mmol/L")["warnings"])
        for generic in ["градусы", "degrees", "°", "град."]:
            r = row(unit=generic, indicator="Hardness", printed_limit="7(10)")
            self.assertIn("degree_scale_unspecified", r["warnings"])
            self.assertIsNone(r["normalized"]["unit"])

    def test_nitrogen_basis(self):
        for name, unit, want in [("Nitrate as N", "mg/L", "N"),
                                  ("Аммиак по азоту", "мг/л", "N"),
                                  ("Nitrate", "mg N/dm³", "N"),
                                  ("Ammonium as NH4+", "mg/L", "NH4"),
                                  ("Нитриты по NO₂", "мг/л", "NO2"),
                                  ("Nitrate", "mg NO3/L", "NO3")]:
            r = row("0,12", unit, name)
            self.assertEqual(r["normalized"]["basis"], want)
            self.assertEqual(r["normalized"]["value"], "0.12")
            self.assertFalse(r["warnings"])
        for name in ["Nitrate", "NH4", "аммоний"]:
            r = row(indicator=name)
            self.assertIn("nutrient_basis_unspecified", r["warnings"])
            self.assertIsNone(r["normalized"]["basis"])
        self.assertIn("basis_conflict", row(unit="mg NO3/L", indicator="Nitrate as N")["warnings"])
        self.assertIn("basis_conflict", row(indicator="Nitrate as NO3 and as N")["warnings"])

    def test_unknown_units(self):
        for u in ["Mg/L", "ppm", "mg/O2", "mg/mL", "mg/L?", "NTU?"]:
            self.assertIn("unit_unrecognized", row(unit=u)["warnings"])
        self.assertIn("unit_missing_or_invalid", row(unit=None)["warnings"])
        self.assertNotEqual(row(unit="NTU")["normalized"]["unit"], row(unit="FNU")["normalized"]["unit"])
        self.assertIn("numeric_float_input_use_string_for_exact_precision", row(result=1.2)["warnings"])
