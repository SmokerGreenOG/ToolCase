"""Tests for _protect.py — maker attribution constant under MIT."""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import unittest


class TestProtect(unittest.TestCase):
    """Test the attribution constant module."""

    def test_maker_exported(self) -> None:
        """MAKER should be exported from _protect."""
        import _protect

        self.assertTrue(hasattr(_protect, "MAKER"))
        self.assertEqual(_protect.MAKER, "SmokerGreenOG")

    def test_protect_imports_cleanly(self) -> None:
        """_protect should import without errors."""
        try:
            import _protect

            self.assertIsNotNone(_protect)
        except Exception as e:
            self.fail(f"_protect import failed: {e}")

    def test_no_tamper_enforcement(self) -> None:
        """MIT allows modification: the module must not enforce a hash or exit."""
        import _protect

        self.assertFalse(hasattr(_protect, "_EXPECTED_HASH"))
        self.assertFalse(hasattr(_protect, "sys"))
        self.assertEqual(_protect.__all__, ["MAKER"])


if __name__ == "__main__":
    unittest.main()
