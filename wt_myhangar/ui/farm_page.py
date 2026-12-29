from ..core import rewards
from ..gamedata import BRANCHES, KINDS, NATIONS, ROMAN
from ..i18n import N_, options, tr
from .gi_setup import Gtk
from .widgets import Combo, Page, Rows, action_row, br_text, fmt, switch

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
        self.sort = Combo(tr("Sort by"), options(SORTS), "rp_hour", self.changed)
        self.nation = Combo(tr("Nation"), [("", tr("All")), *options(NATIONS)], "", self.changed)
        self.branch = Combo(tr("Branch"), options(BRANCHES), "army", self.changed)
        self.kind = Combo(tr("Type"), [("", tr("All")), *options(KINDS)], "", self.changed)
        self.mine = False
        self.add(tr("Filters"), self.sort, self.nation, self.branch, self.kind,
                 switch(tr("Only my garage"), False, self.set_mine))
        self.results = Rows()
        self.add(tr("Best vehicles"), self.results,
                 description=tr("Actual community averages per battle; net SL = earnings minus repairs") + " · "
                 + tr("Click a vehicle for details"))

    def set_mine(self, value):
        self.mine = value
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
        self.results.fill(
            [action_row(
                f"{index}. {r['vehicle'].name}",
                f"{tr(NATIONS[r['vehicle'].nation])} · " + tr("Rank {rank}", rank=ROMAN[r['vehicle'].rank])
                + f" · BR {br_text(r['vehicle'].br[mode])}"
                f" · {tr(KINDS[r['vehicle'].kind])} · RP ×{r['vehicle'].rp_mul:.2f}",
                per_hour(r), vehicle=r['vehicle'])
             for index, r in enumerate(rows[:40], 1)],
            tr("No statistics for these filters."))
