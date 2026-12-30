from .. import stats
from ..core import meta
from ..gamedata import BRANCHES, NATIONS
from ..i18n import N_, options, tr
from .gi_setup import Adw, Gtk
from .meta_page import score_bar
from .widgets import Combo, Page, Rows, action_row, br_text, group, run_async, name_widget

# Le jeu de données quotidien ne couvre ni les hélicoptères ni les navires.
COVERED = {key: BRANCHES[key] for key in ("army", "aviation")}

LEVELS = 8


class HeatmapPage(Page):
    title = N_("BR HeatMap")
    icon = "view-grid-symbolic"

    def __init__(self, ctx):
        super().__init__(ctx)
        # PreferencesPage limite la largeur à 600 px : trop étroit pour treize colonnes.
        self.body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=24, margin_top=24,
                            margin_bottom=24, margin_start=12, margin_end=12)
        self.set_child(Gtk.ScrolledWindow(child=Adw.Clamp(child=self.body, maximum_size=1100,
                                                          tightening_threshold=1100),
                                          hscrollbar_policy=Gtk.PolicyType.NEVER))
        self.selected, self.daily, self.loading, self.error = None, {}, set(), ""
        self.branch = Combo(tr("Branch"), options(COVERED), "army", self.changed)
        self.remember("heatmap", branch=self.branch)
        self.add("", self.branch)
        self.grid = Gtk.Grid(column_spacing=4, row_spacing=4)
        scroller = Gtk.ScrolledWindow(child=self.grid, propagate_natural_height=True,
                                      vscrollbar_policy=Gtk.PolicyType.NEVER)
        self.group = self.add(tr("Strength by nation and BR bracket"), scroller)
        self.legend = Gtk.Box(spacing=4, halign=Gtk.Align.CENTER, margin_top=12)
        self.group.add(self.legend)
        self.cells = []                      # (niveau, bouton)
        self.detail = Rows()
        self.detail_group = self.add(tr("Details"), self.detail)
        links = [Gtk.LinkButton(uri="https://github.com/ControlNet/wt-data-project.data", label=tr("Project")),
                 Gtk.LinkButton(uri="https://github.com/ControlNet/wt-data-project.data/blob/master/LICENSE",
                                label=tr("Licence: AGPL-3.0"))]
        self.add(tr("Source"), action_row(
            "wt-data-project (ControlNet)",
            tr("Daily Thunderskill statistics collected by this project; the score is computed here."), links))

    def add(self, *args, **kwargs):
        result = group(*args, **kwargs)
        self.body.append(result)
        return result

    def changed(self, _key):
        self.selected = None
        self.refresh()

    def select(self, key):
        self.selected = key
        self.refresh()

    def load_daily(self, mode):
        if mode in self.loading:
            return
        self.loading.add(mode)
        self.error = ""
        data = self.ctx.data

        def work():
            day, rows = stats.load_daily(mode)
            return day, meta.scores(data, rows, mode)

        def done(result):
            self.loading.discard(mode)
            self.daily[mode] = result
            self.refresh()

        def failed(error):
            self.loading.discard(mode)
            self.error = str(error)
            self.refresh()

        run_async(work, done, failed)

    def fill_legend(self, low, high, visible):
        """Une pastille par couleur, avec son score ; la survoler met ses cases en évidence."""
        while child := self.legend.get_first_child():
            self.legend.remove(child)
        self.legend.set_visible(visible)
        digits = 0 if high - low >= LEVELS else 1          # sinon des pastilles auraient la même valeur
        for level in range(LEVELS):
            value = low + (high - low) * level / (LEVELS - 1)
            key = Gtk.Label(label=f"{value:.{digits}f}", css_classes=["heat-key", f"heat-{level}", "numeric"],
                            tooltip_text=tr("Highlight these cells"))
            motion = Gtk.EventControllerMotion()
            motion.connect("enter", lambda _c, _x, _y, wanted=level: self.highlight(wanted))
            motion.connect("leave", lambda _c: self.highlight(None))
            key.add_controller(motion)
            self.legend.append(key)

    def highlight(self, wanted):
        for level, button in self.cells:
            if wanted is None or level == wanted:
                button.remove_css_class("faded")
            else:
                button.add_css_class("faded")

    def refresh(self):
        data = self.ctx.data
        if not data:
            return
        mode = self.ctx.mode
        if mode not in self.daily:
            self.load_daily(mode)
        month, scores = self.daily.get(mode, ("", {}))
        cells = meta.heatmap(data, scores, mode, self.branch.key)
        while child := self.grid.get_first_child():
            self.grid.remove(child)
        if cells:
            text = (tr("Average of the 5 best meta scores in each cell: from orange (weak) to blue (strong)")
                    + " · " + tr("Daily statistics: {date}", date=month))
        else:
            text = (tr("Loading…") if mode in self.loading else
                    tr("Could not load the game data.") + f"\n{self.error}" if self.error
                    else tr("No statistics for this branch."))
        self.group.set_description(text)
        brackets = sorted({br for _, br in cells})
        nations = [n for n in NATIONS if any(k[0] == n for k in cells)]
        for column, br in enumerate(brackets, 1):
            self.grid.attach(Gtk.Label(label=str(br), css_classes=["heading"]), column, 0, 1, 1)
        low = min((c[0] for c in cells.values()), default=0)
        high = max((c[0] for c in cells.values()), default=100)
        self.fill_legend(low, high, bool(cells))
        self.cells = []
        for row, nation in enumerate(nations, 1):
            self.grid.attach(Gtk.Label(label=tr(NATIONS[nation]), xalign=0), 0, row, 1, 1)
            for column, br in enumerate(brackets, 1):
                cell = cells.get((nation, br))
                if not cell:
                    continue
                level = round((cell[0] - low) / (high - low or 1) * (LEVELS - 1))
                button = Gtk.Button(label=f"{cell[0]:.0f}", css_classes=["heat", f"heat-{level}"],
                                    hexpand=True)
                about = f"{tr(NATIONS[nation])} · BR {br}.x · " + tr("vehicles: {n}", n=len(cell[1]))
                button.set_tooltip_text(about)
                name_widget(button, about + " · " + tr("score {n}", n=f"{cell[0]:.0f}"))
                if self.selected == (nation, br):
                    button.add_css_class("chosen")
                button.connect("clicked", lambda _b, k=(nation, br): self.select(k))
                self.grid.attach(button, column, row, 1, 1)
                self.cells.append((level, button))
        cell = cells.get(self.selected)
        self.detail_group.set_visible(bool(cell))
        if cell:
            nation, br = self.selected
            self.detail_group.set_title(f"{tr(NATIONS[nation])} · BR {br}.0 – {br}.7")
            self.detail.fill_paged(
                cell[1],
                lambda _index, item: action_row(item[1].name, f"BR {br_text(item[1].br[mode])}",
                                                [score_bar(item[0]), f"{item[0]:.0f}"]),
                15, (mode, self.branch.key, self.selected))
