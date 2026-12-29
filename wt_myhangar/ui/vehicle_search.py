"""Recherche d'un véhicule depuis n'importe quel onglet (Ctrl+K) ; le choix ouvre sa fiche."""
import re
import unicodedata

from ..gamedata import NATIONS, ROMAN
from ..i18n import tr
from .gi_setup import Adw, Gtk
from .vehicle_sheet import present as present_sheet
from .widgets import Rows, action_row, br_text

SHOWN = 20


def plain(text: str) -> str:
    """« Leopard 2A6 », « léopard-2 a6 » : mêmes lettres et chiffres, sans accents ni ponctuation."""
    text = unicodedata.normalize("NFKD", text.casefold())
    return re.sub(r"[\W_]+", "", "".join(c for c in text if not unicodedata.combining(c)))


def matches(vehicles, query: str) -> list:
    """Les véhicules dont le nom contient la saisie ; ceux qui commencent par elle d'abord."""
    needle = plain(query)
    if not needle:
        return []
    found = [(not plain(v.name).startswith(needle), len(v.name), v.name, v) for v in vehicles
             if needle in plain(v.name)]
    return [item[-1] for item in sorted(found, key=lambda item: item[:3])]


def present(window) -> None:
    data = window.ctx.data
    if not data:
        return
    entry = Gtk.SearchEntry(placeholder_text=tr("Vehicle name"))
    results = Rows()
    dialog = Adw.Dialog(title=tr("Search a vehicle"), content_width=480, content_height=600)

    def choose(vehicle_id):
        dialog.close()
        present_sheet(window.toasts, vehicle_id)

    def row(vehicle):
        line = action_row(vehicle.name, f"{tr(NATIONS[vehicle.nation])} · " + tr("Rank {rank}", rank=ROMAN[vehicle.rank])
                          + f" · BR {br_text(vehicle.br[window.ctx.mode])}")
        line.set_activatable(True)
        line.connect("activated", lambda _r, unit=vehicle.id: choose(unit))
        return line

    def changed(_entry):
        found = matches(data.vehicles.values(), entry.get_text())
        results.fill([row(v) for v in found[:SHOWN]], tr("No results.") if entry.get_text() else
                     tr("Type a few letters of the name"))

    def first(_entry):
        found = matches(data.vehicles.values(), entry.get_text())
        if found:
            choose(found[0].id)

    entry.connect("search-changed", changed)
    entry.connect("activate", first)
    entry.connect("stop-search", lambda _e: dialog.close())
    changed(entry)
    body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=6, margin_bottom=12,
                   margin_start=12, margin_end=12)
    body.append(entry)
    body.append(Gtk.ScrolledWindow(child=results, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER))
    view = Adw.ToolbarView(content=body)
    view.add_top_bar(Adw.HeaderBar())
    dialog.set_child(view)
    dialog.present(window)
    entry.grab_focus()
