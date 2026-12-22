import json

from ..config import ASSETS_DIR, DATA_DIR
from ..core import gamemods
from ..i18n import N_, tr
from .gi_setup import Adw, Gdk, Gtk
from .widgets import Combo, Page, Rows, action_row, select_folder, switch


# Étiquettes connues : traduites si elles figurent ici, affichées telles quelles sinon.
TAGS = (N_("voice"), N_("music"), N_("overhaul"), N_("realistic"), N_("historical"), N_("aircraft"), N_("engines"))


def tag_label(tag: str) -> str:
    return tr(tag) if tag in TAGS else tag


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


class ModsPage(Page):
    """Onglet de mods : réglage de config.blk (si le type de mod en a un), état du dossier, liste conseillée."""
    kind = ""                       # clé du catalogue : "sound", "lang" ou "sights"
    block, key = "", ""             # réglage de config.blk ; vides : aucun réglage à faire
    folder_parts = ()               # dossier du jeu où l'on place les fichiers du mod
    needs_game_data = False
    uses_mode = False           # les mods valent pour tous les modes de jeu
    switch_label = intro = mods_intro = ""
    msg_on = msg_off = msg_unset = msg_no_folder = msg_folder = toast_on = toast_off = ""

    def __init__(self, ctx):
        super().__init__(ctx)
        self.busy, self.folder = False, ""
        self.folder_row = Adw.ActionRow(use_markup=False, title=tr("Game folder"))
        choose = Gtk.Button(label=tr("Choose…"), valign=Gtk.Align.CENTER)
        choose.connect("clicked", lambda _b: select_folder(
            self, self.folder, self.folder_chosen, tr("War Thunder game folder")))
        self.folder_row.add_suffix(choose)
        self.enable = switch(tr(self.switch_label), False, self.toggled) if self.key else None
        self.status = Gtk.Label(wrap=True, xalign=0, css_classes=["dim-label"])
        self.add(tr("Game"), self.folder_row, *([self.enable] if self.enable else []), description=tr(self.intro))
        self.mods = Rows()
        if self.key:
            self.add(tr("Status"), self.status)
        self.tag = Combo(tr("Tag"), [("", tr("All"))], "", lambda _k: self.refresh())
        self.add(tr("Recommended mods"), self.tag, self.mods, description=tr(self.mods_intro))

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
        if self.key:
            self.busy = True
            self.enable.set_active(bool(gamemods.enabled(text, self.block, self.key)))
            self.busy = False
            self.enable.set_sensitive(can_write)
            self.status.set_label("\n".join(self.status_lines(text, can_write)))
        self.draw_mods(text, can_write)

    def status_lines(self, text, can_write) -> list:
        if not self.folder:
            return [tr("The game folder is needed to read and change the setting.")]
        if not can_write:
            return [tr("config.blk cannot be changed from here. With the Flatpak, give the app write access "
                       "to the game folder: flatpak override --user --filesystem={folder} "
                       "io.github.pixtolero.MyHangar", folder=self.folder)]
        value = gamemods.enabled(text, self.block, self.key)
        files = gamemods.mod_files(self.folder, self.folder_parts)
        return [tr(self.msg_on) if value else tr(self.msg_off) if value is False else tr(self.msg_unset),
                tr(self.msg_no_folder) if files is None else tr(self.msg_folder, n=files)]

    def toggled(self, active):
        if self.busy or not self.folder:
            return
        self.write({self.key: active}, tr(self.toast_on) if active else tr(self.toast_off))

    def write(self, settings, done):
        try:
            gamemods.apply(self.folder, settings, self.block)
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
        catalogue = gamemods.load_catalogue(read_json(ASSETS_DIR / "mods.json"), read_json(DATA_DIR / "mods.json"),
                                            self.kind)
        found = sorted({t for mod in catalogue for t in mod["tags"]})
        self.tag.set_items([("", tr("All")), *[(t, tag_label(t)) for t in found]], self.tag.key)
        self.tag.set_visible(bool(found))
        for mod in catalogue:
            if self.tag.key and self.tag.key not in mod["tags"]:
                continue
            by = f"{tr('by')} {mod['author']}" if mod["author"] else ""
            if mod["tags"]:
                by += (" · " if by else "") + ", ".join(tag_label(t) for t in mod["tags"])
            parts = [by, mod["description"], mod["note"]]
            if mod["warning"]:
                parts.append(f"{tr('Warning')}: {mod['warning']}")
            buttons = []
            if mod["url"]:
                page = Gtk.Button(label=tr("Open page"), css_classes=["flat"])
                page.connect("clicked", lambda _b, u=mod["url"]: self.open(u))
                buttons.append(page)
            if mod["config"] and self.key:
                wanted = {self.key: True, **mod["config"]}
                todo = gamemods.missing(text, wanted, self.block)
                apply = Gtk.Button(label=tr("Apply its settings") if todo else tr("Settings applied"),
                                   sensitive=bool(todo) and can_write, css_classes=["suggested-action"])
                apply.connect("clicked", lambda _b, w=wanted: self.write(w, tr("Settings applied. Restart the game.")))
                buttons.append(apply)
            row = action_row(mod["name"], "\n".join(p for p in parts if p), buttons)
            if mod["warning"]:
                row.add_prefix(Gtk.Image(icon_name="dialog-warning-symbolic", css_classes=["warning"]))
            rows.append(row)
        self.mods.fill(rows, tr("No mod listed."))


class SoundModsPage(ModsPage):
    title = N_("Sound Mods")
    icon = "audio-speakers-symbolic"
    kind, block, key = "sound", gamemods.SOUND, gamemods.MOD_KEY
    folder_parts = gamemods.MOD_FOLDER
    switch_label = N_("Enable sound mods")
    intro = N_("Sets enable_mod in the sound block of the game's config.blk. Close the game first: it rewrites that "
               "file when it closes. A copy of the file is kept next to it before each change.")
    mods_intro = N_("Download a mod from its page and extract it into the sound/mod folder of the game. "
                    "Check that you trust the source: mods are not supported by Gaijin.")
    msg_on = N_("Sound mods are enabled in config.blk.")
    msg_off = N_("Sound mods are disabled in config.blk.")
    msg_unset = N_("config.blk has no enable_mod setting yet: sound mods are disabled.")
    msg_no_folder = N_("The sound/mod folder does not exist yet: extract a mod there.")
    msg_folder = N_("The sound/mod folder holds {n} files.")
    toast_on = N_("Sound mods enabled. Restart the game.")
    toast_off = N_("Sound mods disabled. Restart the game.")


class LocalizationPage(ModsPage):
    title = N_("Localization")
    icon = "preferences-desktop-locale-symbolic"
    kind, block, key = "lang", "debug", "testLocalization"
    folder_parts = ("lang",)
    switch_label = N_("Enable localization mods")
    intro = N_("Sets testLocalization in the debug block of the game's config.blk, which makes the game create and "
               "read its lang folder. Close the game first: it rewrites that file when it closes. A copy of the file "
               "is kept next to it before each change.")
    mods_intro = N_("Download a mod from its page and copy its files into the lang folder of the game. "
                    "Check that you trust the source: mods are not supported by Gaijin.")
    msg_on = N_("Localization mods are enabled in config.blk.")
    msg_off = N_("Localization mods are disabled in config.blk.")
    msg_unset = N_("config.blk has no testLocalization setting yet: localization mods are disabled.")
    msg_no_folder = N_("The lang folder does not exist yet: enable the setting and start the game once.")
    msg_folder = N_("The lang folder holds {n} files.")
    toast_on = N_("Localization mods enabled. Restart the game.")
    toast_off = N_("Localization mods disabled. Restart the game.")


class SightsPage(ModsPage):
    title = N_("Sights")
    icon = "find-location-symbolic"
    kind = "sights"
    intro = N_("Custom sights need no setting in config.blk. Install a pack as described in its page, then choose "
               "the reticle in Options > Ground Vehicle Battle Settings > Sight Settings.")
    mods_intro = N_("Download a sight pack from its page and follow the installation notes inside it. "
                    "Check that you trust the source: mods are not supported by Gaijin.")

    def __init__(self, ctx):
        super().__init__(ctx)
        self.folder_row.set_visible(False)
