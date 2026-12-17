import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Adw, Gdk, GdkPixbuf, Gio, GLib, GObject, Gtk, Pango  # noqa: E402

__all__ = ["Adw", "Gdk", "GdkPixbuf", "Gio", "GLib", "GObject", "Gtk", "Pango"]
