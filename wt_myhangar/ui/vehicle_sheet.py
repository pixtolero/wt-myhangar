"""Fiche d'un véhicule, ouverte en cliquant une ligne qui le représente."""
from ..core import rewards
from ..gamedata import KINDS, MODES, NATIONS, ROMAN
from ..i18n import N_, tr
from .gi_setup import Adw, Gtk
from .widgets import Thumbnail, action_row, br_text, fmt, group

OWNED, NOT_OWNED = N_("Remove from my garage"), N_("Add to my garage")


def facts(vehicle, stats: dict, mode: int) -> list:
    """[(titre de groupe, [(libellé, valeur)])] : tout ce que la fiche affiche, sans interface."""
    br = [(MODES[i], br_text(vehicle.br[i])) for i in range(3)]
    if vehicle.ground_br:
        br.append((N_("In ground battles"), br_text(vehicle.ground_br[mode])))
    if vehicle.naval_br:
        br.append((N_("In naval battles"), br_text(vehicle.naval_br[mode])))
    costs = []
    if vehicle.rp:
        costs.append((N_("Research points"), fmt(vehicle.rp)))
    if vehicle.sl:
        costs.append((N_("Purchase price (Silver Lions)"), fmt(vehicle.sl)))
    if vehicle.ge:
        costs.append((N_("Price (Golden Eagles)"), fmt(vehicle.ge)))
    costs.append((N_("Research point multiplier"), f"×{vehicle.rp_mul:.2f}"))
    costs.append((N_("Repair cost"), fmt(vehicle.repair[mode])))
    result = [(N_("Battle rating"), br), (N_("Costs and rewards"), costs)]
    row = stats.get(vehicle.id)
    if row and row.get("battles"):
        net = row["sl"] - vehicle.repair[mode] * row["deaths"] / row["battles"]
        community = [(N_("Battles counted"), fmt(row["battles"]))]
        if row.get("winrate"):
            community.append((N_("Win rate"), f"{row['winrate']:.0f} %"))
        community += [(N_("Research points per battle"), fmt(row["rp"])),
                      (N_("Net Silver Lions per battle"), fmt(net))]
        battles = rewards.break_even(vehicle.sl, net)
        if battles:
            community.append((N_("Battles to earn back the purchase price"), fmt(battles)))
        result.append((N_("Community averages"), community))
    return result


def present(widget, vehicle_id: str) -> None:
    window = widget.get_root()
    ctx = window.ctx
    vehicle = ctx.data and ctx.data.vehicles.get(vehicle_id)
    if not vehicle:
        return
    body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, margin_top=12, margin_bottom=18,
                   margin_start=18, margin_end=18)
    body.append(Thumbnail(vehicle.id, 320, 140, vehicle.branch))
    body.append(Gtk.Label(
        label=f"{tr(NATIONS[vehicle.nation])} · " + tr("Rank {rank}", rank=ROMAN[vehicle.rank])
        + f" · {tr(KINDS[vehicle.kind])}", wrap=True, css_classes=["dim-label"]))

    dialog = Adw.Dialog(title=vehicle.name, content_width=480, content_height=680)
    buttons = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER)
    garage = Gtk.Button(css_classes=["pill"])
    compare = Gtk.Button(label=tr("Compare"), css_classes=["pill"])

    def label_garage():
        garage.set_label(tr(OWNED if vehicle.id in ctx.state.owned else NOT_OWNED))

    def toggle(_button):
        ctx.state.set_owned(vehicle.id, vehicle.id not in ctx.state.owned)
        label_garage()
        window.update_view()

    def open_compare(_button):
        dialog.close()
        window.show("compare")
        window.pages["compare"].preselect(vehicle)

    label_garage()
    garage.connect("clicked", toggle)
    garage.set_visible(not vehicle.reserve)
    compare.connect("clicked", open_compare)
    buttons.append(garage)
    buttons.append(compare)
    body.append(buttons)

    for title, lines in facts(vehicle, ctx.stats or {}, ctx.mode):
        rows = [action_row(tr(label), suffix=value) for label, value in lines]
        body.append(group(tr(title), *rows))

    view = Adw.ToolbarView(content=Gtk.ScrolledWindow(child=body, hscrollbar_policy=Gtk.PolicyType.NEVER))
    view.add_top_bar(Adw.HeaderBar())
    dialog.set_child(view)
    dialog.present(window)
