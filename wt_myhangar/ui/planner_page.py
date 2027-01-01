import datetime as dt
import json

from .. import net
from ..config import ASSETS_DIR, DATA_DIR, PLANNER_URL
from ..core import planner
from ..i18n import N_, tr
from .battlepass_view import add_calculator
from .gi_setup import Adw, Gtk
from .widgets import Page, Rows, action_row, fmt, run_async, spin

LABELS = {"done": N_("Goal reached"), "ahead": N_("Ahead of schedule"), "behind": N_("Behind schedule"),
          "late": N_("Out of reach at this pace"), "open": N_("In progress")}
CLASSES = {"done": "success", "ahead": "success", "behind": "warning", "late": "error", "open": "dim-label"}


class PlannerPage(Page):
    title = N_("Planner")
    icon = "x-office-calendar-symbolic"
    uses_mode = False           # n'utilise pas le mode de jeu de l'en-tête
    needs_game_data = False

    def __init__(self, ctx):
        super().__init__(ctx)
        add_calculator(self)
        buttons = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, halign=Gtk.Align.START, margin_top=6)
        for text, kind in ((tr("Add an event"), "event"), (tr("Add a battle pass"), "pass")):
            button = Gtk.Button(label=text, css_classes=["pill"])
            button.connect("clicked", lambda _b, k=kind: self.add_tracker(k))
            buttons.append(button)
        self.trackers = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.add(tr("My trackers"), self.trackers, buttons)
        self.events = Rows()
        self.add(tr("Current events"), self.events,
                 description=tr("From planner.json: bundled with the app, kept up to date from the project repository, plus your own file in the data folder."))
        self.loaded = False
        self.remote = None
        self.draw()

    def add_tracker(self, kind, entry=None):
        today = dt.date.today()
        entry = entry or {}
        tracker = {"kind": kind, "name": entry.get("name") or (tr("Battle pass") if kind == "pass" else tr("Event")),
                   "target": entry.get("target", 750 if kind == "pass" else 100000), "current": 0,
                   "per_battle": entry.get("per_battle", 10 if kind == "pass" else 1000),
                   "minutes": entry.get("minutes", 10), "daily_cap": entry.get("daily_cap", 0),
                   "start": entry.get("start") or today.isoformat(),
                   "end": entry.get("end") or (today + dt.timedelta(days=14)).isoformat()}
        self.ctx.state["trackers"] = self.ctx.state["trackers"] + [tracker]
        self.draw(expand=len(self.ctx.state["trackers"]) - 1)

    def remove(self, index):
        before = list(self.ctx.state["trackers"])
        self.ctx.state["trackers"] = before[:index] + before[index + 1:]
        self.draw()

        def undo():
            self.ctx.state["trackers"] = before
            self.draw()
        self.toast(tr("Tracker deleted"), undo)

    def draw(self, expand=None):
        while child := self.trackers.get_first_child():
            self.trackers.remove(child)
        if not self.ctx.state["trackers"]:
            self.trackers.append(Gtk.Label(label=tr("No tracker yet."), css_classes=["dim-label"]))
        for index, tracker in enumerate(self.ctx.state["trackers"]):
            listbox = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"])
            listbox.append(self.tracker_row(index, tracker, index == expand))
            self.trackers.append(listbox)

    def tracker_row(self, index, tracker, expanded):
        row = Adw.ExpanderRow(use_markup=False, expanded=expanded)
        row.set_title(tracker["name"])
        status = Gtk.Label()
        bar = Gtk.ProgressBar(valign=Gtk.Align.CENTER, css_classes=["compact"])
        row.add_suffix(bar)
        row.add_suffix(status)

        def update():
            result = planner.forecast(tracker, dt.date.today())
            bar.set_fraction(min(1, tracker["current"] / tracker["target"]) if tracker["target"] else 0)
            status.set_label(tr(LABELS[result.status]))
            status.set_css_classes([CLASSES[result.status]])
            if result.status == "done":
                row.set_subtitle(tr("Done"))
            elif not result.days_left:
                row.set_subtitle(tr("{points} points left · deadline passed or missing", points=fmt(result.remaining)))
            else:
                text = tr("{points} points per day · days left: {days}", points=fmt(result.per_day), days=result.days_left)
                if tracker["per_battle"]:
                    text += " · " + tr("battles per day: {n} (≈ {minutes} min)", n=result.battles_per_day, minutes=fmt(result.minutes_per_day))
                row.set_subtitle(text)

        def set_value(key, value):
            tracker[key] = value
            self.ctx.state.save()
            update()

        def entry(title, key):
            widget = Adw.EntryRow(title=title, text=tracker[key])

            def changed(w):
                set_value(key, w.get_text().strip())
                if key == "name":
                    row.set_title(tracker["name"])
                elif planner.parse_date(tracker[key]):
                    w.remove_css_class("error")
                else:
                    w.add_css_class("error")

            widget.connect("changed", changed)
            return widget

        for widget in (
            entry(tr("Name"), "name"), entry(tr("Start (YYYY-MM-DD)"), "start"), entry(tr("End (YYYY-MM-DD)"), "end"),
            spin(tr("Target (points)"), tracker["target"], 0, 10**8, 10, 0, lambda v: set_value("target", v),
                 tr("Battle pass: target levels × points per level") if tracker["kind"] == "pass" else ""),
            spin(tr("Already earned"), tracker["current"], 0, 10**8, 10, 0, lambda v: set_value("current", v)),
            spin(tr("Points per battle"), tracker["per_battle"], 0, 10**6, 1, 0, lambda v: set_value("per_battle", v),
                 tr("Your observed average, mode and rank multipliers included")),
            spin(tr("Minutes per battle"), tracker["minutes"], 1, 60, 1, 0, lambda v: set_value("minutes", v)),
            spin(tr("Daily cap"), tracker["daily_cap"], 0, 10**7, 10, 0, lambda v: set_value("daily_cap", v),
                 tr("0 = no cap")),
        ):
            row.add_row(widget)
        delete = Gtk.Button(label=tr("Delete"), css_classes=["destructive-action"], valign=Gtk.Align.CENTER)
        delete.connect("clicked", lambda _b: self.remove(index))
        row.add_row(action_row(tr("This tracker"), suffix=delete))
        update()
        return row

    def refresh(self):
        self.draw_events()
        run_async(self.fetch_remote, self.remote_loaded)

    @staticmethod
    def fetch_remote():
        """Liste en ligne (dépôt du projet) ; hors ligne, le cache disque ou rien."""
        try:
            return net.fetch_json(PLANNER_URL, net.HOUR)
        except (net.Unavailable, ValueError):
            return None

    def remote_loaded(self, data):
        if data != self.remote:
            self.remote = data
            self.draw_events()

    def draw_events(self):
        def read(path):
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return None

        today = dt.date.today()
        rows = []
        for entry in planner.load_entries(read(ASSETS_DIR / "planner.json"), self.remote, read(DATA_DIR / "planner.json")):
            end = planner.parse_date(entry.get("end"))
            if end and end < today:
                continue
            buttons = []
            if entry.get("url"):
                buttons.append(Gtk.LinkButton(uri=entry["url"], label=tr("Article")))
            follow = Gtk.Button(label=tr("Track"))
            follow.connect("clicked", lambda _b, e=entry: self.add_tracker(e.get("kind", "event"), e))
            buttons.append(follow)
            subtitle = tr("Until {date}", date=end.strftime(tr("%d/%m/%Y"))) if end else ""
            if entry.get("note"):
                subtitle += ("\n" if subtitle else "") + entry["note"]
            rows.append(action_row(entry["name"], subtitle, buttons))
        self.events.fill(rows, tr("No current event."))
