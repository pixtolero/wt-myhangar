"""Accueil : ce qui mérite un coup d'œil, avec un bouton vers l'onglet concerné."""
import datetime as dt

from .. import __version__
from ..config import ASSETS_DIR
from ..core import brchanges, modupdates, predict, sales, whatsnew
from ..i18n import N_, tr
from .gi_setup import Gtk
from .predict_page import releases, sales_catalogue
from .widgets import Page, Rows, action_row, fmt, run_async, name_widget

SHOWN = 6                   # nouveautés affichées, le reste est sur la page de la release
NOTES_URL = "https://github.com/pixtolero/wt-myhangar/releases"
TAB = {"lang": "lang", "sound": "sound", "sights": "sights"}


class HomePage(Page):
    title = N_("Home")
    icon = "go-home-symbolic"
    needs_game_data = False

    def __init__(self, ctx):
        super().__init__(ctx)
        self.ticket = 0
        self.news, self.grind, self.mods, self.changelog = Rows(), Rows(), Rows(), Rows()
        self.add(tr("Coming up"), self.news)
        self.add(tr("Current grind"), self.grind)
        self.add(tr("Mods"), self.mods)
        self.add(tr("New in version {version}", version=__version__), self.changelog,
                 description=tr("Release notes are written in English"))

    def open_button(self, key):
        button = Gtk.Button(label=tr("Open"), valign=Gtk.Align.CENTER)
        button.connect("clicked", lambda _b: self.get_root().show(key))
        return button

    def refresh(self):
        self.draw_news()
        self.draw_grind()
        self.draw_mods()
        self.draw_changelog()

    def draw_news(self):
        today, date, rows = dt.date.today(), tr("%d/%m/%Y"), []
        estimates = predict.next_updates(releases(), today)
        if estimates:
            update = estimates[0]
            rows.append(action_row(tr("Update {version}: around {date}", version=update["version"],
                                      date=update["expected"].strftime(date)),
                                   tr("in {n} days", n=(update["expected"] - today).days),
                                   self.open_button("predictions")))
        for sale in sales.upcoming(sales_catalogue(), today)[:2]:
            rows.append(action_row(sale["name"], tr("around {date}", date=sale["date"].strftime(date)),
                                   self.open_button("predictions")))
        record = self.ctx.state["br_watch"]
        count = brchanges.pending(record, self.ctx.mode) if record else 0
        if count:
            rows.append(action_row(tr("BR changes to review: {n}", n=count), "", self.open_button("changes")))
        self.news.fill(rows, tr("Nothing to report."))

    def draw_grind(self):
        cfg, data = self.ctx.state["grind"], self.ctx.data
        goal = data.vehicles.get(cfg["target"]) if data else None
        if not data:
            self.grind.fill([], tr("Loading…"))
            return
        if not goal or goal.id in self.ctx.state.owned:
            row = action_row(tr("No target vehicle"), tr("Choose one to follow your progress"),
                             self.open_button("grind"))
        else:
            earned = min(cfg.get("progress", {}).get(goal.id, 0), goal.rp)
            share = earned / goal.rp if goal.rp else 0
            bar = Gtk.LevelBar(value=share, valign=Gtk.Align.CENTER)
            bar.set_size_request(120, 8)
            name_widget(bar, goal.name)
            for offset in ("low", "high", "full"):          # une seule couleur, ce n'est pas une jauge d'alerte
                bar.remove_offset_value(offset)
            row = action_row(goal.name, tr("{earned} / {total} RP earned ({percent} %)", earned=fmt(earned),
                                           total=fmt(goal.rp), percent=f"{100 * share:.0f}"),
                             [bar, self.open_button("grind")], vehicle=goal)
        self.grind.fill([row])

    def draw_mods(self):
        self.ticket += 1
        ticket = self.ticket
        mods = modupdates.installed(self.ctx.state["game_dir"])
        if not mods:
            self.mods.fill([action_row(tr("No mod installed from My Hangar"), "", self.open_button("lang"))])
            return
        self.mods.fill([], tr("Checking for updates…"))

        def done(found):
            if ticket != self.ticket:
                return
            self.mods.fill(
                [action_row(mod["name"], tr("{name}: version {version} is available.", name=mod["name"],
                                            version=release["version"] or release["date"]),
                            self.open_button(TAB[kind])) for kind, mod, release in found],
                tr("No update found for your installed mods."))

        run_async(lambda: modupdates.updates(mods), done, lambda _e: done([]))

    def draw_changelog(self):
        try:
            text = (ASSETS_DIR / "CHANGELOG.md").read_text(encoding="utf-8")
        except OSError:
            text = ""
        items = whatsnew.entries(text, __version__)
        rows = []
        for item in items[:SHOWN]:
            label = Gtk.Label(label=whatsnew.headline(item), wrap=True, xalign=0, margin_top=8, margin_bottom=8,
                              margin_start=12, margin_end=12)
            rows.append(Gtk.ListBoxRow(child=label, activatable=False))
        rows.append(action_row(tr("Full release notes"), "", Gtk.LinkButton(uri=NOTES_URL, label=tr("Open"))))
        self.changelog.fill(rows)
