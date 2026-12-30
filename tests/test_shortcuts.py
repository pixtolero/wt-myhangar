import re
import unittest
from pathlib import Path

try:
    from wt_myhangar.ui import shortcuts
except (ImportError, ValueError):       # pas de GTK
    shortcuts = None

UI = Path(__file__).parents[1] / "wt_myhangar" / "ui"


class AccessibleNamesTest(unittest.TestCase):
    def test_icon_buttons_are_named(self):
        """Un bouton à icône passe par `icon_button`, ou reçoit un nom juste après."""
        bare = re.compile(r"Gtk\.(Toggle|Menu)?Button\([^()]*icon_name=")
        for path in UI.glob("*.py"):
            source = path.read_text(encoding="utf-8")
            for match in bare.finditer(source):
                self.assertIn("name_widget(", source[match.start():match.start() + 900], path.name)


@unittest.skipIf(shortcuts is None, "GTK indisponible")
class NeighbourTest(unittest.TestCase):
    def test_wraps_around(self):
        keys = ["home", "grind", "farming"]
        self.assertEqual(shortcuts.neighbour(keys, "farming", 1), "home")
        self.assertEqual(shortcuts.neighbour(keys, "home", -1), "farming")
        self.assertEqual(shortcuts.neighbour(keys, "gone", 1), "home")
