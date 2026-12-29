import unittest
from pathlib import Path

from wt_myhangar import __version__
from wt_myhangar.core import whatsnew

ROOT = Path(__file__).parents[1]


class WhatsNewTest(unittest.TestCase):
    def test_reads_one_section(self):
        text = "## [2.0]\n\n### Added\n- **One** `x`\n  more\n- [two](u)\n\n## [1.0]\n- old\n"
        self.assertEqual(whatsnew.entries(text, "2.0"), ["One x more", "two"])
        self.assertEqual(whatsnew.entries(text, "9.9"), [])

    def test_headline_is_the_first_sentence(self):
        self.assertEqual(whatsnew.headline("One (e.g. this) thing. Then more."), "One (e.g. this) thing.")

    def test_shipped_copy_is_up_to_date(self):
        shipped = (ROOT / "wt_myhangar" / "assets" / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertEqual(shipped, (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"),
                         "cp CHANGELOG.md wt_myhangar/assets/")
        self.assertTrue(whatsnew.entries(shipped, __version__))
