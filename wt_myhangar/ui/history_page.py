import datetime as dt

from ..core import history, matchmaking
from ..gamedata import MODES, NATIONS, br_from_economic
from ..i18n import N_, options, tr
from .gi_setup import Gtk
from .matchmaking_page import BRANCHES, STATUS, coloured, level, percent
from .replay_page import ReplayPage
from .widgets import Combo, Rows, Tiles, action_row, br_text, fmt

PAGE_SIZE = 40
RESULTS = {"success": N_("Victory"), "fail": N_("Defeat"), "other": N_("No result")}


class HistoryPage(ReplayPage):
    title = N_("Battle History")
    icon = "document-open-recent-symbolic"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.limit = PAGE_SIZE

        def changed(_key):
            self.limit = PAGE_SIZE
            self.draw()

        everything = ("", tr("All"))
        self.nation = Combo(tr("Nation"), [everything, *options(NATIONS)], "", changed)
        self.branch = Combo(tr("Branch"), [everything, *options(BRANCHES)], "", changed)
        self.mode = Combo(tr("Game mode"), [everything, *((str(i), tr(m)) for i, m in enumerate(MODES))], "", changed)
        self.br = Combo(tr("BR"), [everything], "", changed)
        self.result = Combo(tr("Result"), [everything, *options(RESULTS)], "", changed)
        self.map = Combo(tr("Map"), [everything], "", changed, search=True)
        self.vehicle = Combo(tr("Vehicle"), [everything], "", changed, search=True)
        self.add(tr("My battles"), self.folder_row, self.account)
        self.filters = self.add(tr("Filters"), self.nation, self.branch, self.mode, self.br, self.result,
                                self.map, self.vehicle,
                                description=tr("The replay lists your whole lineup, not the vehicle you drove: "
                                               "the vehicle filter keeps the battles where it was in your lineup."))
        self.note = Gtk.Label(wrap=True, xalign=0, css_classes=["dim-label"])
        self.tiles = Tiles()
        self.add(tr("Overview"), self.note, self.tiles)
        self.maps, self.battles = Rows(), Rows()
        self.more = Gtk.Button(label=tr("Show more"), halign=Gtk.Align.CENTER, css_classes=["pill"])
        self.more.connect("clicked", self.show_more)
        self.maps_group = self.add(tr("By map"), self.maps,
                                   description=tr("Maps are named after their file in the replay."))
        self.list_group = self.add(tr("Battles"), self.battles)
        self.list_group.add(self.more)

    def show_more(self, _button):
        self.limit += PAGE_SIZE
        self.draw()

    def refill(self, combo, items, keep):
        combo.set_items([("", tr("All")), *items], keep)

    def draw(self):
        self.draw_folder()
        data = self.ctx.data
        battles = self.account_battles()
        if self.show_empty(battles):
            return
        self.refill(self.br, [(str(b), f"BR {br_text(b)}") for b in history.brs(battles)], self.br.key)
        self.refill(self.map, [(m, history.map_name(m)) for m, _n in sorted(history.maps_in(battles).items(),
                                                                             key=lambda i: history.map_name(i[0]))],
                    self.map.key)
        owned = history.vehicles_in(battles)
        names = sorted(((v, data.vehicles[v].name) for v in owned if v in data.vehicles), key=lambda i: i[1].lower())
        self.refill(self.vehicle, names, self.vehicle.key)

        shown = history.select(data, battles, self.nation.key, self.branch.key,
                               int(self.mode.key) if self.mode.key else None,
                               float(self.br.key) if self.br.key else None,
                               self.result.key, self.vehicle.key, self.map.key)
        for group in (self.maps_group, self.list_group):
            group.set_visible(bool(shown))
        self.tiles.set_visible(bool(shown))
        self.note.set_visible(not shown)
        if not shown:
            self.note.set_label(tr("No battle matches these filters."))
            return
        self.note.set_label("")

        total = matchmaking.summary(shown)
        self.tiles.fill([(tr("battles"), fmt(total["battles"])), (tr("win rate"), percent(total["win_rate"])),
                         (tr("kills / deaths"), "—" if total["kd"] is None else f"{total['kd']:.2f}"),
                         (tr("average score"), fmt(total["score"])),
                         (tr("average spread"), f"+{total['spread']:.2f}", level(total["spread"]))])

        rows = [action_row(history.map_name(name),
                           tr("battles: {n}", n=part["battles"]) + " · " + tr("win rate {rate}", rate=percent(part["win_rate"]))
                           + " · " + tr("kills {kills} · deaths {deaths} · score {score}", kills=f"{part['kills']:.1f}",
                                        deaths=f"{part['deaths']:.1f}", score=fmt(part["score"])),
                           [coloured(f"+{part['spread']:.2f}", level(part["spread"]))])
                for name, part in history.by_map(shown)]
        self.maps.fill(rows, tr("The replays of these battles do not name their map."))

        rows = []
        for battle in shown[:self.limit]:
            when = dt.datetime.fromtimestamp(battle["time"]).strftime(tr("%d/%m/%Y, %H:%M"))
            lineup = ", ".join(data.vehicles[v].name for v in battle["vehicles"] if v in data.vehicles)
            place = history.map_name(battle.get("map", ""))
            title = (f"{place + ' · ' if place else ''}BR {br_text(br_from_economic(battle['mine']))} → "
                     f"{br_text(br_from_economic(battle['top']))} · {tr(STATUS.get(battle['status'], N_('No result')))}")
            text = when + " · " + tr(MODES[battle["mode"]]) if battle["mode"] is not None else when
            text += " · " + tr("kills {kills} · deaths {deaths} · score {score}", kills=battle["kills"],
                               deaths=battle["deaths"], score=fmt(battle["score"]))
            spread = matchmaking.spread(battle)
            rows.append(action_row(title, f"{text}\n{lineup}", [coloured(f"+{spread:.1f}", level(spread))]))
        self.battles.fill(rows)
        self.more.set_visible(len(shown) > self.limit)
