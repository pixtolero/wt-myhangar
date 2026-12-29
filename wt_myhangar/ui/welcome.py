"""Assistant de premier lancement : langue, mode, dossier du jeu et garage."""
from .. import i18n, replays
from ..core import gamemods
from ..gamedata import MODES
from ..i18n import options, tr
from .gi_setup import Adw, GLib, Gtk
from .widgets import Combo, action_row, group, select_folder


def present(window, app) -> None:
    state = window.ctx.state
    dialog = Adw.Dialog(title=tr("Welcome to My Hangar"), content_width=520, content_height=640)

    def language_chosen(code):
        state["language"] = code

        def rebuild():
            dialog.force_close()
            fresh = app.rebuild(window)
            GLib.timeout_add(250, lambda: present(fresh, app) and False)
            return False
        GLib.idle_add(rebuild)

    def mode_chosen(mode):
        window.modes.set_selected(mode)

    language = Combo(tr("Language"), [(code, name) for code, (name, _c) in i18n.LANGUAGES.items()],
                     i18n.language(), language_chosen)
    mode = Combo(tr("Game mode"), list(enumerate(tr(m) for m in MODES)), window.ctx.mode, mode_chosen)

    def button(label, action):
        widget = Gtk.Button(label=label, valign=Gtk.Align.CENTER)
        widget.connect("clicked", lambda _b: action())
        return widget

    def folder_text():
        return gamemods.find_game(state["game_dir"]) or tr("Not found: choose it if you want to install mods")

    def folder_chosen(path):
        if gamemods.find_game(path) == path:
            state["game_dir"] = path
            game.set_subtitle(path)
        else:
            game.set_subtitle(tr("This folder does not contain the game (no config.blk)"))

    game = action_row(tr("Game folder"), folder_text())
    game.add_suffix(button(tr("Choose…"), lambda: select_folder(
        dialog, state["game_dir"], folder_chosen, tr("War Thunder folder"))))

    def import_replays():
        dialog.close()
        window.show("garage")
        window.pages["garage"].scan()

    def pick_by_hand():
        dialog.close()
        window.show("grind")

    found = state.data.get("replay_dir") or replays.guess_folder()
    rows = []
    if found:
        replay = action_row(tr("Import from my replays"), found)
        replay.add_suffix(button(tr("Scan"), import_replays))
        rows.append(replay)
    by_hand = action_row(tr("Pick vehicles by hand"), tr("Click the vehicles you own in the research tree"))
    by_hand.add_suffix(button(tr("Open"), pick_by_hand))
    rows.append(by_hand)

    body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, margin_top=12, margin_bottom=18,
                   margin_start=18, margin_end=18)
    body.append(group(tr("Preferences"), language, mode))
    body.append(group(tr("War Thunder"), game))
    body.append(group(tr("My garage"), *rows))
    start = Gtk.Button(label=tr("Start"), halign=Gtk.Align.CENTER, css_classes=["pill", "suggested-action"])
    start.connect("clicked", lambda _b: dialog.close())
    body.append(start)

    view = Adw.ToolbarView(content=Gtk.ScrolledWindow(child=body, hscrollbar_policy=Gtk.PolicyType.NEVER))
    view.add_top_bar(Adw.HeaderBar())
    dialog.set_child(view)
    dialog.present(window)
