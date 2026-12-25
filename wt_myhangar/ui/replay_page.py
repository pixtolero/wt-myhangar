"""Base des onglets alimentés par les replays : dossier, analyse et choix du compte."""
from .. import replays
from ..gamedata import MODES
from ..i18n import N_, tr
from .gi_setup import Adw, Gtk
from .widgets import Combo, Page, run_async, select_folder


class ReplayPage(Page):
    def __init__(self, ctx):
        super().__init__(ctx)
        self.scanning, self.error = False, ""
        self.scan_ticket = 0
        self.folder_row = Adw.ActionRow(use_markup=False, title=tr("Replay folder"))
        choose = Gtk.Button(label=tr("Choose…"), valign=Gtk.Align.CENTER)
        choose.connect("clicked", lambda _b: select_folder(self, self.folder, self.folder_chosen))
        self.scan_button = Gtk.Button(label=tr("Scan"), valign=Gtk.Align.CENTER, css_classes=["suggested-action"])
        self.scan_button.connect("clicked", lambda _b: self.scan())
        self.details_button = Gtk.Button(icon_name="help-about-symbolic", valign=Gtk.Align.CENTER,
                                         css_classes=["flat"], tooltip_text=tr("Why were some files skipped?"),
                                         visible=False)
        self.details_button.connect("clicked", lambda _b: self.show_report())
        self.folder_row.add_suffix(self.details_button)
        self.folder_row.add_suffix(choose)
        self.folder_row.add_suffix(self.scan_button)
        self.account = Combo(tr("Account"), on_change=lambda _k: self.draw())
        # Sans aucun replay lu, une page d'accueil guide l'utilisateur au lieu de pages vides.
        self.status = Adw.StatusPage(vexpand=True)
        self.status_actions = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, halign=Gtk.Align.CENTER)
        self.status.set_child(self.status_actions)
        self.set_child(None)  # `page` quitte son parent d'origine avant d'entrer dans la pile
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        self.stack.add_named(self.page, "content")
        self.stack.add_named(self.status, "empty")
        self.set_child(self.stack)

    @property
    def folder(self) -> str:
        return self.ctx.state.data.get("replay_dir") or replays.guess_folder()

    def invalidate_scan(self):
        self.scan_ticket += 1
        self.scanning, self.error = False, ""
        self.scan_button.set_sensitive(bool(self.folder))

    def folder_chosen(self, path):
        self.invalidate_scan()
        self.ctx.next_replay_generation()
        self.ctx.state["replay_dir"] = path
        self.ctx.replays = None
        self.scan()

    def scan(self):
        folder = self.folder
        if self.scanning or not folder:
            return
        self.scan_ticket += 1
        ticket = self.scan_ticket
        generation = self.ctx.next_replay_generation()
        include = self.ctx.state.data.get("save_squadmates", False)
        self.scanning, self.error = True, ""

        def local_current():
            return ticket == self.scan_ticket

        def current():
            return (local_current() and generation == self.ctx.replay_generation
                    and folder == self.folder and include == self.ctx.state.data.get("save_squadmates", False))

        def done(found):
            if not local_current():
                return
            self.scanning = False
            if not current():
                self.draw()
                return
            self.ctx.replays = (folder, found)
            self.draw()

        def failed(error):
            if not local_current():
                return
            self.scanning = False
            if current():
                self.error = str(error)
            self.draw()

        run_async(lambda: replays.scan(folder, include_squadmates=include), done, failed, is_current=local_current)
        self.draw()

    def refresh(self):
        if not self.ctx.data:
            return
        # Premier affichage, ou dossier changé ailleurs : on (re)lit sans attendre de clic.
        if self.folder and not self.error and (not self.ctx.replays or self.ctx.replays[0] != self.folder):
            self.scan()
        else:
            self.draw()

    def account_battles(self) -> list:
        accounts = self.ctx.replays[1]["accounts"] if self.ctx.replays else {}
        ordered = sorted(accounts.items(), key=lambda item: -item[1]["replays"])
        self.account.set_items([(uid, tr("{name} (replays: {n})", name=a["name"], n=a["replays"]))
                                for uid, a in ordered], self.account.key)
        self.account.set_visible(len(ordered) > 1)
        return accounts[self.account.key]["battles"] if self.account.key in accounts else []

    def report(self):
        """Bilan de la dernière analyse du dossier affiché, ou None."""
        if not self.ctx.replays or self.ctx.replays[0] != self.folder:
            return None
        found = self.ctx.replays[1]
        return found if "skipped" in found else None

    def report_text(self, found) -> str:
        skipped = found["skipped"]
        parts = [tr("{files} files: {read} read", files=found["files"], read=found["read"])]
        for reason, text in (("unfinished", N_("{n} without results")), ("test", N_("{n} test drives")),
                             ("invalid", N_("{n} not valid replays")), ("unreadable", N_("{n} unreadable"))):
            if skipped.get(reason):
                parts.append(tr(text, n=skipped[reason]))
        return " · ".join(parts)

    def show_report(self):
        found = self.report()
        if not found:
            return
        lines = [tr("Files without results are battles left before the end, or replays the game is still writing: "
                    "they are read again as soon as they change."),
                 tr("Test drives do not prove that you own the vehicle, so they are ignored."),
                 tr("A replay is unreadable when its results block cannot be decoded.")]
        if found["problems"]:
            lines.append(tr("Unreadable files:") + "\n" + "\n".join(found["problems"]))
        dialog = Adw.AlertDialog(heading=tr("Replay scan"), body=self.report_text(found))
        dialog.set_extra_child(Gtk.Label(label="\n\n".join(lines), wrap=True, xalign=0, max_width_chars=60))
        dialog.add_response("close", tr("Close"))
        dialog.present(self.get_root())

    def draw_folder(self):
        found = self.report()
        folder = self.folder or tr("Not found: select the game's “Replays” folder")
        self.folder_row.set_subtitle(folder + ("\n" + self.report_text(found) if found else ""))
        problems = found and sum(n for k, n in found["skipped"].items() if k != "test")
        self.details_button.set_visible(bool(problems))
        self.scan_button.set_sensitive(bool(self.folder) and not self.scanning)

    def show_empty(self, battles) -> bool:
        """Affiche la page d'accueil quand aucun combat n'a été lu ; renvoie True dans ce cas."""
        if battles and not self.scanning:
            self.stack.set_visible_child_name("content")
            return False
        child = self.status_actions.get_first_child()
        while child:
            self.status_actions.remove(child)
            child = self.status_actions.get_first_child()
        choose = Gtk.Button(label=tr("Choose the Replays folder…"), css_classes=["pill"])
        choose.connect("clicked", lambda _b: select_folder(self, self.folder, self.folder_chosen))
        again = Gtk.Button(label=tr("Scan again"), css_classes=["pill"])
        again.connect("clicked", lambda _b: self.scan())
        if self.scanning:
            self.status.set_icon_name(None)
            self.status.set_title(tr("Reading your replays…"))
            self.status.set_description(tr("This can take a moment the first time."))
            self.status_actions.append(Gtk.Spinner(spinning=True, width_request=32, height_request=32))
        elif self.error:
            self.status.set_icon_name("dialog-error-symbolic")
            self.status.set_title(tr("Scan failed"))
            self.status.set_description(self.error)
            choose.add_css_class("suggested-action")
            self.status_actions.append(choose)
            if self.folder:
                self.status_actions.append(again)
        elif not self.folder:
            self.status.set_icon_name("folder-symbolic")
            self.status.set_title(tr("Where are your replays?"))
            self.status.set_description(tr("Select the game's “Replays” folder. This tab is built from the "
                                           "battles recorded there, and nothing leaves your computer."))
            choose.add_css_class("suggested-action")
            self.status_actions.append(choose)
        else:
            self.status.set_icon_name("document-open-symbolic")
            self.status.set_title(tr("No battle found yet"))
            self.status.set_description(tr("No replay with results in {folder}. Play a match, make sure replays "
                                           "are recorded in the game settings, then scan again.",
                                           folder=self.folder))
            again.add_css_class("suggested-action")
            self.status_actions.append(again)
            self.status_actions.append(choose)
        self.stack.set_visible_child_name("empty")
        return True

    def empty_text(self, battles) -> str:
        """Pourquoi il n'y a rien à montrer pour le mode choisi."""
        if self.scanning:
            return tr("Scanning…")
        if self.error:
            return tr("Scan failed") + f" : {self.error}"
        others = " · ".join(f"{tr(name)} : {count}" for index, name in enumerate(MODES)
                            if (count := sum(b["mode"] == index for b in battles)))
        return (tr("No battle in this mode. Battles in other modes: {list}", list=others)
                if others else tr("No battle with results in these replays."))

    def draw(self):
        raise NotImplementedError
