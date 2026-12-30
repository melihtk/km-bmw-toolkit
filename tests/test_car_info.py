import unittest

from kmtoolkit.car_info import decode, request, SENSORS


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


if __name__ == "__main__":
    unittest.main()
