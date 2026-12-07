import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Copies(unittest.TestCase):
    """Skills are installed one folder at a time, so each ships its own copy of the lib/ modules it uses."""

    def test_every_copy_matches_lib(self):
        for source in sorted((ROOT / "lib").glob("*.py")):
            copies = [p for pattern in (f"skills/*/scripts/{source.name}", f"*/skills/*/scripts/{source.name}")
                      for p in ROOT.glob(pattern)]
            self.assertTrue(copies, f"no skill uses lib/{source.name}")
            for copy in copies:
                self.assertEqual(copy.read_text(), source.read_text(), f"{copy} differs from lib/{source.name}: cp it again")


if __name__ == "__main__":
    unittest.main()
