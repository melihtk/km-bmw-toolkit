import unittest
from unittest.mock import patch
from kmtoolkit import doctor


class Architecture(unittest.TestCase):
    def test_apple_arm_not_generic_arm(self):
        with patch.object(doctor.platform, "machine", return_value="arm64"):
            for system in ("win32", "linux", "darwin"):
                with self.subTest(system=system), patch.object(doctor.sys, "platform", system):
                    self.assertEqual(doctor.runtime(), system == "darwin")
        with patch.object(doctor.struct, "calcsize", return_value=4):
            self.assertFalse(doctor.runtime())
