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


class ModsPagesTest(unittest.TestCase):
    def test_mods_pages_do_not_use_the_game_mode(self):
        try:
            from wt_myhangar.ui import mods_page
            from wt_myhangar.ui.widgets import Page
        except (ImportError, ValueError):
            self.skipTest("PyGObject indisponible")
        self.assertTrue(Page.uses_mode)
        for page in (mods_page.SoundModsPage, mods_page.LocalizationPage, mods_page.SightsPage):
            self.assertFalse(page.uses_mode, page.__name__)
        from wt_myhangar.ui import app
        unused = {key for key, cls in app.PAGES if not cls.uses_mode}
        self.assertEqual(unused, {"sound", "lang", "sights", "balance", "planner", "predictions", "lfg", "crates"})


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


class AsyncTest(unittest.TestCase):
    def test_stale_result_is_not_delivered(self):
        from unittest.mock import patch
        try:
            from wt_myhangar.ui import widgets
        except (ImportError, ValueError):
            self.skipTest("PyGObject indisponible")

        class ImmediateThread:
            def __init__(self, target, daemon):
                self.target = target

            def start(self):
                self.target()

        current, done = False, []
        with (patch.object(widgets.threading, "Thread", ImmediateThread),
              patch.object(widgets.GLib, "idle_add", side_effect=lambda callback: callback())):
            widgets.run_async(lambda: "old", done.append, is_current=lambda: current)
            self.assertEqual(done, [])
            current = True
            widgets.run_async(lambda: "new", done.append, is_current=lambda: current)
        self.assertEqual(done, ["new"])


if __name__ == "__main__":
    unittest.main()
