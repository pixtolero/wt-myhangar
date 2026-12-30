import datetime as dt
import math

from ..core import matchmaking
from ..gamedata import br_from_economic
from ..i18n import N_, options, tr
from .career_page import Chart
from .gi_setup import Adw, Gtk
from .replay_page import ReplayPage
from .widgets import Combo, Rows, Tiles, action_row, br_text, fmt

BRANCHES = {"ground": N_("Ground"), "naval": N_("Naval"), "air": N_("Aviation")}
ABOVE = {"none": N_("None above your BR"), "few": N_("1 to 3 above your BR"),
         "several": N_("4 to 7 above your BR"), "many": N_("8 or more above your BR")}
STEP_NAMES = (N_("Top of the match (+0.0)"), "+0.3", "+0.7", N_("Full uptier (+1.0 or more)"))
WINDOW = 20
STATUS = {"success": N_("Victory"), "fail": N_("Defeat")}


def level(spread: float) -> str:
    """Classe de couleur : vert en haut de partie, rouge en uptier complet."""
    return f"mm-{min(3, round(spread / 0.35))}"


def coloured(text: str, css: str) -> Gtk.Label:
    return Gtk.Label(label=text, css_classes=["numeric", css])


def percent(value) -> str:
    return "—" if value is None else f"{value:.0f} %"


class MatchmakingPage(ReplayPage):
    title = N_("Matchmaking")
    icon = "media-playlist-shuffle-symbolic"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.branch = Combo(tr("Branch"), [("", tr("All")), *options(BRANCHES)], "", lambda _k: self.draw())
        self.remember("matchmaking", branch=self.branch)
        self.add(tr("My battles"), self.folder_row, self.account, self.branch,
                 description=tr("BR spread between your lineup and the highest BR in each battle, "
                                "for the game mode selected at the top of the window."))
        self.tiles = Tiles()
        self.note = Gtk.Label(wrap=True, xalign=0, css_classes=["dim-label"])
        self.add(tr("Overview"), self.note, self.tiles)
        self.steps, self.brackets, self.recent = Rows(), Rows(), Rows()
        self.above_tiles, self.above_rows = Tiles(), Rows()
        self.above_rows.set_margin_top(12)
        self.br_chart, self.spread_chart = Chart(), Chart()
        self.details = [self.add(tr("BR spread"), self.steps),
                        self.add(tr("Players above your BR"), self.above_tiles, self.above_rows,
                                 description=tr("Players whose BR is higher than yours, in both teams. When a replay "
                                                "lists only some of the players, the total is estimated.")),
                        self.add(tr("BR played over time"), self.br_chart,
                                 description=tr("Moving average over the last {n} battles", n=WINDOW)),
                        self.add(tr("BR spread over time"), self.spread_chart),
                        self.add(tr("By your BR"), self.brackets),
                        self.add(tr("Latest battles"), self.recent)]

    def draw(self):
        self.draw_folder()
        data = self.ctx.data
        battles = self.account_battles()
        if self.show_empty(battles):
            return
        in_branch = [b for b in battles if self.branch.key in ("", matchmaking.branch_of(data, b["vehicles"]))]
        shown = [b for b in in_branch if b["mode"] == self.ctx.mode]
        for group in self.details:
            group.set_visible(bool(shown))
        self.tiles.set_visible(bool(shown))
        self.note.set_visible(not shown)
        if not shown:
            self.note.set_label(self.empty_text(in_branch))
        if not shown:
            return

        total = matchmaking.summary(shown)
        self.tiles.fill([(tr("battles"), fmt(total["battles"])), (tr("win rate"), percent(total["win_rate"])),
                         (tr("average spread"), f"+{total['spread']:.2f}", level(total["spread"])),
                         (tr("top of the match"), percent(total["top"]), "mm-0"),
                         (tr("full uptiers"), percent(total["full"]), "mm-3"),
                         (tr("kills / deaths"), "—" if total["kd"] is None else f"{total['kd']:.2f}")])

        above = matchmaking.above_overview(shown)
        self.above_tiles.fill([] if not above["battles"] else [
            (tr("average above your BR"), f"{above['average']:.1f}", level(above["average"] / 4)),
            (tr("battles with nobody above"), percent(above["none"]), "mm-0"),
            (tr("most in one battle"), str(above["most"]), "mm-3")])
        self.above_rows.fill(
            (action_row(tr(ABOVE[key]), tr("battles: {n}", n=part["battles"]) + " · "
                        + tr("win rate {rate}", rate=percent(part["win_rate"])) + " · "
                        + tr("kills {kills} · deaths {deaths} · score {score}", kills=f"{part['kills']:.1f}",
                             deaths=f"{part['deaths']:.1f}", score=fmt(part["score"])))
             for key, part in matchmaking.by_above(shown)),
            tr("Too few players are known in these replays."))

        points = matchmaking.evolution(shown, WINDOW)
        brs = [br for _t, br, _s in points]
        low = math.floor(min(brs))
        self.br_chart.fill([(t, br) for t, br, _s in points], max(low + 1, math.ceil(max(brs))),
                           lambda v: f"{v:.1f}", low=low)
        spreads = [s for _t, _b, s in points]
        self.spread_chart.fill([(t, s) for t, _b, s in points], max(1.0, math.ceil(max(spreads) * 2) / 2),
                               lambda v: f"+{v:.1f}")

        rows = []
        for number, (name, part) in enumerate(zip(STEP_NAMES, matchmaking.by_step(shown))):
            share = 100 * part["battles"] / total["battles"]
            bar = Gtk.LevelBar(min_value=0, max_value=100, value=share, width_request=110,
                               valign=Gtk.Align.CENTER)
            for offset in ("low", "high", "full"):
                bar.remove_offset_value(offset)
            bar.add_css_class(f"mm-{number}")
            text = tr("battles: {n}", n=part["battles"])
            if part["battles"]:
                text += " · " + tr("win rate {rate}", rate=percent(part["win_rate"])) + " · " + tr(
                    "kills {kills} · deaths {deaths} · score {score}", kills=f"{part['kills']:.1f}",
                    deaths=f"{part['deaths']:.1f}", score=fmt(part["score"]))
            rows.append(action_row(tr(name), text, [bar, coloured(percent(share), f"mm-{number}")]))
        self.steps.fill(rows)

        self.brackets.fill(
            action_row(f"BR {br_text(br)}",
                       tr("battles: {n}", n=part["battles"]) + " · "
                       + tr("average spread +{spread}", spread=f"{part['spread']:.2f}") + " · "
                       + tr("win rate {rate}", rate=percent(part["win_rate"])),
                       [coloured(tr("top: {p}", p=percent(part["top"])), "mm-0"),
                        coloured(tr("full uptier: {p}", p=percent(part["full"])), "mm-3")])
            for br, part in matchmaking.by_br(shown))

        def recent(_index, battle):
            when = dt.datetime.fromtimestamp(battle["time"]).strftime(tr("%d/%m/%Y, %H:%M"))
            names = ", ".join(data.vehicles[v].name for v in battle["vehicles"] if v in data.vehicles)
            title = (f"BR {br_text(br_from_economic(battle['mine']))} → "
                     f"{br_text(br_from_economic(battle['top']))} · {tr(STATUS.get(battle['status'], N_('No result')))}")
            text = when + " · " + tr("kills {kills} · deaths {deaths} · score {score}", kills=battle["kills"],
                                     deaths=battle["deaths"], score=fmt(battle["score"]))
            above_n = matchmaking.above_count(battle)
            if above_n:
                text += " · " + tr("{n} players above your BR", n=above_n)
            spread = matchmaking.spread(battle)
            return action_row(title, f"{text}\n{names}", [coloured(f"+{spread:.1f}", level(spread))])

        self.recent.fill_paged(shown, recent, 30, (self.ctx.mode, self.account.key, self.branch.key))
