import unittest

from kmtoolkit.car_info import decode, request, SENSORS, snapshot, report_lines, requests, consumption


class CarInfoTests(unittest.TestCase):
    def test_request_strings(self):
        self.assertEqual(request(0x0C), "010C")
        self.assertEqual(request(0x5C), "015C")
        with self.assertRaises(ValueError):
            request(0x99)

    def test_known_values(self):
        cases = {
            0x0C: ("41 0C 1A F8", "rpm", 1726.0),
            0x05: ("41 05 5A", "coolant", 50.0),
            0x0D: ("41 0D 50", "speed", 80.0),
            0x0F: ("41 0F 46", "intake", 30.0),
            0x5C: ("41 5C 64", "oil", 60.0),
            0x0B: ("41 0B 64", "map", 100.0),
            0x11: ("41 11 33", "throttle", 20.0),
            0x10: ("41 10 1A F8", "air", 69.0),
            0x42: ("41 42 39 D0", "voltage", 14.8),
            0x5E: ("41 5E 00 10", "fuel_rate", 0.8),
        }
        for pid, (reply, key, expected) in cases.items():
            out = decode(pid, reply)
            self.assertEqual(out["key"], key)
            self.assertEqual(out["value"], expected)
            self.assertFalse(out["vehicle_identified"])
            self.assertEqual(out["label"], SENSORS[pid].title)

    def test_wrong_pid_echo_is_rejected(self):
        with self.assertRaises(ValueError):
            decode(0x0C, "41 05 5A")

    def test_truncated_frame_is_rejected(self):
        with self.assertRaises(ValueError):
            decode(0x0C, "41 0C 1A")

    def test_negative_response_is_rejected(self):
        with self.assertRaises(ValueError):
            decode(0x0C, "7F 01 12")

    def test_non_hex_is_rejected(self):
        for reply in ("NO DATA", "SEARCHING...", "?"):
            with self.assertRaises(ValueError):
                decode(0x05, reply)

    def test_unknown_pid_is_rejected(self):
        with self.assertRaises(ValueError):
            decode(0x99, "41 99 00")

    def test_requests_are_fixed_and_well_formed(self):
        reqs = requests()
        self.assertEqual(len(reqs), len(SENSORS))
        self.assertTrue(all(r.startswith("01") and len(r) == 4 for r in reqs))
        self.assertIn("010C", reqs)

    def test_snapshot_decodes_present_and_tolerates_bad(self):
        report = snapshot({"0105": "41 05 5A", "010C": "41 0C 1A F8", "010D": "zzz"})
        self.assertEqual(report["schema"], "km.carinfo.snapshot/1")
        self.assertFalse(report["vehicle_identified"])
        by_key = {s["key"]: s["value"] for s in report["sensors"]}
        self.assertEqual(by_key["coolant"], 50.0)
        self.assertEqual(by_key["rpm"], 1726.0)
        self.assertIsNone(by_key["speed"])          # malformed reply -> not readable, not a crash
        self.assertEqual(len(report["sensors"]), 3)  # only the three present PIDs

    def test_snapshot_rejects_empty_or_nondict(self):
        for bad in ({}, {"09FF": "41 05 5A"}, "41 05 5A", None):
            with self.assertRaises(ValueError):
                snapshot(bad)

    def test_consumption_from_rate_and_speed(self):
        self.assertEqual(consumption(5.0, 100), 5.0)       # 5 L/h at 100 km/h -> 5 L/100km
        self.assertEqual(consumption(6.0, 60), 10.0)
        self.assertIsNone(consumption(0.8, 0))             # standing -> no meaningful value
        self.assertIsNone(consumption(None, 50))
        self.assertIsNone(consumption(5.0, None))

    def test_report_lines_format(self):
        report = snapshot({"0105": "41 05 5A", "010D": "zzz"})
        lines = report_lines(report)
        self.assertIn("Kühlmittel · 50 °C · OBD-II 01 05", lines)
        self.assertIn("Geschwindigkeit · nicht lesbar · OBD-II 01 0D", lines)


if __name__ == "__main__":
    unittest.main()
