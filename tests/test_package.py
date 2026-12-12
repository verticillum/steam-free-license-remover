import unittest

import steam_free_license_remover


class PackageTest(unittest.TestCase):
    def test_has_version(self):
        self.assertRegex(steam_free_license_remover.__version__, r"^\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
