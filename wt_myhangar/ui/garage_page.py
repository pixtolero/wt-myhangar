from .. import replays
from ..core import grind
from ..gamedata import BRANCHES, KINDS, NATIONS, ROMAN
from ..i18n import N_, options, tr
from .gi_setup import Adw, GLib, Gtk
from .widgets import Combo, Page, Rows, action_row, br_text, run_async, select_folder


class GaragePage(Page):
    title = N_("My garage")
    icon = "user-home-symbolic"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.found, self.scanning = None, False
        self.scan_ticket = 0

        self.folder_row = Adw.ActionRow(use_markup=False, title=tr("Replay folder"))
        choose = Gtk.Button(label=tr("Choose…"), valign=Gtk.Align.CENTER)
        choose.connect("clicked", lambda _b: select_folder(self, self.folder, self.folder_chosen))
        self.scan_button = Gtk.Button(label=tr("Scan"), valign=Gtk.Align.CENTER, css_classes=["suggested-action"])
        self.scan_button.connect("clicked", lambda _b: self.scan())
        self.folder_row.add_suffix(choose)
        self.folder_row.add_suffix(self.scan_button)
        self.account = Combo(tr("Account"), on_change=lambda _k: self.refresh())
        self.result = Adw.ActionRow(use_markup=False)
        self.apply = Gtk.Button(label=tr("Add to garage"), valign=Gtk.Align.CENTER, css_classes=["suggested-action"])
        self.apply.connect("clicked", lambda _b: self.add_found())
        self.result.add_suffix(self.apply)
        self.add(tr("Import from my replays"), self.folder_row, self.account, self.result,
                 description=tr("Vehicles you took into battle are added to your garage, with their prerequisites. "
                                "The files stay on your computer."))
        self.account.set_visible(False)
        self.result.set_visible(False)

        self.nation = Combo(tr("Nation"), [("", tr("All")), *options(NATIONS)], "", lambda _k: self.show_garage())
        self.owned = Rows()
        self.add(tr("Filters"), self.nation)
        self.remember("garage", nation=self.nation)
        self.owned_group = self.add(tr("My vehicles"), self.owned)

    @property
    def folder(self) -> str:
        return self.ctx.state.data.get("replay_dir") or replays.guess_folder()

    def refresh(self):
        if not self.ctx.data:
            return
        self.folder_row.set_subtitle(self.folder or tr("Not found: select the game's “Replays” folder"))
        self.scan_button.set_sensitive(bool(self.folder) and not self.scanning)
        if self.found:
            self.show_found()
        self.show_garage()

    def invalidate_scan(self):
        self.scan_ticket += 1
        self.scanning, self.found = False, None
        self.scan_button.set_sensitive(bool(self.folder))

    def folder_chosen(self, path):
        self.invalidate_scan()
        self.ctx.next_replay_generation()
        self.ctx.state["replay_dir"] = path
        self.ctx.replays = None
        self.refresh()
        self.scan()

    def scan(self):
        if self.scanning or not self.folder:
            return
        folder = self.folder
        self.scan_ticket += 1
        ticket = self.scan_ticket
        generation = self.ctx.next_replay_generation()
        include = self.ctx.state.data.get("save_squadmates", False)
        self.scanning, self.found = True, None
        self.scan_button.set_sensitive(False)
        self.account.set_visible(False)
        self.apply.set_visible(False)
        self.result.set_visible(True)
        self.result.set_title(tr("Scanning…"))
        self.result.set_subtitle("")

        def local_current():
            return ticket == self.scan_ticket

        def current():
            return (local_current() and generation == self.ctx.replay_generation
                    and folder == (self.ctx.state.data.get("replay_dir") or replays.guess_folder())
                    and include == self.ctx.state.data.get("save_squadmates", False))

        def progress(done, total):
            if done % 20 == 0 and current():
                GLib.idle_add(lambda: self.result.set_subtitle(tr("{done} / {total} files", done=done, total=total))
                              if current() else False)

        def done(found):
            if not local_current():
                return
            self.scanning = False
            if not current():
                self.refresh()
                return
            self.scanned(folder, found)

        def failed_scan(error):
            if not local_current():
                return
            self.scanning = False
            if current():
                self.failed(error)
            else:
                self.refresh()

        run_async(lambda: replays.scan(folder, progress, include_squadmates=include), done, failed_scan,
                  is_current=local_current)

    def failed(self, error):
        self.scanning = False
        self.scan_button.set_sensitive(bool(self.folder))
        self.result.set_title(tr("Scan failed"))
        self.result.set_subtitle(str(error))

    def scanned(self, folder, found):
        self.scanning, self.found = False, found
        self.ctx.replays = (folder, found)
        accounts = sorted(found["accounts"].items(), key=lambda item: -item[1]["replays"])
        self.account.set_items([(uid, tr("{name} (replays: {n})", name=a['name'], n=a['replays'])) for uid, a in accounts])
        # Plusieurs comptes : des replays d'autres joueurs peuvent être dans le dossier.
        self.account.set_visible(len(accounts) > 1)
        self.refresh()

    def account_vehicles(self) -> dict:
        account = (self.found or {}).get("accounts", {}).get(self.account.key)
        return account["vehicles"] if account else {}

    def found_ids(self) -> set:
        return {unit for unit in self.account_vehicles() if unit in self.ctx.data.vehicles}

    def new_ids(self) -> set:
        data = self.ctx.data
        ids = grind.with_prerequisites(data, self.found_ids()) - self.ctx.state.owned
        return {i for i in ids if not data.vehicles[i].reserve}     # toujours possédés

    def show_found(self):
        self.result.set_visible(True)
        files, read = self.found["files"], self.found["read"]
        if not read:
            self.result.set_title(tr("No usable replay") if files else tr("No .wrpl file in this folder"))
            self.result.set_subtitle(tr("Files examined: {n}", n=files))
            self.apply.set_visible(False)
            return
        played, new = len(self.found_ids()), len(self.new_ids())
        self.result.set_title(tr("Vehicles found: {played} · to add: {new}", played=played, new=new))
        self.result.set_subtitle(tr("Replays read: {read} (files examined: {files}). A vehicle on loan (event) "
                                    "may show up: remove it from the list.", read=read, files=files))
        self.apply.set_visible(new > 0)

    def set_owned(self, owned):
        self.ctx.state["owned"] = sorted(owned)
        self.refresh()

    def add_found(self):
        added = self.new_ids()
        self.set_owned(self.ctx.state.owned | added)
        self.toast(tr("{n} vehicles added to your garage", n=len(added)))

    def remove_vehicle(self, vehicle):
        before = set(self.ctx.state.owned)
        self.set_owned(before - {vehicle.id})
        self.toast(tr("{name} removed from your garage", name=vehicle.name), lambda: self.set_owned(before))

    def describe(self, v) -> str:
        return (f"{tr(NATIONS[v.nation])} · {tr(BRANCHES[v.branch])} · " + tr("Rank {rank}", rank=ROMAN[v.rank])
                + f" · BR {br_text(v.br[self.ctx.mode])} · {tr(KINDS[v.kind])}")

    def show_garage(self):
        data, owned = self.ctx.data, self.ctx.state.owned
        mine = sorted((data.vehicles[i] for i in owned if i in data.vehicles),
                      key=lambda v: (v.nation, v.branch, -v.rank, v.name))
        shown = [v for v in mine if self.nation.key in ("", v.nation)]
        played = self.account_vehicles()
        rows = []
        for v in shown[:100]:
            button = Gtk.Button(icon_name="user-trash-symbolic", valign=Gtk.Align.CENTER, css_classes=["flat"],
                                tooltip_text=tr("Remove from garage"))
            button.connect("clicked", lambda _b, unit=v: self.remove_vehicle(unit))
            count = played.get(v.id)
            text = self.describe(v) + (" · " + tr("replays: {n}", n=count) if count else "")
            rows.append(action_row(v.name, text, button, vehicle=v))
        more = " · " + tr("showing the first 100, filter by nation") if len(shown) > 100 else ""
        self.owned_group.set_title(tr("My vehicles") + f" ({len(mine)})")
        self.owned_group.set_description(tr("Reserve vehicles are always counted") + more)
        self.owned.fill(rows, tr("Your garage is empty."))
