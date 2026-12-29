import unittest
from pathlib import Path

try:
    import gi
    gi.require_version("Gtk", "4.0")
    from gi.repository import Gtk
except (ImportError, ValueError):
    Gtk = None

UI = Path(__file__).parents[1] / "wt_myhangar" / "ui"


@unittest.skipIf(Gtk is None, "GTK indisponible")
class StyleTest(unittest.TestCase):
    def test_gtk_accepts_the_stylesheet(self):
        errors = []
        css = Gtk.CssProvider()
        css.connect("parsing-error", lambda _p, section, error: errors.append(f"{section.to_string()} {error.message}"))
        css.load_from_path(str(UI / "style.css"))
        self.assertEqual(errors, [])

    def test_placeholders_are_drawn(self):
        from wt_myhangar.ui import widgets
        for branch in ("army", "aviation", "helicopters", "ships", "boats"):
            self.assertTrue(any(widgets.placeholder(branch, 128, 56).get_pixels()), branch)

    def test_bomb_icon_is_found(self):
        from gi.repository import Gdk
        display = Gdk.Display.get_default()
        if display is None:
            self.skipTest("pas d'affichage")
        theme = Gtk.IconTheme.get_for_display(display)
        theme.add_search_path(str(UI.parent / "assets" / "icons"))
        self.assertTrue(theme.has_icon("myhangar-bomb-symbolic"))
