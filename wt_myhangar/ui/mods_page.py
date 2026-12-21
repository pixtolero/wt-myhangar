import json

from ..config import ASSETS_DIR, DATA_DIR
from ..core import gamemods
from ..i18n import N_, tr
from .gi_setup import Adw, Gdk, Gtk
from .widgets import Page, Rows, action_row, select_folder, switch


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


class SoundModsPage(Page):
    title = N_("Sound Mods")
    icon = "audio-speakers-symbolic"
    needs_game_data = False

    def __init__(self, ctx):
        super().__init__(ctx)
        self.busy = False
        self.folder_row = Adw.ActionRow(use_markup=False, title=tr("Game folder"))
        choose = Gtk.Button(label=tr("Choose…"), valign=Gtk.Align.CENTER)
        choose.connect("clicked", lambda _b: select_folder(
            self, self.folder, self.folder_chosen, tr("War Thunder game folder")))
        self.folder_row.add_suffix(choose)
        self.enable = switch(tr("Enable sound mods"), False, self.toggled)
        self.status = Gtk.Label(wrap=True, xalign=0, css_classes=["dim-label"])
        self.add(tr("Game"), self.folder_row, self.enable,
                 description=tr("Sets enable_mod in the sound block of the game's config.blk. Close the game first: "
                                "it rewrites that file when it closes. A copy of the file is kept next to it "
                                "before each change."))
        self.mods = Rows()
        self.add(tr("Status"), self.status)
        self.add(tr("Recommended mods"), self.mods,
                 description=tr("Download a mod from its page and extract it into the sound/mod folder of the game. "
                                "Check that you trust the source: mods are not supported by Gaijin."))
        self.folder = ""

    def folder_chosen(self, path):
        self.ctx.state["game_dir"] = path
        self.refresh()

    def text(self) -> str:
        try:
            return (gamemods.Path(self.folder) / gamemods.CONFIG).read_text(encoding="utf-8")
        except (OSError, ValueError):
            return ""

    def refresh(self):
        self.folder = gamemods.find_game(self.ctx.state["game_dir"])
        self.folder_row.set_subtitle(self.folder or tr("Not found: select the War Thunder folder, the one that "
                                                       "contains config.blk"))
        text = self.text() if self.folder else ""
        can_write = bool(self.folder) and gamemods.writable(self.folder)
        self.busy = True
        self.enable.set_active(bool(gamemods.enabled(text)))
        self.busy = False
        self.enable.set_sensitive(can_write)
        lines = []
        if not self.folder:
            lines.append(tr("The game folder is needed to read and change the setting."))
        elif not can_write:
            lines.append(tr("config.blk cannot be changed from here. With the Flatpak, give the app write access "
                            "to the game folder: flatpak override --user --filesystem={folder} "
                            "io.github.pixtolero.MyHangar", folder=self.folder))
        else:
            value = gamemods.enabled(text)
            lines.append(tr("Sound mods are enabled in config.blk.") if value
                         else tr("Sound mods are disabled in config.blk.") if value is False
                         else tr("config.blk has no enable_mod setting yet: sound mods are disabled."))
            files = gamemods.mod_files(self.folder)
            lines.append(tr("The sound/mod folder does not exist yet: extract a mod there.") if files is None
                         else tr("The sound/mod folder holds {n} files.", n=files))
        self.status.set_label("\n".join(lines))
        self.draw_mods(text, can_write)

    def toggled(self, active):
        if self.busy or not self.folder:
            return
        self.write({gamemods.MOD_KEY: active},
                   tr("Sound mods enabled. Restart the game.") if active
                   else tr("Sound mods disabled. Restart the game."))

    def write(self, settings, done):
        try:
            gamemods.apply(self.folder, settings)
        except RuntimeError:
            self.toast(tr("Close War Thunder first: it rewrites config.blk when it closes."))
        except (OSError, ValueError):
            self.toast(tr("Could not change config.blk."))
        else:
            self.toast(done)
        self.refresh()

    def open(self, url):
        Gtk.show_uri(self.get_root(), url, Gdk.CURRENT_TIME)

    def draw_mods(self, text, can_write):
        rows = []
        for mod in gamemods.load_catalogue(read_json(ASSETS_DIR / "mods.json"), read_json(DATA_DIR / "mods.json")):
            parts = [f"{tr('by')} {mod['author']}" if mod["author"] else "", mod["description"], mod["note"]]
            buttons = []
            if mod["url"]:
                page = Gtk.Button(label=tr("Open page"), css_classes=["flat"])
                page.connect("clicked", lambda _b, u=mod["url"]: self.open(u))
                buttons.append(page)
            if mod["config"]:
                todo = gamemods.missing(text, {gamemods.MOD_KEY: True, **mod["config"]})
                apply = Gtk.Button(label=tr("Apply its settings") if todo else tr("Settings applied"),
                                   sensitive=bool(todo) and can_write, css_classes=["suggested-action"])
                apply.connect("clicked", lambda _b, m=mod: self.write(
                    {gamemods.MOD_KEY: True, **m["config"]}, tr("Settings applied. Restart the game.")))
                buttons.append(apply)
            rows.append(action_row(mod["name"], "\n".join(p for p in parts if p), buttons))
        self.mods.fill(rows, tr("No mod listed."))
