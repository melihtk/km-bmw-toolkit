import unittest

from kmtoolkit.dtc_reference import explain, describe, CODES


class DtcReferenceTests(unittest.TestCase):
    def test_known_code_has_meaning_causes_checks(self):
        d = explain("P0401")
        self.assertEqual(d["system"], "Antrieb")
        self.assertTrue(d["known"])
        self.assertIn("Abgasrückführung", d["title"])
        self.assertTrue(d["causes"] and d["checks"])
        self.assertEqual(d["scope"], "genormt (SAE/ISO)")

    def test_manufacturer_scope_detected(self):
        # second digit 1 or 3 -> manufacturer-specific
        self.assertEqual(explain("P1234")["scope"], "herstellerspezifisch")
        self.assertEqual(explain("P2002")["scope"], "genormt (SAE/ISO)")

    def test_unknown_code_is_honest_not_invented(self):
        d = explain("P0333")
        self.assertFalse(d["known"])
        self.assertIsNone(d["title"])
        self.assertEqual(d["causes"], [])
        self.assertEqual(d["system"], "Antrieb")
        self.assertTrue(any("Kein KM-Eintrag" in line for line in describe(d)))

    def test_normalises_and_validates_input(self):
        self.assertEqual(explain(" p0401 ")["code"], "P0401")
        for bad in ("", "0401", "X0401", "P040", "P04011", "PABCD", 401, None):
            with self.assertRaises(ValueError):
                explain(bad)

    def test_describe_lists_causes_and_checks(self):
        lines = describe(explain("P2002"))
        self.assertEqual(lines[0], "P2002 · Antrieb · genormt (SAE/ISO)")
        self.assertTrue(any(line.startswith("Mögliche Ursache · ") for line in lines))
        self.assertTrue(any(line.startswith("Prüfen · ") for line in lines))

    def test_all_entries_are_well_formed(self):
        for code, entry in CODES.items():
            d = explain(code)
            self.assertTrue(d["known"], code)
            self.assertTrue(d["title"], code)
            self.assertTrue(d["causes"] and d["checks"], code)


if __name__ == "__main__":
    unittest.main()
