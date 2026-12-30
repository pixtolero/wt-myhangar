import json
import os
import zipfile

from .. import net
from ..config import ASSETS_DIR, DATA_DIR
from pathlib import Path

from ..core import gamemods, langinstall, modsource, packs
from ..i18n import N_, tr
from .gi_setup import Adw, Gdk, Gtk
from .widgets import Combo, Page, Rows, action_row, run_async, select_folder, switch, name_widget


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
    installable = False             # les mods du catalogue qui ont un dépôt GitHub ou un post WT Live s'installent ici
    layout = ""                     # disposition des fichiers d'un pack dans son dossier (« sights » : UserSights)
    exts = ()                       # extensions des fichiers d'un pack (plusieurs packs à la fois) ; vide : mod de langue
    switch_label = intro = mods_intro = ""
    msg_on = msg_off = msg_unset = msg_no_folder = msg_folder = toast_on = toast_off = ""

    def __init__(self, ctx):
        super().__init__(ctx)
        self.busy, self.folder = False, ""
        self.latest, self.checking, self.working = {}, False, False      # dernières releases connues, par mod
        self.folder_row = Adw.ActionRow(use_markup=False, title=tr("Game folder"))
        choose = self.choose = Gtk.Button(label=tr("Choose…"), valign=Gtk.Align.CENTER)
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
        self.folder = self.locate()
        self.folder_row.set_subtitle(self.folder or self.not_found())
        text = self.text() if self.folder else ""
        can_write = self.can_write()
        if self.key:
            self.busy = True
            self.enable.set_active(bool(gamemods.enabled(text, self.block, self.key)))
            self.busy = False
            self.enable.set_sensitive(can_write)
            self.status.set_label("\n".join(self.status_lines(text, can_write)))
        self.draw_mods(text, can_write)
        if self.installable and self.folder:
            self.check_releases()

    def check_releases(self):
        """Interroge GitHub ou WT Live (cache d'une heure) pour les mods installables ; ne redessine que la liste."""
        if self.checking:
            return
        self.checking = True
        mods = [m for m in self.catalogue() if modsource.available(m)]

        def work():
            found = {}
            for mod in mods:
                try:
                    found[mod["id"]] = modsource.latest(mod)
                except (net.Unavailable, ValueError):
                    found[mod["id"]] = None
            return found

        def done(found):
            self.checking, self.latest = False, found
            self.redraw()

        run_async(work, done, lambda _e: setattr(self, "checking", False))

    def manifest_of(self, mod):
        """Ce que l'application a installé pour ce mod (manifeste), ou None."""
        if not self.folder:
            return None
        if self.exts:
            return packs.read(self.store(), mod["id"])
        manifest = langinstall.read_manifest(self.folder)
        return manifest if manifest and manifest["mod"] == mod["id"] else None

    def store(self) -> Path:
        return DATA_DIR / "pack-installs" / self.kind

    def backups(self) -> Path:
        return DATA_DIR / ("pack-backups" if self.exts else "lang-backups")

    def target(self) -> Path:
        return Path(self.folder).joinpath(*self.folder_parts)

    def redraw(self):
        text = self.text() if self.folder else ""
        self.draw_mods(text, self.can_write())

    def locate(self) -> str:
        return gamemods.find_game(self.ctx.state["game_dir"])

    def not_found(self) -> str:
        return tr("Not found: select the War Thunder folder, the one that contains config.blk")

    def can_write(self) -> bool:
        return bool(self.folder) and gamemods.writable(self.folder)

    def catalogue(self) -> list:
        return gamemods.load_catalogue(read_json(ASSETS_DIR / "mods.json"), read_json(DATA_DIR / "mods.json"),
                                       self.kind)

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
        catalogue = self.catalogue()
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
            if self.installable and modsource.available(mod):
                mine = self.manifest_of(mod)
                parts.append(self.release_line(mod, mine))
                buttons += self.install_buttons(mod, mine, can_write)
            row = action_row(mod["name"], "\n".join(p for p in parts if p), buttons)
            if mod["warning"]:
                row.add_prefix(name_widget(Gtk.Image(icon_name="dialog-warning-symbolic", css_classes=["warning"]),
                                           tr("Warning")))
            rows.append(row)
        self.mods.fill(rows, tr("No mod listed."))


    def release_line(self, mod, mine) -> str:
        release = self.latest.get(mod["id"])
        lines = []
        if mine:
            lines.append(tr("Installed: {version}", version=mine.get("version") or "?"))
        if release:
            lines.append(tr("Latest: {version} ({date})", version=release["version"] or release["date"] or "?",
                            date=release["date"] or "?"))
        elif mod["id"] in self.latest:
            lines.append(tr("The latest version could not be checked."))
        elif self.checking:
            lines.append(tr("Checking the latest version…"))
        if mine and release and langinstall.state_of(mine, release) == "update":
            lines.append(tr("An update is available."))
        return " · ".join(lines)

    def install_buttons(self, mod, mine, can_write) -> list:
        release = self.latest.get(mod["id"])
        ready = can_write and not self.working and bool(self.folder)
        buttons = []
        state = langinstall.state_of(mine, release)
        if state != "current" or not mine:
            label = tr("Update") if state == "update" else tr("Install")
            button = Gtk.Button(label=label, sensitive=ready and bool(release), css_classes=["suggested-action"])
            button.connect("clicked", lambda _b, m=mod, r=release, up=state == "update": self.install(m, r, not up))
            buttons.append(button)
        if mine and release and not self.exts:
            more = Gtk.Button(label=tr("Packages…"), sensitive=ready)
            more.connect("clicked", lambda _b, m=mod, r=release: self.install(m, r))
            buttons.append(more)
        if mine:
            remove = Gtk.Button(label=tr("Uninstall"), sensitive=ready, css_classes=["destructive-action"])
            remove.connect("clicked", lambda _b, m=mod: self.uninstall(m))
            buttons.append(remove)
        return buttons

    def install(self, mod, release, choose=True):
        """Télécharge le mod ; s'il propose des paquets de langue, laisse choisir (`choose`) ou reprend le choix
        déjà installé (mise à jour), puis installe."""
        if not release or self.working:
            return
        manifest = self.manifest_of(mod)
        previous = list(manifest.get("packages", [])) if manifest and not self.exts else []
        self.working = True
        self.redraw()

        def work():
            data = net.fetch(release["url"], max_age=net.DAY, timeout=120)
            return data, ([] if self.exts else langinstall.packages(data))

        def done(result):
            data, names = result
            if names and choose:
                self.working = False
                self.choose_packages(mod, names, previous,
                                     lambda chosen: self.commit(mod, release, data, chosen))
            else:
                self.commit(mod, release, data, [n for n in previous if n in names])

        run_async(work, done, self.install_failed)

    def commit(self, mod, release, data, chosen):
        folder, backups = self.folder, self.backups()
        self.working = True
        self.redraw()

        def work():
            if self.exts:
                made = packs.install(self.target(), data, mod["id"], release["version"] or release["date"], backups,
                                     self.store(), self.exts, mod["folder"], release["key"], self.layout)
            else:
                made = langinstall.install(folder, data, mod["id"], release["version"], backups, mod["folder"], chosen,
                                          release["key"])
            if self.key and not gamemods.enabled(gamemods_text(folder), self.block, self.key):
                gamemods.apply(folder, {self.key: True}, self.block)
            return len(made["files"])

        def done(count):
            self.working = False
            self.toast(tr("{name} installed ({n} files). Restart the game.", name=mod["name"], n=count))
            self.refresh()

        run_async(work, done, self.install_failed)

    def choose_packages(self, mod, names, selected, on_chosen):
        """Fenêtre de choix des paquets de langue ; les dépendances se cochent et se décochent avec eux."""
        requires = mod["requires"]
        dialog = Adw.Dialog(title=tr("Language packages"), content_width=520, content_height=640)
        view = Adw.ToolbarView()
        header = Adw.HeaderBar(show_end_title_buttons=False, show_start_title_buttons=False)
        cancel = Gtk.Button(label=tr("Cancel"))
        go = Gtk.Button(label=tr("Install"), css_classes=["suggested-action"])
        header.pack_start(cancel)
        header.pack_end(go)
        view.add_top_bar(header)
        group = Adw.PreferencesGroup(description=tr(
            "Each package is a folder of extra names copied into lang. The base mod is always installed; "
            "a package that needs others selects them for you."))
        rows, busy = {}, [False]

        def sync(name):
            if busy[0]:
                return
            busy[0] = True
            wanted = rows[name].get_active()
            affected = langinstall.with_requirements({name}, requires) if wanted else langinstall.dependents(name, requires)
            for other in affected:
                if other in rows:
                    rows[other].set_active(wanted)
            busy[0] = False

        for name in names:
            row = Adw.SwitchRow(title=langinstall.label(name), active=name in selected)
            needs = [langinstall.label(n) for n in requires.get(name, []) if n in names]
            if needs:
                row.set_subtitle(tr("Needs: {names}", names=", ".join(needs)))
            row.connect("notify::active", lambda _r, _p, n=name: sync(n))
            rows[name] = row
            group.add(row)
        search = Gtk.SearchEntry(placeholder_text=tr("Search"), margin_start=12, margin_end=12, margin_top=6)
        search.connect("search-changed", lambda e: [r.set_visible(e.get_text().lower() in r.get_title().lower())
                                                    for r in rows.values()])
        page = Adw.Clamp(child=group, margin_start=12, margin_end=12, margin_top=12, margin_bottom=12)
        scroller = Gtk.ScrolledWindow(vexpand=True, child=page)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        body.append(search)
        body.append(scroller)
        view.set_content(body)
        dialog.set_child(view)

        def accept(_b):
            chosen = sorted(n for n, r in rows.items() if r.get_active())
            dialog.close()
            on_chosen(chosen)

        cancel.connect("clicked", lambda _b: (dialog.close(), self.redraw()))
        go.connect("clicked", accept)
        dialog.present(self.get_root())

    def uninstall(self, mod):
        if self.working or not self.folder:
            return
        folder, backups = self.folder, self.backups()
        self.working = True
        self.redraw()

        def work():
            if self.exts:
                return packs.uninstall(self.target(), mod["id"], backups, self.store())
            return langinstall.uninstall(folder, backups)

        def done(result):
            self.working = False
            message = tr("Mod uninstalled: {removed} files removed, {restored} originals restored.",
                         removed=result["removed"], restored=result["restored"])
            if result["kept"]:
                message += " " + tr("{n} edited files were kept aside in {folder}.", n=result["kept"], folder=str(backups))
            self.toast(message)
            self.refresh()

        run_async(work, done, self.install_failed)

    def install_failed(self, error):
        self.working = False
        if isinstance(error, packs.Conflict):
            names = {m["id"]: m["name"] for m in self.catalogue()}
            self.toast(tr("It would overwrite files of {mods}: uninstall them first.",
                          mods=", ".join(names.get(i, i) for i in sorted(set(error.files.values())))))
        elif isinstance(error, zipfile.BadZipFile):
            self.toast(tr("The file is not a zip archive (7z and rar are not supported): install it by hand."))
        elif isinstance(error, net.Unavailable):
            self.toast(tr("Could not download the mod."))
        elif isinstance(error, RuntimeError):
            self.toast(tr("Close War Thunder first: it rewrites config.blk when it closes."))
        elif isinstance(error, FileNotFoundError):
            self.toast(tr("Nothing to install: start the game once with the setting enabled so it creates its "
                          "lang folder, or the mod has no language files."))
        else:
            self.toast(tr("Could not install the mod: {error}", error=str(error)))
        self.refresh()


def gamemods_text(folder: str) -> str:
    try:
        return (gamemods.Path(folder) / gamemods.CONFIG).read_text(encoding="utf-8")
    except (OSError, ValueError):
        return ""


class SoundModsPage(ModsPage):
    title = N_("Sound Mods")
    icon = "audio-speakers-symbolic"
    kind, block, key = "sound", gamemods.SOUND, gamemods.MOD_KEY
    installable, exts = True, (".bank",)
    folder_parts = gamemods.MOD_FOLDER
    switch_label = N_("Enable sound mods")
    intro = N_("Sets enable_mod in the sound block of the game's config.blk. Close the game first: it rewrites that "
               "file when it closes. A copy of the file is kept next to it before each change.")
    mods_intro = N_("Install, update or uninstall a pack from here (several can be installed together; one that "
                    "would overwrite another's files is refused), or extract it into the sound/mod folder by hand. "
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
    installable = True
    folder_parts = ("lang",)
    switch_label = N_("Enable localization mods")
    intro = N_("Sets testLocalization in the debug block of the game's config.blk, which makes the game create and "
               "read its lang folder. Close the game first: it rewrites that file when it closes. A copy of the file "
               "is kept next to it before each change.")
    mods_intro = N_("Install, update or uninstall a mod from here (one at a time; the files it replaces are saved "
                    "first), or copy its files into the lang folder by hand. "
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
    installable, exts, layout = True, (".blk",), "sights"
    folder_parts = ("UserSights",)
    intro = N_("Custom sights need no setting in config.blk. They live in the UserSights folder of your War Thunder "
               "account; choose the reticle in Options > Ground Vehicle Battle Settings > Sight Settings.")
    mods_intro = N_("Install, update or uninstall a sight pack from here (loose sights go into all_tanks), or copy it "
                    "into UserSights by hand. Check that you trust the source: mods are not supported by Gaijin.")

    def __init__(self, ctx):
        super().__init__(ctx)
        self.folder_row.set_title(tr("User folder"))
        self.choose.set_label(tr("Next account"))
        self.choose.set_visible(False)
        self.choose.connect("clicked", lambda _b: self.next_account())

    def accounts(self) -> list:
        return [str(p) for p in gamemods.sights_accounts()]

    def locate(self) -> str:
        found = self.accounts()
        return self.ctx.state["sights_account"] if self.ctx.state["sights_account"] in found else (
            found[0] if found else "")

    def next_account(self):
        found = self.accounts()
        if len(found) > 1 and self.folder in found:
            self.ctx.state["sights_account"] = found[(found.index(self.folder) + 1) % len(found)]
            self.refresh()

    def not_found(self) -> str:
        return tr("Not found: start War Thunder once so that it creates ~/.config/WarThunder/Saves/<account>")

    def can_write(self) -> bool:
        return bool(self.folder) and os.access(self.folder, os.W_OK)

    def text(self) -> str:
        return ""

    def status_lines(self, text, can_write) -> list:
        return []

    def refresh(self):
        super().refresh()
        self.choose.set_visible(len(self.accounts()) > 1)
