"""Raccourcis clavier des onglets, et la fenêtre qui les liste."""
from ..i18n import N_, tr
from .gi_setup import Adw, Gtk
from .widgets import action_row, group

LISTED = ((N_("Tabs"), ((N_("Open the 1st to 9th tab of the sidebar"), "<Control>1...9"),
                        (N_("Previous tab"), "<Control>Page_Up"),
                        (N_("Next tab"), "<Control>Page_Down"),
                        (N_("Search tabs"), "<Control>f"),
                        (N_("Search a vehicle"), "<Control>k"))),
          (N_("Application"), ((N_("Refresh data"), "F5"),
                               (N_("Preferences"), "<Control>comma"),
                               (N_("Keyboard shortcuts"), "<Control>question"),
                               (N_("About My Hangar"), "F1"),
                               (N_("Quit"), "<Control>q"))))


def neighbour(keys: list, current: str, step: int) -> str:
    """L'onglet situé `step` rangs plus loin dans la barre latérale, en bouclant."""
    return keys[(keys.index(current) + step) % len(keys)] if current in keys else keys[0]


def present(window) -> None:
    body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, margin_top=12, margin_bottom=18,
                   margin_start=18, margin_end=18)
    for title, lines in LISTED:
        body.append(group(tr(title), *[action_row(tr(label), suffix=Gtk.ShortcutLabel(accelerator=keys))
                                       for label, keys in lines]))
    dialog = Adw.Dialog(title=tr("Keyboard shortcuts"), content_width=520, content_height=600)
    view = Adw.ToolbarView(content=Gtk.ScrolledWindow(child=body, hscrollbar_policy=Gtk.PolicyType.NEVER))
    view.add_top_bar(Adw.HeaderBar())
    dialog.set_child(view)
    dialog.present(window)
