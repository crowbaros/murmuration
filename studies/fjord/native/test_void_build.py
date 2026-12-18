import unittest

import void_runtime


class RuntimeContract(unittest.TestCase):
    def test_required_glibc_is_the_highest_symbol_version(self):
        info = "Name: GLIBC_2.35\nName: GLIBC_2.39\nName: GLIBC_2.34"
        self.assertEqual(void_runtime.required_glibc(info), (2, 39))

    def test_newer_glibc_symbols_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "needs glibc 2.44"):
            void_runtime.check_glibc(
                void_runtime.version("2.44"), void_runtime.version("2.41")
            )

    def test_equal_glibc_versions_are_allowed(self):
        void_runtime.check_glibc(
            void_runtime.version("2.41"), void_runtime.version("2.41")
        )

    def test_unversioned_binary_has_no_glibc_requirement(self):
        self.assertIsNone(void_runtime.required_glibc("no version section"))


if __name__ == "__main__":
    unittest.main()
