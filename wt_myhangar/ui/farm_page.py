from ..core import rewards, thunderapi
from ..gamedata import BRANCHES, KINDS, NATIONS, ROMAN
from ..i18n import N_, options, tr
from .gi_setup import Gtk
from .widgets import Combo, Page, Rows, action_row, br_text, fmt, run_async, switch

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
        self.asked = None
        self.shown, self.pick = {}, Combo(tr("Vehicle"), [], None, lambda _k: self.show_break_even(), search=True)
        self.even = Rows()
        self.even.set_margin_top(12)
        self.add(tr("Break-even"), self.pick, self.even,
                 description=tr("How many battles it takes to earn back the purchase price. Details on battle length "
                                "and repairs come from ThunderAPI, an optional unofficial service: without it, "
                                "only the first lines are shown."))
        self.results = Rows()
        self.add(tr("Best vehicles"), self.results,
                 description=tr("Actual community averages per battle; net SL = earnings minus repairs"))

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
        self.shown = {r["vehicle"].id: r for r in rows[:40]}
        self.pick.set_items([(r["vehicle"].id, f"{index}. {r['vehicle'].name}")
                             for index, r in enumerate(rows[:40], 1)], self.pick.key)
        self.show_break_even()

    def show_break_even(self):
        row = self.shown.get(self.pick.key)
        if not row:
            self.even.fill([], tr("No statistics for these filters."))
            return
        vehicle, mode = row["vehicle"], self.ctx.mode
        lines = [action_row(tr("Net Silver Lions per battle"), tr("Earnings minus average repairs"),
                            Gtk.Label(label=fmt(row["net_sl"]), css_classes=["numeric"]))]
        battles = thunderapi.break_even(vehicle.sl, row["net_sl"])
        if vehicle.sl:
            lines.append(action_row(
                tr("Battles to earn back the purchase price"),
                tr("Purchase price: {price} SL", price=fmt(vehicle.sl)),
                Gtk.Label(label=fmt(battles) if battles else "—", css_classes=["numeric"])))
        else:
            lines.append(action_row(tr("Battles to earn back the purchase price"),
                                    tr("This vehicle is not bought with Silver Lions")))
        self.even.fill(lines)
        key = (vehicle.id, mode)
        self.asked = key
        run_async(lambda: thunderapi.economy(vehicle.id, mode),
                  lambda extra: self.add_details(key, row, extra), None,
                  is_current=lambda: self.asked == key)

    def add_details(self, key, row, extra):
        if not extra:
            return
        lines = []
        if extra.get("battle_minutes"):
            minutes = extra["battle_minutes"]
            lines.append(action_row(tr("Average battle length"), tr("According to ThunderAPI"),
                                    Gtk.Label(label=tr("{n} min", n=fmt(minutes)), css_classes=["numeric"])))
            lines.append(action_row(tr("Net Silver Lions per minute"), tr("Net earnings divided by battle length"),
                                    Gtk.Label(label=fmt(row["net_sl"] / minutes), css_classes=["numeric"])))
        if extra.get("repair_cost_full"):
            lines.append(action_row(tr("Repair cost with all upgrades"), tr("Per battle, with a fully upgraded vehicle"),
                                    Gtk.Label(label=fmt(extra["repair_cost_full"]), css_classes=["numeric"])))
        if extra.get("repair_hours"):
            text = tr("{n} h", n=fmt(extra["repair_hours"]))
            if extra.get("repair_hours_no_crew"):
                text += " · " + tr("{n} h without the crew", n=fmt(extra["repair_hours_no_crew"]))
            lines.append(action_row(tr("Free repair time"), tr("Waiting time if you do not pay for the repair"),
                                    Gtk.Label(label=text, css_classes=["numeric"])))
        for line in lines:
            self.even.append(line)
