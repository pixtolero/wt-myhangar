import datetime as dt
import faulthandler
import json
import sys
from pathlib import Path

from .. import APP_ID, __version__, gamedata, i18n, net, replays, stats
from ..config import ASSETS_DIR, DATA_DIR, RELEASES_API
from ..core import alerts, appupdate, backup, brchanges, history, meta, modupdates, predict, recap, sales
from ..i18n import N_, tr
from ..state import State
from .. import autostart
from ..tray import Tray
from .gi_setup import Adw, Gdk, Gio, GLib, GObject, Gtk
from .bombing_page import BombingPage
from .career_page import CareerPage
from .compare_page import ComparePage
from .farm_page import FarmPage
from .garage_page import GaragePage
from .balance_page import BalancePage
from .changes_page import ChangesPage
from .mods_page import LocalizationPage, SightsPage, SoundModsPage, read_json
from .replay_page import ReplayPage
from .grind_page import GrindPage
from .heatmap_page import HeatmapPage
from .history_page import HistoryPage
from .lfg_page import LfgPage
from .matchmaking_page import MatchmakingPage
from .meta_page import MetaPage
from .planner_page import PlannerPage
from .roster_page import RosterPage
from .home_page import HomePage
from .predict_page import PredictPage, load as load_news, sales_catalogue
from .squadron_page import SquadronPage
from . import shortcuts, vehicle_search, welcome
from . import widgets
from .widgets import LoadingView, Combo, action_row, run_async, switch, icon_button, name_widget

# Sidebar sections, in display order: (title, pages).
SECTIONS = [("", ["home"]),
            (N_("Progression"), ["grind", "garage", "balance", "roster", "changes", "squadron", "planner"]),
            (N_("Analysis"), ["matchmaking", "history", "statistics", "compare"]),
            (N_("Community"), ["meta", "heatmap", "predictions", "lfg"]),
            (N_("Tools"), ["farming", "bombing"]),
            (N_("Mods"), ["sound", "lang", "sights"])]
_CLASSES = {"home": HomePage, "grind": GrindPage, "garage": GaragePage, "matchmaking": MatchmakingPage, "roster": RosterPage,
            "statistics": CareerPage, "compare": ComparePage, "lfg": LfgPage, "planner": PlannerPage,
            "farming": FarmPage, "squadron": SquadronPage, "meta": MetaPage, "heatmap": HeatmapPage,
            "bombing": BombingPage, "predictions": PredictPage, "balance": BalancePage,
            "history": HistoryPage, "changes": ChangesPage,
            "sound": SoundModsPage, "lang": LocalizationPage, "sights": SightsPage}
PAGES = [(key, _CLASSES[key]) for _title, keys in SECTIONS for key in keys]
FAVORITES = N_("Favourites")


class Context:
    """Ce que les onglets partagent."""

    def __init__(self):
        self.state = State()
        i18n.set_language(self.state["language"])      # avant de construire les onglets
        self.data = None
        self.replays = None              # (dossier, résultat de l'analyse)
        self.replay_generation = 0
        replays.remove_stale_caches()
        if not self.state["save_squadmates"]:
            replays.purge_squadmates()
        self.stats, self.stats_month, self.scores = {}, "", {}

    def next_replay_generation(self) -> int:
        self.replay_generation += 1
        return self.replay_generation

    @property
    def mode(self) -> int:
        return self.state["mode"]


AUTO_SCAN_SECONDS = 150        # même rythme que le projet d'origine ; le coup d'œil au dossier est très léger


class Window(Adw.ApplicationWindow):
    wide = GObject.Property(type=bool, default=True)      # faux sous 700sp de large

    def __init__(self, app, ctx=None, size=(1100, 780)):
        super().__init__(application=app, title="My Hangar", default_width=size[0], default_height=size[1],
                         width_request=400, height_request=420)
        self.ctx = ctx or Context()
        app.apply_accent(self.ctx.state["accent"])
        app.apply_scheme(self.ctx.state["scheme"])
        app.apply_text_size(self.ctx.state["text_size"])
        app.apply_background(self.ctx.state)
        self.connect("close-request", self.close_requested)
        self.pages, self.current, self.badges = {}, "home", {}
        self.news_ids, self.announced = [], set()
        self.load_id = 0
        self.data_load_id = 0
        self.auto_scan_ticket = 0
        self.recap_ticket = 0

        self.stack = Gtk.Stack(hhomogeneous=False, vhomogeneous=False)
        self.sidebar = Gtk.ListBox(css_classes=["navigation-sidebar"])
        self.page_rows, self.headers = {}, {}
        for key, cls in PAGES:
            page = cls(self.ctx)
            self.pages[key] = page
            self.stack.add_named(page, key)
            box = Gtk.Box(spacing=12, margin_top=8, margin_bottom=8)
            box.append(Gtk.Image(icon_name=cls.icon))
            box.append(Gtk.Label(label=tr(cls.title), xalign=0, hexpand=True))
            badge = Gtk.Label(css_classes=["news-badge"], visible=False, valign=Gtk.Align.CENTER)
            box.append(badge)
            self.badges[key] = badge
            self.page_rows[key] = Gtk.ListBoxRow(child=box, name=key)
        self.fill_sidebar()
        self.loading = LoadingView(tr("Preparing your hangar"))
        self.retry = Gtk.Button(label=tr("Retry"), halign=Gtk.Align.CENTER, css_classes=["pill"], visible=False)
        self.retry.connect("clicked", lambda _b: self.load_data())
        self.loading.append(self.retry)
        self.stack.add_named(Gtk.ScrolledWindow(child=self.loading, hscrollbar_policy=Gtk.PolicyType.NEVER),
                             "loading")
        self.follow_contrast()

        side = Adw.ToolbarView()
        side_header = Adw.HeaderBar(title_widget=Adw.WindowTitle(
            title="My Hangar", subtitle=f"v{__version__}"))
        menu = Gio.Menu()
        menu.append(tr("Search a vehicle"), "win.find-vehicle")
        menu.append(tr("Refresh data"), "app.refresh")
        menu.append(tr("Check for updates"), "app.check-updates")
        menu.append(tr("Export my data…"), "app.export-data")
        menu.append(tr("Import my data…"), "app.import-data")
        menu.append(tr("Keyboard shortcuts"), "win.shortcuts")
        menu.append(tr("Setup assistant"), "app.welcome")
        menu.append(tr("Preferences"), "app.preferences")
        menu.append(tr("About My Hangar"), "app.about")
        menu.append(tr("Quit"), "app.quit")
        side_header.pack_end(icon_button("open-menu-symbolic", tr("Main menu"), Gtk.MenuButton,
                                    menu_model=menu, primary=True))
        search_button = icon_button("system-search-symbolic", tr("Search tabs (Ctrl+F)"), Gtk.ToggleButton)
        side_header.pack_start(search_button)
        self.search_entry = Gtk.SearchEntry(placeholder_text=tr("Search tabs"))
        self.search_bar = Gtk.SearchBar(child=self.search_entry)
        self.search_bar.connect_entry(self.search_entry)
        search_button.bind_property("active", self.search_bar, "search-mode-enabled",
                                    GObject.BindingFlags.BIDIRECTIONAL | GObject.BindingFlags.SYNC_CREATE)
        side.add_top_bar(side_header)
        side.add_top_bar(self.search_bar)
        side.set_content(Gtk.ScrolledWindow(child=self.sidebar, hscrollbar_policy=Gtk.PolicyType.NEVER))

        header = Adw.HeaderBar()
        self.modes = Gtk.DropDown.new_from_strings([tr(mode) for mode in gamedata.MODES])
        self.modes.set_selected(self.ctx.mode)
        self.modes.set_tooltip_text(tr("Game mode"))
        name_widget(self.modes, tr("Game mode"))
        self.modes.connect("notify::selected", self.mode_changed)
        header.pack_start(self.modes)
        self.pin = icon_button("non-starred-symbolic", tr("Add to favourites"))
        self.pin.connect("clicked", lambda _b: self.toggle_favorite())
        header.pack_end(self.pin)
        refresh = icon_button("view-refresh-symbolic", tr("Refresh data"))
        refresh.connect("clicked", lambda _b: self.load_data(force=True))
        header.pack_end(refresh)
        find_button = icon_button("edit-find-symbolic", tr("Search a vehicle (Ctrl+K)"),
                                  action_name="win.find-vehicle")
        header.pack_end(find_button)
        self.spinner = Gtk.Spinner()
        header.pack_end(self.spinner)
        self.toasts = Adw.ToastOverlay(child=self.stack)
        content = Adw.ToolbarView()
        content.add_top_bar(header)
        self.update_banner = Adw.Banner(button_label=tr("Download"), revealed=False)
        self.update_banner.connect("button-clicked", self.open_release)
        self.release_url = ""
        content.add_top_bar(self.update_banner)
        content.set_content(self.toasts)

        self.content_page = Adw.NavigationPage(title=tr("Home"), child=content)
        self.split = Adw.NavigationSplitView(min_sidebar_width=210, max_sidebar_width=220)
        self.split.set_sidebar(Adw.NavigationPage(title="My Hangar", child=side))
        self.split.set_content(self.content_page)
        self.set_content(self.split)
        narrow = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 700sp"))
        narrow.add_setter(self.split, "collapsed", True)
        narrow.add_setter(find_button, "visible", False)   # menu principal et Ctrl+K
        narrow.add_setter(refresh, "visible", False)   # « Refresh data » reste dans le menu principal
        narrow.add_setter(self, "wide", False)
        self.add_breakpoint(narrow)

        self.sidebar.set_filter_func(self.matches_search)
        self.search_entry.connect("search-changed", lambda _e: self.search_changed())
        self.search_entry.connect("activate", lambda _e: self.open_first_match())
        self.search_bar.connect("notify::search-mode-enabled", self.search_toggled)
        action = Gio.SimpleAction.new("search", None)
        action.connect("activate", lambda *_: self.search_bar.set_search_mode(not self.search_bar.get_search_mode()))
        self.add_action(action)
        app.set_accels_for_action("win.search", ["<Control>f"])
        find = Gio.SimpleAction.new("find-vehicle", None)
        find.connect("activate", lambda *_: vehicle_search.present(self))
        self.add_action(find)
        app.set_accels_for_action("win.find-vehicle", ["<Control>k"])
        self.add_tab_shortcuts(app)

        self.sidebar.connect("row-selected", self.row_selected)
        self.sidebar.connect("row-activated", self.row_activated)
        self.show(self.current)
        self.load_data()
        # Veille des actualités : une première fois peu après le démarrage, puis toutes les 30 minutes.
        GLib.timeout_add_seconds(8, self.first_news_check)
        self.news_timer = GLib.timeout_add_seconds(1800, self.periodic_news_check)
        # Nouvelle version de l'application : peu après le démarrage, puis toutes les 6 heures.
        self.update_timers = [GLib.timeout_add_seconds(15, self.first_update_check),
                              GLib.timeout_add_seconds(6 * 3600, self.periodic_update_check),
                              # Récapitulatif du dimanche : on regarde peu après le démarrage, puis toutes les 2 heures.
                              GLib.timeout_add_seconds(AUTO_SCAN_SECONDS, self.auto_scan),
                              GLib.timeout_add_seconds(45, self.first_recap_check),
                              GLib.timeout_add_seconds(2 * 3600, self.periodic_recap_check)]
        self.connect("destroy", lambda *_: [GLib.source_remove(t) for t in (self.news_timer, *self.update_timers)])

    def sidebar_sections(self) -> list:
        """Catégories à afficher ; les onglets épinglés passent dans « Favoris », en tête."""
        pinned = [k for k in self.ctx.state["favorites"] if k in self.pages and k != "home"]
        rest = [(title, [k for k in keys if k not in pinned]) for title, keys in SECTIONS]
        home, *others = rest                         # l'accueil reste en tête, sans titre de catégorie
        return [(title, keys) for title, keys in [home, (FAVORITES, pinned), *others] if keys]

    def fill_sidebar(self):
        self.sidebar.remove_all()
        self.headers, self.section_of = {}, {}
        for title, keys in self.sidebar_sections():
            if title:
                arrow = Gtk.Image()
                box = Gtk.Box(spacing=6, margin_top=10, margin_bottom=2)
                box.append(Gtk.Label(label=tr(title), xalign=0, hexpand=True, css_classes=["caption-heading", "dim-label"]))
                box.append(arrow)
                header = Gtk.ListBoxRow(child=box, name=f"section:{title}", selectable=False)
                self.headers[title] = (header, arrow)
                self.sidebar.append(header)
            for key in keys:
                self.section_of[key] = title
                self.sidebar.append(self.page_rows[key])
        self.update_arrows()

    def update_arrows(self):
        for title, (_row, arrow) in self.headers.items():
            closed = title in self.ctx.state["collapsed"]
            arrow.set_from_icon_name("pan-end-symbolic" if closed else "pan-down-symbolic")

    def row_activated(self, _list, row):
        name = row.get_name()
        if not name.startswith("section:"):
            self.split.set_show_content(True)
            return
        title, closed = name.removeprefix("section:"), self.ctx.state["collapsed"]
        self.ctx.state["collapsed"] = [t for t in closed if t != title] if title in closed else [*closed, title]
        self.update_arrows()
        self.sidebar.invalidate_filter()

    def toggle_favorite(self):
        pinned, key = self.ctx.state["favorites"], self.current
        self.ctx.state["favorites"] = [k for k in pinned if k != key] if key in pinned else [*pinned, key]
        self.fill_sidebar()
        self.show(key)
        self.update_pin()

    def update_pin(self):
        self.pin.set_visible(self.current != "home")
        pinned = self.current in self.ctx.state["favorites"]
        self.pin.set_icon_name("starred-symbolic" if pinned else "non-starred-symbolic")
        label = tr("Remove from favourites") if pinned else tr("Add to favourites")
        self.pin.set_tooltip_text(label)
        name_widget(self.pin, label)

    def matches_search(self, row) -> bool:
        needle = self.search_entry.get_text().strip().casefold()
        name = row.get_name()
        found = lambda key: needle in tr(self.pages[key].title).casefold()
        if name.startswith("section:"):
            title = name.removeprefix("section:")
            return not needle or any(found(k) for k, t in self.section_of.items() if t == title)
        if needle:
            return found(name)
        # L'onglet affiché reste visible même si sa catégorie est repliée.
        return self.section_of[name] not in self.ctx.state["collapsed"] or name == self.current

    def search_changed(self):
        self.sidebar.invalidate_filter()

    def open_first_match(self):
        index = 0
        while row := self.sidebar.get_row_at_index(index):
            if row.get_selectable() and self.matches_search(row):
                self.sidebar.select_row(row)
                self.split.set_show_content(True)
                return
            index += 1

    def search_toggled(self, *_):
        if not self.search_bar.get_search_mode():
            self.search_entry.set_text("")
        else:
            self.search_entry.grab_focus()

    def follow_contrast(self):
        """Le style système « contraste élevé » ajoute la classe `hc`, que la feuille de style complète."""
        style = Adw.StyleManager.get_default()

        def apply(*_):
            (self.add_css_class if style.get_high_contrast() else self.remove_css_class)("hc")
        style.connect("notify::high-contrast", apply)
        apply()

    def tab_order(self) -> list:
        """Les onglets dans l'ordre de la barre latérale."""
        return [key for _title, keys in self.sidebar_sections() for key in keys]

    def add_tab_shortcuts(self, app):
        def add(name, accels, callback):
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", lambda *_: callback())
            self.add_action(action)
            app.set_accels_for_action(f"win.{name}", accels)

        def open_nth(index):
            order = self.tab_order()
            if index < len(order):
                self.show(order[index])
                self.split.set_show_content(True)

        def move(step):
            self.show(shortcuts.neighbour(self.tab_order(), self.current, step))
            self.split.set_show_content(True)

        for n in range(1, 10):
            add(f"tab-{n}", [f"<Control>{n}", f"<Control>KP_{n}"], lambda i=n - 1: open_nth(i))
        add("previous-tab", ["<Control>Page_Up"], lambda: move(-1))
        add("next-tab", ["<Control>Page_Down"], lambda: move(1))
        add("shortcuts", ["<Control>question"], lambda: shortcuts.present(self))

    def show(self, key):
        self.sidebar.select_row(self.page_rows[key])

    def first_news_check(self):
        self.check_news()
        return False

    def periodic_news_check(self):
        self.check_news()
        return True

    def check_news(self):
        run_async(load_news, self.news_checked, lambda _error: None)

    def close_requested(self, *_):
        """En mode arrière-plan, fermer la fenêtre la cache : veille et notifications continuent."""
        if self.get_application().should_hide():
            self.set_visible(False)
            return True
        return False

    def first_update_check(self):
        self.check_updates()
        return False

    def periodic_update_check(self):
        self.check_updates()
        return True

    def check_updates(self, manual=False, notify=None):
        """Demande à GitHub la dernière release ; rien n'est installé automatiquement."""
        if not manual and not self.ctx.state["check_updates"]:
            return

        def work():
            data = net.fetch_json(RELEASES_API, 0 if manual else 3600)
            return appupdate.from_release(data)

        say = notify or self.toast
        run_async(work, lambda latest: self.update_checked(latest, manual, say),
                  lambda _error: manual and say(tr("Could not check for updates")))

    def update_checked(self, latest, manual, say=None):
        say = say or self.toast
        state = self.ctx.state
        if not latest or not appupdate.is_newer(latest[0], __version__):
            self.update_banner.set_revealed(False)
            if manual:
                say(tr("My Hangar is up to date (version {version})", version=__version__))
            return
        version, self.release_url = latest
        text = tr("Version {version} of My Hangar is available", version=version)
        self.update_banner.set_title(text)
        self.update_banner.set_revealed(True)
        if state["notify"] and not self.is_active() and state["update_seen"] != version:
            state["update_seen"] = version
            note = Gio.Notification.new(tr("My Hangar update available"))
            note.set_body(text)
            note.set_icon(Gio.ThemedIcon.new(APP_ID))
            note.set_default_action("app.open-release")
            self.get_application().send_notification("app-update", note)

    def open_release(self, *_):
        if self.release_url:
            Gtk.show_uri(self, self.release_url, Gdk.CURRENT_TIME)

    def set_badge(self, key, count):
        badge = self.badges[key]
        badge.set_label(str(min(count, 99)))
        badge.set_visible(count > 0)

    def mark_news_seen(self):
        state = self.ctx.state
        state["news_seen"] = alerts.remember(self.pages["predictions"].result["news"], state["news_seen"]) \
            if self.pages["predictions"].result else state["news_seen"]
        self.set_badge("predictions", 0)
        self.get_application().withdraw_notification("news")

    def news_checked(self, result):
        state, page = self.ctx.state, self.pages["predictions"]
        page.show(result)
        seen = state["news_seen"]
        if seen is None:                       # première utilisation : on ne signale pas tout l'historique
            state["news_seen"] = alerts.remember(result["news"], [])
            seen = state["news_seen"]
        fresh = alerts.unseen(result["news"], seen)
        watching = self.current == "predictions" and self.is_active()
        if watching:
            self.mark_news_seen()
            fresh = []
        self.set_badge("predictions", len(fresh))
        todo = [item for item in fresh if item["id"] not in self.announced]
        app = self.get_application()
        if todo and state["notify"] and not self.is_active():
            self.announced.update(item["id"] for item in todo)
            note = Gio.Notification.new(tr("New War Thunder news"))
            note.set_body("\n".join(item["title"] for item in todo[:3]) + (" …" if len(todo) > 3 else ""))
            note.set_icon(Gio.ThemedIcon.new(APP_ID))
            note.set_default_action("app.show-predictions")
            app.send_notification("news", note)
        self.announce_detected(result.get("detected", []))
        # Changement de la prochaine mise à jour estimée (ex. un devblog resserre la fourchette).
        key = alerts.estimate_key(predict.next_updates(result["releases"], dt.date.today()))
        change = alerts.estimate_change(state["next_seen"], key)
        if key != state["next_seen"]:
            state["next_seen"] = key
        if change and state["notify"]:
            text = tr("Update {version} is now expected around {date}", version=change[0],
                      date=change[1].strftime(tr("%d/%m/%Y")))
            if self.is_active():
                self.toast(text)
            else:
                note = Gio.Notification.new(tr("Next update estimate changed"))
                note.set_body(text)
                note.set_icon(Gio.ThemedIcon.new(APP_ID))
                note.set_default_action("app.show-predictions")
                app.send_notification("estimate", note)

    def battle_count(self) -> int:
        accounts = self.ctx.replays[1]["accounts"] if self.ctx.replays else {}
        return sum(len(a["battles"]) for a in accounts.values())

    def auto_scan(self):
        """Relit le dossier de replays quand il a changé, et met à jour l'onglet affiché."""
        state = self.ctx.state
        folder = state.data.get("replay_dir") or replays.guess_folder()
        if (state["auto_scan"] and folder and self.ctx.data and self.ctx.replays
                and not getattr(self, "auto_scanning", False)):
            self.auto_scan_ticket += 1
            ticket = self.auto_scan_ticket
            generation = self.ctx.next_replay_generation()
            include = state.data.get("save_squadmates", False)
            self.auto_scanning = True

            def current():
                return (ticket == self.auto_scan_ticket and generation == self.ctx.replay_generation
                        and folder == (state.data.get("replay_dir") or replays.guess_folder())
                        and include == state.data.get("save_squadmates", False))

            def work():
                mark = replays.fingerprint(folder)
                return None if mark == getattr(self, "scan_mark", None) else (mark, replays.scan(
                    folder, include_squadmates=include))

            def done(result):
                if ticket != self.auto_scan_ticket:
                    return
                self.auto_scanning = False
                if not current() or not result:
                    return
                self.scan_mark, found = result
                before = self.battle_count()
                self.ctx.replays = (folder, found)
                added = self.battle_count() - before
                if added > 0:
                    self.toast(tr("{n} new battles read from your replays", n=added) if added > 1
                               else tr("1 new battle read from your replays"))
                page = self.pages.get(self.current)
                if added and isinstance(page, ReplayPage):
                    page.draw()

            def failed(_error):
                if ticket == self.auto_scan_ticket:
                    self.auto_scanning = False

            run_async(work, done, failed, is_current=lambda: ticket == self.auto_scan_ticket)
        return True

    def first_recap_check(self):
        self.check_recap()
        self.check_sales()
        self.check_mod_updates()
        return False

    def periodic_recap_check(self):
        self.check_recap()
        self.check_sales()
        self.check_mod_updates()
        return True

    def check_mod_updates(self):
        """Notifie, une fois par version, qu'une mise à jour existe pour un mod installé (langue ou son)."""
        state = self.ctx.state
        if not state["mod_alerts"] or not state["notify"]:
            return
        installed = modupdates.installed(state["game_dir"])
        if not installed:
            return

        def done(found):
            for kind, mod, release in found:
                key = f"{mod['id']}|{release['key'] or release['version']}"
                if key in state["mods_seen"]:
                    continue
                state["mods_seen"] = (list(state["mods_seen"]) + [key])[-40:]
                note = Gio.Notification.new(tr("Mod update available"))
                note.set_body(tr("{name}: version {version} is available.", name=mod["name"],
                                 version=release["version"] or release["date"]))
                note.set_icon(Gio.ThemedIcon.new(APP_ID))
                note.set_default_action("app.show-localization" if kind == "lang" else f"app.show-{kind}")
                self.get_application().send_notification(f"mod-{key}", note)

        run_async(lambda: modupdates.updates(installed), done, lambda _e: None)

    def check_sales(self):
        """Notifie, une seule fois, qu'une solde est attendue dans les 3 prochains jours (estimation)."""
        state, today = self.ctx.state, dt.date.today()
        if not state["sale_alerts"] or not state["notify"]:
            return
        seen = list(state["sales_seen"])
        for sale, part in sales.starting_soon(sales.upcoming(sales_catalogue(), today), today):
            key = f"{sale['id']}|{part['kind']}|{part['expected'].year}"
            if key in seen:
                continue
            seen.append(key)
            note = Gio.Notification.new(tr("A sale may start soon"))
            fmt = tr("%d/%m/%Y")
            note.set_body(tr("{name}: expected around {date} (an estimate, not an official announcement)",
                             name=sale["name"], date=part["expected"].strftime(fmt)))
            note.set_icon(Gio.ThemedIcon.new(APP_ID))
            note.set_default_action("app.show-predictions")
            self.get_application().send_notification(f"sale-{key}", note)
        if seen != state["sales_seen"]:
            state["sales_seen"] = seen[-40:]

    def check_recap(self, manual=False, say=None):
        """Récapitulatif des 7 derniers jours : une fois par semaine, le dimanche (ou sur demande)."""
        state, today = self.ctx.state, dt.date.today()
        week = "%d-W%02d" % today.isocalendar()[:2]
        if not manual and (not state["weekly_recap"] or today.weekday() != 6 or state["recap_seen"] == week):
            return
        folder = state.data.get("replay_dir") or replays.guess_folder()
        say = say or self.toast
        self.recap_ticket += 1
        ticket = self.recap_ticket
        include = state.data.get("save_squadmates", False)

        def current():
            return (ticket == self.recap_ticket
                    and folder == (state.data.get("replay_dir") or replays.guess_folder())
                    and include == state.data.get("save_squadmates", False))

        def work():
            return replays.scan(folder, include_squadmates=include) if folder else None

        def done(found):
            if not current():
                return
            accounts = found["accounts"].values() if found else ()
            account = max(accounts, key=lambda a: a["replays"], default=None)
            result = recap.week(account["battles"] if account else [], state["grind_log"], dt.datetime.now())
            if not manual:
                state["recap_seen"] = week
            if not result["battles"] and not result["rp"]:
                if manual:
                    say(tr("No battle or RP logged in the last 7 days."))
                return
            lines = []
            if result["battles"]:
                kd = "—" if result["kd"] is None else f"{result['kd']:.2f}"
                rate = "—" if result["win_rate"] is None else f"{result['win_rate']:.0f} %"
                lines.append(tr("{n} battles, {rate} wins, K/D {kd}", n=result["battles"], rate=rate, kd=kd))
                if result["top_map"]:
                    lines.append(tr("Most played map: {name}", name=history.map_name(result["top_map"])))
            if result["rp"]:
                lines.append(tr("+{rp} RP logged", rp=f"{result['rp']:,}".replace(",", " ")))
            text = " · ".join(lines)
            if manual or self.is_active():
                say(tr("Last 7 days: {summary}", summary=text))
                return
            if not state["notify"]:
                return
            note = Gio.Notification.new(tr("Your week in War Thunder"))
            note.set_body(text)
            note.set_icon(Gio.ThemedIcon.new(APP_ID))
            note.set_default_action("app.show-history")
            self.get_application().send_notification("weekly-recap", note)

        def failed(_error):
            if current() and manual:
                say(tr("Could not read the replays."))

        run_async(work, done, failed, is_current=lambda: ticket == self.recap_ticket)

    def announce_detected(self, events):
        """Sortie d'une mise à jour ou premier devblog détectés dans les actualités : signalés une fois."""
        state = self.ctx.state
        seen = list(state["detected_seen"])
        fresh = [e for e in events if f"{e['version']}:{e['kind']}" not in seen]
        if not fresh:
            return
        state["detected_seen"] = (seen + [f"{e['version']}:{e['kind']}" for e in fresh])[-50:]
        if not state["notify"]:
            return
        for event in fresh:
            text = (tr("Update {version} is out", version=event["version"]) if event["kind"] == "release"
                    else tr("The first devblog of update {version} is published", version=event["version"]))
            if self.is_active():
                self.toast(text)
            else:
                note = Gio.Notification.new(tr("War Thunder update"))
                note.set_body(text)
                note.set_icon(Gio.ThemedIcon.new(APP_ID))
                note.set_default_action("app.show-predictions")
                self.get_application().send_notification(f"detected-{event['version']}-{event['kind']}", note)

    def row_selected(self, _list, row):
        if row:
            self.current = row.get_name()
            self.update_pin()
            self.sidebar.invalidate_filter()
            self.content_page.set_title(tr(self.pages[self.current].title))
            self.update_view()

    def update_view(self):
        page = self.pages[self.current]
        self.modes.set_visible(page.uses_mode)
        if page.needs_game_data and not self.ctx.data:
            self.stack.set_visible_child_name("loading")
            return
        self.stack.set_visible_child_name(self.current)
        page.refresh()
        if self.current == "predictions":
            self.mark_news_seen()

    def mode_changed(self, *_):
        self.ctx.state["mode"] = self.modes.get_selected()
        self.ctx.stats, self.ctx.stats_month, self.ctx.scores = {}, "", {}
        self.pages["bombing"].mode_changed()
        self.update_view()
        self.load_stats()

    def toast(self, message, undo=None):
        """Message bref ; avec `undo`, un bouton Annuler rappelle cette fonction."""
        toast = Adw.Toast(title=message, use_markup=False, timeout=6 if undo is None else 8)
        if undo is not None:
            toast.set_button_label(tr("Undo"))
            toast.connect("button-clicked", lambda _t: undo())
        self.toasts.add_toast(toast)

    def invalidate_replay_scans(self):
        self.ctx.next_replay_generation()
        self.auto_scan_ticket += 1
        self.recap_ticket += 1
        self.auto_scanning = False
        self.ctx.replays = None
        self.scan_mark = None
        for page in self.pages.values():
            invalidate = getattr(page, "invalidate_scan", None)
            if invalidate:
                invalidate()

    def load_data(self, force=False):
        self.data_load_id += 1
        ticket = self.data_load_id
        current = lambda: ticket == self.data_load_id
        self.spinner.start()
        self.retry.set_visible(False)
        self.loading.skeleton.set_visible(True)
        self.loading.set_description(tr("Reading game data…"))

        def done(data):
            if not current():
                return
            data.rename(i18n.language())       # la langue a pu changer pendant le chargement
            self.ctx.data = data
            self.track_br(data)
            self.update_view()
            self.load_stats()
            if force:
                self.toast(tr("Data up to date (version {version})", version=data.version))

        def failed(error):
            if not current():
                return
            self.spinner.stop()
            self.loading.set_description(tr("Could not load the game data.") + f"\n{error}")
            self.retry.set_visible(True)
            self.loading.skeleton.set_visible(False)
            if force:
                self.toast(tr("Refresh failed"))

        def work():
            def progress(text):
                if current():
                    self.loading.set_description(text)
                return False
            return gamedata.load(0 if force else net.DAY,
                                 lambda text: GLib.idle_add(lambda: progress(text)))

        run_async(work, done, failed, is_current=current)

    def track_br(self, data):
        """Compare les BR à ceux de la version précédemment vue ; signale les changements par un message."""
        state = self.ctx.state
        before = state["br_watch"]
        record = brchanges.sync(before, data)
        if record is before:
            return
        state["br_watch"] = record
        count = brchanges.pending(record, self.ctx.mode)
        if before.get("version") and count:
            self.toast(tr("{n} BR changes since version {since}: see the BR changes tab",
                          n=count, since=record["since"]))

    def load_stats(self):
        if not self.ctx.data:
            return
        self.load_id += 1
        ticket, mode, data = self.load_id, self.ctx.mode, self.ctx.data
        self.spinner.start()

        def work():
            month, rows = stats.load(mode, stats.latest_month(dt.date.today()))
            return month, rows, meta.scores(data, rows, mode)

        def done(result):
            if ticket != self.load_id:     # le mode a changé entre-temps
                return
            self.ctx.stats_month, self.ctx.stats, self.ctx.scores = result
            self.spinner.stop()
            if self.pages[self.current].needs_stats:
                self.update_view()

        def failed(_error):
            if ticket == self.load_id:
                self.spinner.stop()
                self.toast(tr("Community statistics unavailable"))

        run_async(work, done, failed, is_current=lambda: ticket == self.load_id)


class Application(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        self.prefs = None
        self.quitting, self.start_hidden, self.held, self.tray = False, False, False, None

    def do_startup(self):
        Adw.Application.do_startup(self)
        # L'icône est fournie avec le programme : elle apparaît même sans install.sh.
        theme = Gtk.IconTheme.get_for_display(Gdk.Display.get_default())
        theme.add_search_path(str(Path(__file__).parents[1] / "assets" / "icons"))
        Gtk.Window.set_default_icon_name(APP_ID)
        css = Gtk.CssProvider()
        css.load_from_path(str(Path(__file__).with_name("style.css")))
        self.accent_css = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), self.accent_css,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        Adw.StyleManager.get_default().connect("notify::dark", lambda *_: self.apply_accent())
        self.text_css = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), self.text_css,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        for name, callback, accels in (("quit", self.quit_app, ["<Control>q"]),
                                       ("about", self.about, ["F1"]),
                                       ("preferences", self.preferences, ["<Control>comma"]),
                                       ("refresh", self.refresh, ["<Control>r", "F5"]),
                                       ("show-predictions", self.show_predictions, []),
                                       ("show-history", self.show_history, []),
                                       ("show-localization", self.show_localization, []),
                                       ("show-sound", self.show_sound, []),
                                       ("show-sights", self.show_sights, []),
                                       ("welcome", lambda *_: welcome.present(self.window(), self), []),
                                       ("check-updates", self.check_updates, []),
                                       ("open-release", self.open_release, []),
                                       ("export-data", self.export_data, []),
                                       ("import-data", self.import_data, [])):
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", callback)
            self.add_action(action)
            self.set_accels_for_action(f"app.{name}", accels)

    def apply_accent(self, choice=None):
        """Orange War Thunder (par défaut) ou couleur d'accent du système."""
        if choice is not None:
            self.accent = choice
        if getattr(self, "accent", "orange") != "orange":
            self.accent_css.load_from_string("")
            return
        dark = Adw.StyleManager.get_default().get_dark()
        bg, text = ("#e8710a", "#ff9a4d") if dark else ("#d9600b", "#b8470a")
        self.accent_css.load_from_string(
            f"@define-color accent_bg_color {bg}; @define-color accent_color {text};"
            "@define-color accent_fg_color #ffffff;")

    def apply_text_size(self, percent):
        """Agrandit le texte de l'application (fenêtre et dialogues) ; 100 = taille du système."""
        percent = percent if percent in widgets.TEXT_SIZES else 100
        widgets.text_scale = percent / 100
        self.text_css.load_from_string("" if percent == 100 else f"window {{ font-size: {percent}%; }}")
        for window in self.get_windows():
            if isinstance(window, Window):             # du texte plus grand demande une fenêtre moins étroite
                window.set_size_request(round(400 * widgets.text_scale), 420)

    def export_data(self, *_):
        window = self.get_active_window()
        if not isinstance(window, Window):
            return
        dialog = Gtk.FileDialog(title=tr("Export my data…"),
                                initial_name=f"wt-myhangar-backup-{dt.date.today().isoformat()}.json")

        def finished(_dialog, result):
            try:
                path = dialog.save_finish(result).get_path()
                Path(path).write_bytes(backup.export(window.ctx.state.data, __version__))
            except GLib.Error:
                return
            except OSError:
                window.toast(tr("Could not write the file"))
                return
            window.toast(tr("Data exported"))
        dialog.save(window, None, finished)

    def import_data(self, *_):
        window = self.get_active_window()
        if not isinstance(window, Window):
            return
        dialog = Gtk.FileDialog(title=tr("Import my data…"))

        def finished(_dialog, result):
            try:
                path = dialog.open_finish(result).get_path()
            except GLib.Error:
                return
            try:
                found = backup.parse(Path(path).read_bytes())
            except (OSError, ValueError):
                window.toast(tr("This file is not a My Hangar backup"))
                return
            state = window.ctx.state
            before = {key: json.loads(json.dumps(state[key])) for key in found}
            self.restore(window, found)

            def undo():
                self.restore(self.get_active_window(), before, tr("Import cancelled"))
            window.toast(tr("Data imported"), undo)
        dialog.open(window, None, finished)

    def restore(self, window, values, message=None):
        """Remplace des sections de données, puis recrée la fenêtre pour que chaque onglet les relise."""
        for key, value in values.items():
            window.ctx.state[key] = value
        GLib.idle_add(lambda: self.rebuild(window, message) and False)

    def show_predictions(self, *_):
        window = self.get_active_window() or next((w for w in self.get_windows() if isinstance(w, Window)), None)
        if window:
            window.show("predictions")
            window.present()

    def show_sights(self, *_):
        window = self.get_active_window() or next((w for w in self.get_windows() if isinstance(w, Window)), None)
        if window:
            window.show("sights")
            window.present()

    def show_sound(self, *_):
        window = self.get_active_window() or next((w for w in self.get_windows() if isinstance(w, Window)), None)
        if window:
            window.show("sound")
            window.present()

    def show_localization(self, *_):
        window = self.get_active_window() or next((w for w in self.get_windows() if isinstance(w, Window)), None)
        if window:
            window.show("lang")
            window.present()

    def show_history(self, *_):
        window = self.get_active_window() or next((w for w in self.get_windows() if isinstance(w, Window)), None)
        if window:
            window.show("history")
            window.present()

    def refresh(self, *_):
        window = self.get_active_window()
        if window:
            window.load_data(force=True)

    def window(self):
        return self.get_active_window() or next((w for w in self.get_windows() if isinstance(w, Window)), None)

    def check_updates(self, *_):
        if window := self.window():
            window.check_updates(manual=True)

    def open_release(self, *_):
        if window := self.window():
            window.open_release()

    def do_activate(self):
        window = self.window()
        if window is None:
            window = Window(self)
            if self.start_hidden and window.ctx.state["background"]:
                self.start_hidden = False           # lancé au démarrage de la session : reste caché
                return
        window.present()
        if window.ctx.state.fresh:
            window.ctx.state.fresh = False
            GLib.timeout_add(250, lambda: welcome.present(window, self) and False)

    # ---- Arrière-plan et zone de notification
    def should_hide(self) -> bool:
        return self.held and not self.quitting

    def quit_app(self, *_):
        self.quitting = True
        if self.tray:
            self.tray.stop()
        self.quit()

    def show_window(self):
        (self.window() or Window(self)).present()

    def apply_background(self, state):
        """Garde l'application vivante quand la fenêtre est cachée, et gère l'icône de notification."""
        if state["background"] and not self.held:
            self.hold()
            self.held = True
        elif not state["background"] and self.held:
            self.release()
            self.held = False
        if self.tray:
            self.tray.stop()
            self.tray = None
        if state["background"] and state["tray"]:
            self.tray = Tray(APP_ID, "My Hangar", f"{APP_ID}-symbolic", str(Path(__file__).parents[1] / "assets" / "icons"),
                             [(tr("Open My Hangar"), self.show_window), (tr("Quit"), self.quit_app)], self.show_window)
            self.tray.start()

    def preferences(self, *_):
        """Préférences (libadwaita 1.5 : Adw.PreferencesDialog, attaché à la fenêtre principale)."""
        window = self.window()
        if window is None:
            return
        if self.prefs:                          # déjà ouvertes
            self.prefs.present(window)
            return
        state = window.ctx.state
        dialog = Adw.PreferencesDialog(title=tr("Preferences"), search_enabled=False)

        def language_chosen(code):
            state["language"] = code
            # Le choix est encore en cours de notification : on reconstruit juste après.
            GLib.idle_add(lambda: self.rebuild(window, reopen_preferences=True) and False)

        def accent_chosen(key):
            state["accent"] = key
            self.apply_accent(key)
            window.queue_draw()

        def scheme_chosen(key):
            state["scheme"] = key
            self.apply_scheme(key)

        def text_size_chosen(key):
            state["text_size"] = int(key)
            self.apply_text_size(int(key))
            window.queue_draw()

        def check_now(_button):
            window.check_updates(manual=True, notify=lambda text: dialog.add_toast(Adw.Toast(title=text, timeout=4)))

        def reset_replays():
            window.invalidate_replay_scans()
            window.update_view()

        def squadmates_toggled(value):
            state["save_squadmates"] = value
            if not value:
                replays.purge_squadmates()
            reset_replays()

        def purge_saved_squadmates(_button):
            if squad_row.get_active():
                squad_row.set_active(False)
            else:
                state["save_squadmates"] = False
                replays.purge_squadmates()
                reset_replays()
            dialog.add_toast(Adw.Toast(title=tr("Done"), timeout=4))

        appearance = Adw.PreferencesGroup(title=tr("Appearance"))
        appearance.add(Combo(tr("Language"), [(code, name) for code, (name, _column) in i18n.LANGUAGES.items()],
                             i18n.language(), language_chosen))
        appearance.add(Combo(tr("Colour scheme"), [("system", tr("System")), ("light", tr("Light")),
                                                   ("dark", tr("Dark"))], state["scheme"], scheme_chosen))
        appearance.add(Combo(tr("Accent colour"), [("orange", tr("War Thunder orange")), ("system", tr("System"))],
                             state["accent"], accent_chosen))
        appearance.add(Combo(tr("Text size"), [(str(size), f"{size} %") for size in widgets.TEXT_SIZES],
                             str(state["text_size"]), text_size_chosen))

        alerts_group = Adw.PreferencesGroup(title=tr("Notifications"))
        alerts_group.add(switch(tr("Desktop notifications"), state["notify"],
                                lambda value: state.__setitem__("notify", value),
                                tr("New official news and changes to the next update estimate")))
        scan_group = Adw.PreferencesGroup(title=tr("Replays"))
        scan_group.add(switch(tr("Scan replays automatically"), state["auto_scan"],
                              lambda value: state.__setitem__("auto_scan", value),
                              tr("Checks the replay folder every few minutes and updates the battle tabs when a new "
                                 "battle has been recorded")))
        squad_row = switch(tr("Regular squadmates"), state["save_squadmates"], squadmates_toggled,
                           tr("Store squadmate IDs and names only in the local replay cache. Disable to erase them."))
        purge_button = Gtk.Button(label=tr("Delete"), valign=Gtk.Align.CENTER)
        purge_button.connect("clicked", purge_saved_squadmates)
        squad_row.add_suffix(purge_button)
        scan_group.add(squad_row)
        recap_button = Gtk.Button(label=tr("Show now"), valign=Gtk.Align.CENTER)
        recap_button.connect("clicked", lambda _b: window.check_recap(
            manual=True, say=lambda text: dialog.add_toast(Adw.Toast(title=text, timeout=6))))
        recap_row = switch(tr("Weekly recap"), state["weekly_recap"],
                           lambda value: state.__setitem__("weekly_recap", value),
                           tr("On Sundays, a summary of your last 7 days: battles, win rate, most played map, RP logged"))
        recap_row.add_suffix(recap_button)
        alerts_group.add(recap_row)
        alerts_group.add(switch(tr("Sale reminders"), state["sale_alerts"],
                                lambda value: state.__setitem__("sale_alerts", value),
                                tr("A notification three days before a sale expected from the calendar of past years")))

        alerts_group.add(switch(tr("Mod update reminders"), state["mod_alerts"],
                                lambda value: state.__setitem__("mod_alerts", value),
                                tr("A notification when a newer version of the installed localization mod is published")))

        updates = Adw.PreferencesGroup(title=tr("Updates"))
        updates.add(switch(tr("Check for application updates"), state["check_updates"],
                           lambda value: state.__setitem__("check_updates", value),
                           tr("Asks GitHub for the latest release at startup and every few hours; nothing is installed")))
        now = Gtk.Button(label=tr("Check now"), valign=Gtk.Align.CENTER)
        now.connect("clicked", check_now)
        updates.add(action_row(tr("Check for updates"), f"v{__version__}", now))

        background = Adw.PreferencesGroup(title=tr("Background"))
        tray_row = switch(tr("Show a tray icon"), state["tray"], lambda value: tray_toggled(value),
                          tr("Needs a desktop with a system tray: KDE Plasma, or GNOME with the AppIndicator extension"))
        login_row = switch(tr("Start at login"), autostart.enabled(), lambda value: autostart.set_enabled(value),
                           tr("Starts hidden in the background"))

        def tray_toggled(value):
            state["tray"] = value
            self.apply_background(state)

        def background_toggled(value):
            state["background"] = value
            if not value:
                autostart.set_enabled(False)
                login_row.set_active(False)
            tray_row.set_sensitive(value and True)
            login_row.set_sensitive(value and autostart.available())
            self.apply_background(state)

        background.add(switch(tr("Keep running in the background"), state["background"], background_toggled,
                              tr("Closing the window keeps notifications and update checks running; open the app "
                                 "again or click a notification to bring the window back")))
        background.add(tray_row)
        if autostart.available():
            background.add(login_row)
        tray_row.set_sensitive(state["background"])
        login_row.set_sensitive(state["background"])

        page = Adw.PreferencesPage(icon_name="preferences-system-symbolic", title=tr("Preferences"))
        for group in (appearance, alerts_group, scan_group, background, updates):
            page.add(group)
        dialog.add(page)
        dialog.connect("closed", lambda _d: setattr(self, "prefs", None))
        self.prefs = dialog
        dialog.present(window)

    def apply_scheme(self, choice=None):
        window = self.window()
        choice = choice or (window.ctx.state["scheme"] if window else "system")
        Adw.StyleManager.get_default().set_color_scheme(
            {"light": Adw.ColorScheme.FORCE_LIGHT, "dark": Adw.ColorScheme.FORCE_DARK}.get(choice,
                                                                                         Adw.ColorScheme.DEFAULT))

    def rebuild(self, old, message=None, reopen_preferences=False):
        """Recrée la fenêtre dans la nouvelle langue, sur le même onglet.

        Les textes sont traduits à la construction des onglets : changer de langue à chaud revient à
        reconstruire la fenêtre. Pour que l'utilisateur ne perde pas le fil, les préférences se rouvrent
        aussitôt, déjà traduites, sur la nouvelle fenêtre."""
        ctx, current = old.ctx, old.current
        i18n.set_language(ctx.state["language"])
        if ctx.data:
            ctx.data.rename(i18n.language())
        size = old.get_default_size()
        maximized = old.is_maximized()
        window = Window(self, ctx, size)
        if maximized:
            window.maximize()
        window.show(current)
        window.present()
        if self.prefs:
            self.prefs.force_close()
        self.prefs = None
        old.destroy()
        if message:
            window.toast(message)
        if reopen_preferences:
            # Un court délai : une boîte de dialogue présentée avant que la nouvelle fenêtre soit affichée
            # reste invisible.
            GLib.timeout_add(250, lambda: self.preferences() and False)
        return window

    def about(self, *_):
        info = dict(application_name="My Hangar", application_icon=APP_ID, version=__version__,
                    license_type=Gtk.License.MIT_X11,
                    comments=tr("Unofficial companion for War Thunder. Not affiliated with Gaijin Entertainment."))
        window = self.get_active_window()
        if hasattr(Adw, "AboutDialog"):         # libadwaita 1.5 et plus
            Adw.AboutDialog(**info).present(window)
        else:
            Adw.AboutWindow(transient_for=window, **info).present()


def watch_freezes(seconds=10):
    """Si l'interface reste bloquée, écrit dans le terminal où le programme est arrêté."""
    if sys.stderr is None:
        return

    def rearm():
        faulthandler.dump_traceback_later(seconds)
        return True

    rearm()
    GLib.timeout_add_seconds(2, rearm)


def main(argv):
    if sys.stderr is not None:
        faulthandler.enable()      # trace Python en cas de plantage
    watch_freezes()
    application = Application()
    application.start_hidden = "--background" in argv      # lancement automatique à l'ouverture de session
    argv = [arg for arg in argv if arg != "--background"]
    try:
        return application.run(argv)
    finally:
        faulthandler.cancel_dump_traceback_later()
