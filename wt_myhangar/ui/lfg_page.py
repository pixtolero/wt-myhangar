"""Rédige une annonce de recherche d'escouade, à coller où l'on veut."""
from .. import i18n
from ..core import lfg
from ..gamedata import MODES, NATIONS, br_from_economic
from ..i18n import N_, options, tr
from .gi_setup import Adw, Gtk
from .widgets import Combo, Page, spin, switch

BRS = [br_from_economic(rank) for rank in range(0, 39)]


class LfgPage(Page):
    title = N_("Squad finder")
    icon = "system-users-symbolic"
    uses_mode = False           # n'utilise pas le mode de jeu de l'en-tête
    needs_game_data = False

    def __init__(self, ctx):
        super().__init__(ctx)
        saved = ctx.state["lfg"]
        self.goal = Combo(tr("I am looking for"), options(lfg.GOALS), saved.get("goal", "mates"), self.changed)
        self.nation = Combo(tr("Nation"), options(NATIONS), saved.get("nation", "germany"), self.changed)
        self.branch = Combo(tr("Branch"), options(lfg.BRANCHES), saved.get("branch", "ground"), self.changed)
        self.br = Combo(tr("Battle rating"), [(b, f"{b:.1f}") for b in BRS], saved.get("br", 5.0), self.changed)
        self.mode = Combo(tr("Game mode"), [(i, tr(m)) for i, m in enumerate(MODES)],
                          saved.get("mode", ctx.mode), self.changed)
        self.places = spin(tr("Players wanted"), saved.get("places", 1), 1, 30, 1, 0, self.changed)
        self.when = Adw.EntryRow(title=tr("Time (for example: tonight 21:00)"), text=saved.get("when", ""))
        self.note = Adw.EntryRow(title=tr("Extra information"), text=saved.get("note", ""))
        for row in (self.when, self.note):
            row.connect("changed", self.changed)
        self.voice = switch(tr("Voice chat required"), saved.get("voice", False), self.changed)
        codes = [(code, name) for code, (name, _column) in i18n.LANGUAGES.items()]
        self.lang = Combo(tr("Message language"), codes, saved.get("lang", i18n.language()), self.changed)
        self.add(tr("Your session"), self.goal, self.nation, self.branch, self.br, self.mode, self.places,
                 self.when, self.voice, self.note, self.lang)

        self.text = Gtk.Label(wrap=True, xalign=0, selectable=True, margin_top=12, margin_bottom=12,
                              margin_start=12, margin_end=12)
        frame = Gtk.Box(css_classes=["card"])
        frame.append(self.text)
        self.copy = Gtk.Button(label=tr("Copy"), halign=Gtk.Align.CENTER,
                               css_classes=["suggested-action", "pill"], margin_top=12)
        self.copy.connect("clicked", self.copy_text)
        self.add(tr("Message"), frame, self.copy,
                 description=tr("Paste it in Discord or in the game chat: the app does not send anything."))
        self.changed()

    def changed(self, *_):
        if not hasattr(self, "text"):
            return
        choices = {"goal": self.goal.key, "nation": self.nation.key, "branch": self.branch.key,
                   "br": self.br.key, "mode": self.mode.key, "places": int(self.places.get_value()),
                   "when": self.when.get_text(), "note": self.note.get_text(),
                   "voice": self.voice.get_active()}
        self.places.set_visible(self.goal.key != "squadron")
        self.text.set_label(lfg.message(self.lang.key, **choices))
        self.copy.set_label(tr("Copy"))
        stored = {**choices, "lang": self.lang.key}
        if stored != self.ctx.state["lfg"]:
            self.ctx.state["lfg"] = stored

    def copy_text(self, _button):
        self.get_clipboard().set(self.text.get_label())
        self.copy.set_label(tr("Copied"))
        self.toast(tr("Announcement copied to the clipboard"))
