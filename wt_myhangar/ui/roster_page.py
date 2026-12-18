"""Roster : propose des lineups avec les véhicules possédés et garde ceux que l'on enregistre."""
import uuid

from ..core import roster
from ..gamedata import KINDS, NATIONS, br_from_economic
from ..i18n import N_, options, tr
from .gi_setup import Adw, Gtk
from .widgets import Combo, Page, Rows, action_row, br_text, spin, switch

GROUPS = {"ground": N_("Ground"), "air": N_("Aviation"), "naval": N_("Naval")}
BRS = [br_from_economic(rank) for rank in range(3, 45)]


class RosterPage(Page):
    title = N_("Roster")
    icon = "view-list-bullet-symbolic"

    def __init__(self, ctx):
        super().__init__(ctx)
        saved = ctx.state["roster"]
        self.nation = Combo(tr("Nation"), options(NATIONS), saved.get("nation", "germany"), self.changed)
        self.group = Combo(tr("Branch"), options(GROUPS), saved.get("group", "ground"), self.changed)
        self.top = Combo(tr("Highest BR of the lineup"), [(b, f"{b:.1f}") for b in BRS], saved.get("top", 5.7),
                         self.changed)
        self.slots = spin(tr("Number of slots"), saved.get("slots", 8), 1, roster.MAX_SLOTS, 1, 0, self.changed)
        self.unowned = switch(tr("Include tree vehicles I do not own"), saved.get("unowned", False), self.changed,
                              tr("Suggests research targets; premium and event vehicles are never suggested"))
        self.add(tr("New lineup"), self.nation, self.group, self.top, self.slots, self.unowned,
                 description=tr("Vehicles within 1.0 BR below the highest BR, for the game mode selected at the "
                                "top of the window. Owned vehicles come from your replays and your garage."))
        self.note = Gtk.Label(wrap=True, xalign=0, css_classes=["dim-label"])
        self.proposal = Rows()
        self.name = Adw.EntryRow(title=tr("Lineup name"))
        save = Gtk.Button(label=tr("Save this lineup"), halign=Gtk.Align.CENTER,
                          css_classes=["suggested-action", "pill"], margin_top=12)
        save.connect("clicked", self.save)
        form = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"], margin_top=12)
        form.append(self.name)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        for child in (self.note, self.proposal, form, save):
            body.append(child)
        self.proposal_group = self.add(tr("Suggestion"), body)
        self.saved = Rows()
        self.saved_group = self.add(tr("My lineups"), self.saved)
        self.current = []
        self.browsing = False        # « voir les suggestions quand même » : valable jusqu'à la fermeture
        self.build_welcome()

    def build_welcome(self):
        """Sans véhicule ni lineup, une page d'accueil explique par où commencer."""
        self.status = Adw.StatusPage(icon_name="view-list-bullet-symbolic", vexpand=True,
                                     title=tr("Your roster starts with your garage"),
                                     description=tr("Lineups are built from the vehicles you own. Import them from "
                                                    "your replays, or tick them in the Grind tree; you can also look "
                                                    "at suggestions from the tech tree first."))
        actions = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, halign=Gtk.Align.CENTER)
        for label, style, callback in (
                (tr("Import from my replays"), "suggested-action", lambda: self.go("garage")),
                (tr("Open the tree"), None, lambda: self.go("grind")),
                (tr("Show suggestions anyway"), None, self.browse)):
            button = Gtk.Button(label=label, css_classes=["pill", *([style] if style else [])])
            button.connect("clicked", lambda _b, call=callback: call())
            actions.append(button)
        self.status.set_child(actions)
        self.set_child(None)                  # `page` quitte son parent d'origine avant d'entrer dans la pile
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        self.stack.add_named(self.page, "content")
        self.stack.add_named(self.status, "empty")
        self.set_child(self.stack)

    def go(self, key):
        window = self.get_root()
        if hasattr(window, "show"):
            window.show(key)

    def browse(self):
        self.browsing = True
        self.refresh()

    def changed(self, *_):
        if hasattr(self, "saved"):
            self.ctx.state["roster"] = {
                "nation": self.nation.key, "group": self.group.key, "top": self.top.key,
                "slots": int(self.slots.get_value()), "unowned": self.unowned.get_active()}
            self.refresh()

    def refresh(self):
        data = self.ctx.data
        if not data:
            return
        mode, owned = self.ctx.mode, self.ctx.state.owned
        welcome = not owned and not self.ctx.state["lineups"] and not self.browsing
        self.stack.set_visible_child_name("empty" if welcome else "content")
        self.current = roster.suggest(data, owned, self.nation.key, self.group.key, mode, self.top.key,
                                      int(self.slots.get_value()), self.unowned.get_active())
        mine = sum(v.id in owned for v in self.current)
        self.note.set_label(
            tr("Spread {spread} BR · owned: {mine} of {n}", spread=f"{roster.spread(self.current, mode):.1f}",
               mine=mine, n=len(self.current)) if self.current
            else tr("No vehicle available in this range. Scan your replays in the Garage tab, or include "
                    "vehicles you do not own."))
        self.proposal.fill(
            [action_row(f"{index}. {v.name}",
                        f"BR {br_text(v.br[mode])} · {tr(KINDS[v.kind])} · " + v.cls.replace("_", " ")
                        + ("" if v.id in owned or v.reserve else " · " + tr("not owned")), vehicle=v)
             for index, v in enumerate(self.current, 1)], tr("Nothing to suggest."))
        self.draw_saved()

    def save(self, _button):
        if not self.current:
            return
        stored = list(self.ctx.state["lineups"])
        name = self.name.get_text().strip() or tr("Lineup {n}", n=len(stored) + 1)
        stored.append({"id": uuid.uuid4().hex[:8], "name": name, "nation": self.nation.key,
                       "group": self.group.key, "mode": self.ctx.mode, "top": self.top.key,
                       "vehicles": [v.id for v in self.current]})
        self.ctx.state["lineups"] = stored
        self.name.set_text("")
        self.draw_saved()
        self.toast(tr("Lineup saved"))

    def remove(self, lineup_id):
        before = list(self.ctx.state["lineups"])
        self.ctx.state["lineups"] = [l for l in before if l["id"] != lineup_id]
        self.draw_saved()

        def undo():
            self.ctx.state["lineups"] = before
            self.draw_saved()
        self.toast(tr("Lineup deleted"), undo)

    def draw_saved(self):
        data, owned = self.ctx.data, self.ctx.state.owned
        rows = []
        for lineup in self.ctx.state["lineups"]:
            vehicles = [data.vehicles[i] for i in lineup["vehicles"] if i in data.vehicles]
            mode = lineup["mode"]
            row = Adw.ExpanderRow(use_markup=False, title=lineup["name"])
            row.set_subtitle(f"{tr(NATIONS[lineup['nation']])} · {tr(GROUPS[lineup['group']])} · "
                             f"BR {lineup['top']:.1f} · {tr(('Arcade', 'Realistic', 'Simulator')[mode])} · "
                             + tr("{n} vehicles", n=len(vehicles)))
            for v in vehicles:
                row.add_row(action_row(v.name, f"BR {br_text(v.br[mode])} · " + v.cls.replace("_", " ")
                                       + ("" if v.id in owned or v.reserve else " · " + tr("not owned")), vehicle=v))
            delete = Gtk.Button(label=tr("Delete"), css_classes=["destructive-action"], valign=Gtk.Align.CENTER)
            delete.connect("clicked", lambda _b, i=lineup["id"]: self.remove(i))
            row.add_row(action_row(tr("This lineup"), suffix=delete))
            rows.append(row)
        self.saved.fill(rows, tr("No saved lineup yet."))
