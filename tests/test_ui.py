"""Tests d'interface : ignorés sans GTK ou sans écran."""
import unittest

try:
    from wt_myhangar.ui.gi_setup import Gdk, Gtk
    from wt_myhangar.ui.widgets import Combo
    # init_check() peut réussir sans écran : on exige un affichage réel avant de créer des widgets.
    DISPLAY = bool(Gtk.init_check()) and Gdk.Display.get_default() is not None
except (ImportError, ValueError):
    DISPLAY = False


@unittest.skipUnless(DISPLAY, "GTK ou écran indisponible")
class ComboTest(unittest.TestCase):
    def test_reloading_the_list_from_its_own_callback_does_not_loop(self):
        items = [("a", "A"), ("b", "B"), ("c", "C")]
        calls = []

        def chosen(key):
            calls.append(key)
            self.assertLess(len(calls), 5, "le choix se relance en boucle")
            combo.set_items(items, key)

        combo = Combo("x", items, "a", chosen)
        combo.set_selected(2)
        combo.set_selected(1)
        self.assertEqual(calls, ["c", "b"])


class TrayLayoutTest(unittest.TestCase):
    def test_layout_lists_the_entries(self):
        try:
            from wt_myhangar import tray
        except ImportError:
            self.skipTest("PyGObject indisponible")
        root = tray.layout([("Open", None), ("Quit", None)])
        self.assertEqual(root[0], 0)
        self.assertEqual([child.unpack()[0] for child in root[2]], [1, 2])
        self.assertEqual([child.unpack()[1]["label"] for child in root[2]], ["Open", "Quit"])
        self.assertEqual(tray.layout([("Open", None)], depth=0)[2], [])


if __name__ == "__main__":
    unittest.main()
