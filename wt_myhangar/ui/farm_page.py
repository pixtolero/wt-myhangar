from ..core import rewards
from ..gamedata import BRANCHES, KINDS, NATIONS, ROMAN
from ..i18n import N_, options, tr
from .gi_setup import Gtk
from .widgets import Page, Pick, Rows, action_row, br_text, fmt

SORTS = {"rp_hour": N_("RP per hour"), "sl_hour": N_("Net Silver Lions per hour")}


def per_hour(r):
    """RP/h au-dessus de SL/h : plus étroit, donc lisible aussi dans une fenêtre étroite."""
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    for text in (f"{fmt(r['rp_hour'])} RP/h", f"{fmt(r['sl_hour'])} SL/h"):
        box.append(Gtk.Label(label=text, xalign=1, css_classes=["numeric"]))
    return box


class FarmPage(Page):
    title = N_("Farming")
    icon = "emblem-default-symbolic"
    needs_stats = True

    def __init__(self, ctx):
        super().__init__(ctx)
        self.sort = Pick(tr("Sort by"), options(SORTS), "rp_hour", self.changed)
        self.nation = Pick(tr("Nation"), [("", tr("All")), *options(NATIONS)], "", self.changed)
        self.branch = Pick(tr("Branch"), options(BRANCHES), "army", self.changed)
        self.kind = Pick(tr("Type"), [("", tr("All")), *options(KINDS)], "", self.changed)
        self.remember("farming", sort=self.sort, nation=self.nation, branch=self.branch, kind=self.kind)
        self.mine = self.ctx.state["filters"].get("farming", {}).get("mine", False)
        only = Gtk.CheckButton(label=tr("Only my garage"), active=self.mine, valign=Gtk.Align.END)
        only.connect("toggled", lambda button: self.set_mine(button.get_active()))
        bar = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, column_spacing=12, row_spacing=8,
                          max_children_per_line=5)
        for widget in (self.sort, self.nation, self.branch, self.kind, only):
            bar.append(widget)
        self.add("", bar)
        self.results = Rows()
        self.add(tr("Best vehicles"), self.results,
                 description=tr("Actual community averages per battle; net SL = earnings minus repairs") + " · "
                 + tr("Click a vehicle for details"))

    def set_mine(self, value):
        self.mine = value
        self._store("farming", "mine", value)
        self.refresh()

    def changed(self, _key):
        self.refresh()

    def refresh(self):
        data = self.ctx.data
        if not data:
            return
        owned, mode = self.ctx.state.owned, self.ctx.mode
        vehicles = [v for v in data.vehicles.values()
                    if v.branch == self.branch.key
                    and self.nation.key in ("", v.nation) and self.kind.key in ("", v.kind)
                    and (not self.mine or v.id in owned or v.reserve)]
        rows = rewards.farm_rows(data, self.ctx.stats or {}, mode, vehicles,
                                 lambda branch: rewards.MINUTES[branch][mode])
        rows.sort(key=lambda r: -r[self.sort.key])
        self.results.fill_paged(
            rows,
            lambda index, r: action_row(
                f"{index + 1}. {r['vehicle'].name}",
                f"{tr(NATIONS[r['vehicle'].nation])} · " + tr("Rank {rank}", rank=ROMAN[r['vehicle'].rank])
                + f" · BR {br_text(r['vehicle'].br[mode])}"
                f" · {tr(KINDS[r['vehicle'].kind])} · RP ×{r['vehicle'].rp_mul:.2f}",
                per_hour(r), vehicle=r['vehicle']),
            40, (mode, self.sort.key, self.nation.key, self.branch.key, self.kind.key, self.mine),
            tr("No statistics for these filters."))
