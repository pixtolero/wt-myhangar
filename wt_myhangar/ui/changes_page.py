from ..core import brchanges
from ..gamedata import BRANCHES, NATIONS
from ..i18n import N_, tr
from .gi_setup import Gtk
from .widgets import Combo, Page, Rows, Tiles, action_row, br_text, switch, name_widget

SHOWN = 80
WHO = [("all", N_("All vehicles")), ("mine", N_("My vehicles")), ("lineups", N_("Vehicles in my lineups"))]


class ChangesPage(Page):
    title = N_("BR changes")
    icon = "emblem-synchronizing-symbolic"

    def __init__(self, ctx):
        super().__init__(ctx)
        saved = ctx.state["changes_filters"]
        self.who = Combo(tr("Show"), [(k, tr(label)) for k, label in WHO], saved.get("who", "mine"), self.changed)
        self.hide_seen = switch(tr("Hide vehicles marked as seen"), saved.get("hide_seen", True), self.changed)
        self.add(tr("BR changes"), self.who, self.hide_seen)
        self.status = Gtk.Label(wrap=True, xalign=0, css_classes=["dim-label"])
        self.tiles = Tiles()
        self.add(tr("Overview"), self.status, self.tiles)
        self.lineups = Rows()
        self.lineups_group = self.add(tr("Lineups to check"), self.lineups,
                                      description=tr("Saved lineups that contain a vehicle whose BR changed."))
        self.rows = Rows()
        self.all_seen = Gtk.Button(label=tr("Mark all as seen"), halign=Gtk.Align.END, valign=Gtk.Align.CENTER,
                                   css_classes=["flat"])
        self.all_seen.connect("clicked", lambda _b: self.mark(self.shown, True))
        self.list_group = self.add(tr("Changed vehicles"), self.rows)
        self.list_group.set_header_suffix(self.all_seen)
        self.shown = []

    def changed(self, *_):
        if hasattr(self, "shown"):
            self.ctx.state["changes_filters"] = {"who": self.who.key, "hide_seen": self.hide_seen.get_active()}
            self.refresh()

    def mark(self, units, seen):
        self.ctx.state["br_watch"] = brchanges.mark(self.ctx.state["br_watch"], units, seen)
        self.refresh()

    def refresh(self):
        data = self.ctx.data
        if not data:
            return
        state, mode = self.ctx.state, self.ctx.mode
        record = state["br_watch"]
        found = brchanges.affected(record, mode)
        seen = set(record.get("seen", []))
        owned = state.owned
        in_lineups = {u for lineup in state["lineups"] for u in lineup.get("vehicles", [])}
        mine = {u for u, _o, _n in found if u in owned or u in in_lineups}
        up = sum(n > o for _u, o, n in found)

        self.status.set_label(
            tr("Changes since version {since}, now at {version}.", since=record["since"], version=record["version"])
            if record.get("since") else
            tr("No BR change recorded yet. The app compares the BRs each time the game updates, starting from "
               "version {version}, the one it saw first.", version=record.get("version", data.version)))
        self.tiles.fill([(tr("vehicles changed"), str(len(found))), (tr("raised"), str(up), "error"),
                         (tr("lowered"), str(len(found) - up), "success"), (tr("yours"), str(len(mine)))])

        wanted = {"all": None, "mine": owned | in_lineups, "lineups": in_lineups}[self.who.key]
        rows = [item for item in found if (wanted is None or item[0] in wanted)
                and not (self.hide_seen.get_active() and item[0] in seen)]
        self.shown = [u for u, _o, _n in rows]
        self.all_seen.set_visible(bool(rows))
        out = []
        for unit, old, new in rows[:SHOWN]:
            v = data.vehicles.get(unit)
            if not v:
                continue
            subtitle = " · ".join(part for part in (
                tr(NATIONS[v.nation]), tr(BRANCHES[v.branch]),
                tr("in your garage") if unit in owned else "",
                tr("in a lineup") if unit in in_lineups else "") if part)
            button = Gtk.Button(valign=Gtk.Align.CENTER, css_classes=["flat"],
                                icon_name="object-select-symbolic" if unit in seen else "emblem-ok-symbolic",
                                tooltip_text=tr("Mark as to review") if unit in seen else tr("Mark as seen"))
            name_widget(button, button.get_tooltip_text())
            button.connect("clicked", lambda _b, u=unit, s=unit not in seen: self.mark([u], s))
            label = Gtk.Label(label=f"{br_text(old)} → {br_text(new)}", css_classes=[
                "numeric", "error" if new > old else "success"])
            out.append(action_row(v.name, subtitle, [label, button], vehicle=v))
        if len(rows) > SHOWN:
            out.append(action_row(tr("{n} more vehicles", n=len(rows) - SHOWN)))
        self.rows.fill(out, tr("Nothing to review for this selection.") if found
                       else tr("No BR change for this game mode."))

        flagged = brchanges.lineups_to_check(data, record, state["lineups"])
        modes = (tr("Arcade"), tr("Realistic"), tr("Simulator"))
        self.lineups_group.set_visible(bool(flagged))
        self.lineups.fill(action_row(
            lineup["name"],
            tr("{names} changed", names=", ".join(v.name for v in moved[:3]) + ("…" if len(moved) > 3 else ""))
            + f" · {modes[lineup.get('mode', 1)]} · " + tr("spread {gap} BR", gap=f"{gap:.1f}")
            + (" · " + tr("over 1.0 BR") if over else ""),
            None) for lineup, gap, moved, over in flagged)
