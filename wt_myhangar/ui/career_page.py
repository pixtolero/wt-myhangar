"""Statistiques du joueur tirées de ses replays : par mode, par nation et dans le temps."""
import math

from ..core import career, matchmaking
from ..gamedata import MODES, NATIONS
from ..i18n import N_, options, tr
from .gi_setup import Gtk
from .replay_page import ReplayPage
from . import widgets
from .widgets import Combo, Rows, Tiles, action_row, fmt, high_contrast, name_widget, rate_bar

BRANCHES = {"ground": N_("Ground"), "naval": N_("Naval"), "air": N_("Aviation")}

WINDOW = 20


def percent(value) -> str:
    return "—" if value is None else f"{value:.0f} %"


def ratio(value) -> str:
    return "—" if value is None else f"{value:.2f}"


def line(part: dict) -> str:
    return " · ".join((tr("battles: {n}", n=part["battles"]),
                       tr("win rate {rate}", rate=percent(part["win_rate"])), f"K/D {ratio(part['kd'])}"))


class Chart(Gtk.DrawingArea):
    """Courbe d'une valeur dans le temps ; une valeur absente interrompt le trait.

    Le trait suit la couleur d'accent du système, et le survol affiche la valeur du point le plus proche."""

    LEFT, RIGHT, TOP, BOTTOM = 52, 14, 14, 26

    def __init__(self):
        super().__init__(height_request=190, hexpand=True, css_classes=["card"])
        self.points, self.top, self.text, self.hover, self.guide, self.low = [], 1, str, None, None, 0
        self.set_draw_func(self.draw)
        motion = Gtk.EventControllerMotion()
        motion.connect("motion", lambda _c, x, _y: self.set_hover(self.nearest(x)))
        motion.connect("leave", lambda _c: self.set_hover(None))
        self.add_controller(motion)

    def fill(self, points, top, text, guide=None, low=0):
        """`guide` : valeurs d'une seconde courbe pointillée (prévision), une par point.

        L'axe vertical va de `low` à `top`."""
        self.points, self.top, self.text, self.hover, self.guide, self.low = points, top, text, None, guide, low
        self.set_tooltip_text(None)
        known = [self.value_at(i) for i in range(len(points)) if self.value_at(i) is not None]
        if known:                                    # la courbe est un dessin : on en donne les repères
            name_widget(self, tr("Chart from {first} to {last}, lowest {low}, highest {high}",
                                 first=text(known[0]), last=text(known[-1]), low=text(min(known)),
                                 high=text(max(known))))
        self.queue_draw()

    def accent(self):
        found, color = self.get_style_context().lookup_color("accent_bg_color")
        if found:
            return color.red, color.green, color.blue
        return 0.21, 0.52, 0.89

    def x_of(self, index, width):
        count = len(self.points)
        return self.LEFT + (width - self.RIGHT - self.LEFT) * (index / (count - 1) if count > 1 else 0.5)

    def value_at(self, index):
        value = self.points[index][1]
        if value is None and self.guide:
            value = self.guide[index]
        return value

    def nearest(self, x):
        width = self.get_width()
        known = [i for i in range(len(self.points)) if self.value_at(i) is not None]
        return min(known, key=lambda i: abs(self.x_of(i, width) - x)) if known else None

    def set_hover(self, index):
        if index == self.hover:
            return
        self.hover = index
        if index is None:
            self.set_tooltip_text(None)
        else:
            when, value = self.points[index]
            lines = []
            if value is not None:
                lines.append(self.text(value))
            if self.guide and self.guide[index] is not None:
                lines.append(tr("planned: {value}", value=self.text(self.guide[index])))
            self.set_tooltip_text("\n".join([career.day(when).strftime(tr("%d/%m/%Y")), *lines]))
        self.queue_draw()

    def draw(self, _area, cr, width, height):
        if not self.points:
            return
        ink = self.get_color()
        red, green, blue = self.accent()
        left, right, top, bottom = self.LEFT, width - self.RIGHT, self.TOP, height - self.BOTTOM

        def label(x, y, text, align=0.0):
            cr.set_source_rgba(ink.red, ink.green, ink.blue, 1 if high_contrast() else 0.65)
            cr.set_font_size(11 * widgets.text_scale)
            cr.move_to(x - cr.text_extents(text).width * align, y)
            cr.show_text(text)

        cr.set_line_width(1)
        for share in (0, 0.5, 1):
            y = bottom - share * (bottom - top)
            cr.set_source_rgba(ink.red, ink.green, ink.blue, 0.55 if high_contrast() else 0.15)
            cr.move_to(left, y)
            cr.line_to(right, y)
            cr.stroke()
            label(left - 8, y + 4, self.text(self.low + share * (self.top - self.low)), 1.0)
        count = len(self.points)

        def place(index, value):
            return self.x_of(index, width), bottom - max(0, min((value - self.low) / (self.top - self.low), 1)) * (bottom - top)

        # Zone légère sous chaque tronçon continu, puis le trait.
        segments, current = [], []
        for index, (_time, value) in enumerate(self.points):
            if value is None:
                if current:
                    segments.append(current)
                current = []
            else:
                current.append(place(index, value))
        if current:
            segments.append(current)
        for segment in segments:
            if len(segment) > 1:
                cr.move_to(segment[0][0], bottom)
                for x, y in segment:
                    cr.line_to(x, y)
                cr.line_to(segment[-1][0], bottom)
                cr.close_path()
                cr.set_source_rgba(red, green, blue, 0.14)
                cr.fill()
        cr.set_source_rgb(red, green, blue)
        cr.set_line_width(2)
        cr.set_line_join(1)
        for segment in segments:
            for n, (x, y) in enumerate(segment):
                (cr.line_to if n else cr.move_to)(x, y)
            cr.stroke()
        if self.guide:
            cr.set_source_rgba(ink.red, ink.green, ink.blue, 0.6)
            cr.set_line_width(2)
            cr.set_dash([6, 4])
            started = False
            for index, value in enumerate(self.guide):
                if value is None:
                    continue
                (cr.line_to if started else cr.move_to)(*place(index, value))
                started = True
            cr.stroke()
            cr.set_dash([])
            cr.set_source_rgb(red, green, blue)
        if count <= 40:
            for index, (_time, value) in enumerate(self.points):
                if value is not None:
                    cr.arc(*place(index, value), 3, 0, 2 * math.pi)
                    cr.fill()
        if self.hover is not None and self.value_at(self.hover) is not None:
            x, y = place(self.hover, self.value_at(self.hover))
            cr.set_source_rgba(ink.red, ink.green, ink.blue, 0.35)
            cr.set_line_width(1)
            cr.move_to(x, top)
            cr.line_to(x, bottom)
            cr.stroke()
            cr.set_source_rgb(red, green, blue)
            cr.arc(x, y, 5, 0, 2 * math.pi)
            cr.fill()
        dates = [career.day(self.points[i][0]).strftime(tr("%d/%m/%Y")) for i in (0, -1)]
        label(left, height - 8, dates[0])
        label(right, height - 8, dates[1], 1.0)


class CareerPage(ReplayPage):
    title = N_("Statistics")
    icon = "dialog-information-symbolic"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.branch = Combo(tr("Branch"), [("", tr("All")), *options(BRANCHES)], "", lambda _k: self.draw())
        self.period = Combo(tr("Period"), [("all", tr("All time")), ("7", tr("Last 7 days")),
                                           ("30", tr("Last 30 days")), ("90", tr("Last 90 days"))],
                            "all", lambda _k: self.draw())
        self.add(tr("My account"), self.folder_row, self.account, self.branch, self.period,
                 description=tr("Computed only from the replays kept on this computer; "
                                "it is not your official profile."))
        self.tiles = Tiles()
        self.note = Gtk.Label(wrap=True, xalign=0, css_classes=["dim-label"])
        self.add(tr("Overview"), self.note, self.tiles)
        self.modes_rows, self.nations, self.vehicles = Rows(), Rows(), Rows()
        self.order = Combo(tr("Sort by"), [("played", tr("Most played")), ("losses", tr("Most losses")),
                                           ("worst", tr("Lowest win rate")), ("best", tr("Best win rate")),
                                           ("kd", tr("Best K/D"))], "losses", lambda _k: self.draw())
        self.remember("statistics", branch=self.branch, period=self.period, order=self.order)
        self.win_chart, self.kd_chart = Chart(), Chart()
        self.details = [
            self.add(tr("By game mode"), self.modes_rows),
            self.add(tr("By nation"), self.nations),
            self.add(tr("By vehicle"), self.order, self.vehicles,
                     description=tr("A battle counts for every vehicle you took into it. Rankings by rate or K/D "
                                    "need at least {n} battles.", n=career.MIN_FOR_RANKING)),
            self.add(tr("Win rate over time"), self.win_chart,
                     description=tr("Moving average over the last {n} battles", n=WINDOW)),
            self.add(tr("K/D over time"), self.kd_chart)]

    def rate_suffix(self, name, part, tone=""):
        """Barre et pourcentage de victoires ; sans résultat connu, le seul tiret."""
        label = Gtk.Label(label=percent(part["win_rate"]), width_chars=5, xalign=1,
                          css_classes=["numeric", "heading", *([tone] if tone else [])])
        if part["win_rate"] is None:
            return label
        return [rate_bar(part["win_rate"], f"{name} · " + tr("win rate {rate}", rate=percent(part["win_rate"]))),
                label]

    def draw_vehicles(self, shown):
        data = self.ctx.data

        def row(_index, part):
            vehicle = data.vehicles[part["id"]]
            tone = ("success" if part["win_rate"] >= 60 else "error" if part["win_rate"] <= 40 else "") \
                if part["win_rate"] is not None and part["battles"] >= career.MIN_FOR_RANKING else ""
            return action_row(vehicle.name, line(part) + " · " + tr("losses: {n}", n=part["losses"]),
                              self.rate_suffix(vehicle.name, part, tone), vehicle=vehicle)

        parts = career.ranked(career.by_vehicle(shown, data.vehicles if data else None), self.order.key)
        key = (self.ctx.mode, self.account.key, self.branch.key, self.period.key, self.order.key)
        self.vehicles.fill_paged(parts, row, 30, key, tr("No vehicle matches yet."))

    def draw(self):
        self.draw_folder()
        battles = self.account_battles()
        if self.show_empty(battles):
            return
        if self.branch.key and self.ctx.data:
            battles = [b for b in battles if matchmaking.branch_of(self.ctx.data, b["vehicles"]) == self.branch.key]
        battles = career.in_period(battles, career.PERIODS[self.period.key or "all"])
        shown = [b for b in battles if b["mode"] == self.ctx.mode]
        for group in self.details[1:]:
            group.set_visible(bool(shown))
        self.details[0].set_visible(bool(battles))
        self.tiles.set_visible(bool(shown))
        self.note.set_visible(not shown)
        if not shown:
            self.note.set_label(self.empty_text(battles))
        self.modes_rows.fill(action_row(tr(MODES[mode]), line(part)) for mode, part in career.by_mode(battles))
        if not shown:
            return
        total = matchmaking.summary(shown)
        self.tiles.fill([(tr("battles"), fmt(total["battles"])), (tr("win rate"), percent(total["win_rate"])),
                         (tr("kills / deaths"), ratio(total["kd"])),
                         (tr("kills per battle"), f"{total['kills']:.1f}"),
                         (tr("average score"), fmt(total["score"]))])
        self.nations.fill(action_row(tr(NATIONS.get(nation, nation)), line(part),
                                     self.rate_suffix(tr(NATIONS.get(nation, nation)), part))
                          for nation, part in career.by_nation(shown))
        self.draw_vehicles(shown)
        points = career.evolution(shown, WINDOW)
        self.win_chart.fill([(t, w) for t, w, _kd in points], 100, lambda v: f"{v:.0f} %")
        highest = max((kd for _t, _w, kd in points if kd is not None), default=1)
        self.kd_chart.fill([(t, kd) for t, _w, kd in points], max(1, math.ceil(highest)), lambda v: f"{v:.1f}")
