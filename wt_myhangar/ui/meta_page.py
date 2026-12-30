from ..gamedata import BRANCHES, KINDS, NATIONS, ROMAN
from ..i18n import N_, options, tr
from .gi_setup import Adw, Gtk
from .widgets import Combo, Page, Rows, action_row, br_text, spin


def score_bar(value):
    bar = Gtk.LevelBar(min_value=0, max_value=100, value=value, width_request=110, valign=Gtk.Align.CENTER)
    # Les repères par défaut colorent les valeurs basses en rouge : on les remplace.
    for name in ("low", "high", "full"):
        bar.remove_offset_value(name)
    return bar


class MetaPage(Page):
    title = N_("Meta Rating")
    icon = "starred-symbolic"
    needs_stats = True

    def __init__(self, ctx):
        super().__init__(ctx)
        self.branch = Combo(tr("Branch"), options(BRANCHES), "army", self.changed)
        self.nation = Combo(tr("Nation"), [("", tr("All")), *options(NATIONS)], "", self.changed)
        self.remember("meta", branch=self.branch, nation=self.nation)
        self.low = spin(tr("Minimum BR"), 1.0, 1.0, 15.0, 0.3, 1, self.changed)
        self.high = spin(tr("Maximum BR"), 15.0, 1.0, 15.0, 0.3, 1, self.changed)
        self.search = Adw.EntryRow(title=tr("Search for a vehicle"))
        self.search.connect("changed", self.changed)
        self.add(tr("Filters"), self.branch, self.nation, self.low, self.high, self.search)
        self.results = Rows()
        self.group = self.add(tr("Ranking"), self.results)
        links = []
        for label, url in ((tr("Project"), "https://github.com/Ultra119/WTMETACenter"),
                           (tr("Licence: AGPL-3.0"), "https://github.com/Ultra119/WTMETACenter?tab=AGPL-3.0-1-ov-file")):
            links.append(Gtk.LinkButton(uri=url, label=label))
        self.add(tr("Source"), action_row("WT META Center (Ultra119)",
                                         tr("Monthly statistics come from this project; the score is computed here."),
                                         links))

    def changed(self, *_):
        self.refresh()

    def refresh(self):
        data = self.ctx.data
        if not data:
            return
        mode, text = self.ctx.mode, self.search.get_text().lower()
        low, high = self.low.get_value() - 0.05, self.high.get_value() + 0.05
        found = []
        for unit, value in self.ctx.scores.items():
            v = data.vehicles[unit]
            if (v.branch == self.branch.key and self.nation.key in ("", v.nation)
                    and low <= v.br[mode] <= high and text in v.name.lower()):
                found.append((value, v))
        found.sort(key=lambda item: -item[0])
        self.group.set_description(
            tr("Score out of 100 against vehicles within BR ± 1.0 · statistics: {month} · vehicles: {n}",
               month=self.ctx.stats_month or tr("unavailable"), n=len(found)))

        def row(index, item):
            value, v = item
            stats = self.ctx.stats[v.id]
            spawns = max(stats["spawns"], 1)
            kills = (stats["ground"] + stats["air"] + stats["naval"]) / spawns
            return action_row(
                f"{index + 1}. {v.name}",
                f"{tr(NATIONS[v.nation])} · " + tr("Rank {rank}", rank=ROMAN[v.rank])
                + f" · BR {br_text(v.br[mode])} · {tr(KINDS[v.kind])} · "
                + tr("win rate {rate} % · {kills} kills per spawn", rate=f"{stats['winrate']:.0f}", kills=f"{kills:.2f}"),
                [score_bar(value), f"{value:.0f}"], vehicle=v)

        self.results.fill_paged(found, row, 60, (mode, self.branch.key, self.nation.key, low, high, text))
