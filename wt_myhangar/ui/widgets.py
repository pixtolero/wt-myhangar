"""Petites briques réutilisées par les onglets."""
import threading
from pathlib import Path

from ..i18n import tr
from ..thumbs import loader
from .gi_setup import Adw, Gdk, GdkPixbuf, Gio, GLib, GObject, Gtk


def run_async(work, done, failed=None, is_current=None):
    """Exécute `work` hors du fil d'interface puis renvoie un résultat encore actuel à `done`."""
    def deliver(callback, *args):
        if is_current is not None and not is_current():
            return False
        callback(*args)
        return False

    def target():
        try:
            result = work()
        except Exception as error:        # affiché à l'utilisateur, jamais avalé
            if failed:
                GLib.idle_add(lambda e=error: deliver(failed, e))
        else:
            GLib.idle_add(lambda: deliver(done, result))

    threading.Thread(target=target, daemon=True).start()


def fmt(value) -> str:
    return f"{value:,.0f}".replace(",", " ")


def br_text(value) -> str:
    return f"{value:.1f}"


_textures = {}


def _canvas(width, height):
    pixbuf = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, True, 8, width, height)
    pixbuf.fill(0)
    return pixbuf


def _trim(pixbuf):
    """Retire la marge transparente autour du véhicule, pour qu'il remplisse le cadre."""
    width, height, stride = pixbuf.get_width(), pixbuf.get_height(), pixbuf.get_rowstride()
    pixels = pixbuf.get_pixels()
    visible = bytes(value > 16 for value in range(256))
    left, right, rows = width, 0, []
    for y in range(height):
        alpha = pixels[y * stride + 3:y * stride + width * 4:4].translate(visible)
        first = alpha.find(1)
        if first >= 0:
            rows.append(y)
            left, right = min(left, first), max(right, alpha.rfind(1) + 1)
    if not rows:
        return pixbuf
    return pixbuf.new_subpixbuf(left, rows[0], right - left, rows[-1] + 1 - rows[0])


ICONS_DIR = Path(__file__).parents[1] / "assets" / "icons" / "hicolor" / "scalable" / "actions"


def placeholder(branch: str, width: int, height: int):
    """Silhouette grise du type de véhicule, au centre d'un cadre transparent ; cadre vide si on ne peut pas."""
    frame = _canvas(width, height)
    name = "ships" if branch == "boats" else branch
    try:
        svg = (ICONS_DIR / f"myhangar-{name}-symbolic.svg").read_bytes()
        size = round(height * 0.7)
        # Gris moyen translucide : lisible sur fond clair comme sur fond sombre.
        svg = svg.replace(b'fill="#222222"', b'fill="#808080" fill-opacity="%s"' % (b"1" if high_contrast() else b"0.45"))
        stream = Gio.MemoryInputStream.new_from_bytes(GLib.Bytes.new(svg))
        icon = GdkPixbuf.Pixbuf.new_from_stream_at_scale(stream, size, size, True, None)
    except (OSError, GLib.Error):
        return frame
    icon.copy_area(0, 0, icon.get_width(), icon.get_height(), frame,
                   (width - icon.get_width()) // 2, (height - icon.get_height()) // 2)
    return frame


def select_folder(widget, initial: str, chosen, title: str = "") -> None:
    """Dialogue de choix d'un dossier ; `chosen(chemin)` n'est pas appelée s'il est fermé."""
    dialog = Gtk.FileDialog(title=title or tr("War Thunder replay folder"))
    if initial:
        dialog.set_initial_folder(Gio.File.new_for_path(initial))

    def finished(_dialog, result):
        try:
            path = dialog.select_folder_finish(result).get_path()
        except GLib.Error:
            return
        chosen(path)

    dialog.select_folder(widget.get_root(), None, finished)


class Thumbnail(Gtk.Picture):
    """Vignette d'un véhicule, chargée quand elle devient visible ; silhouette du type si indisponible."""

    def __init__(self, unit, width=128, height=56, branch=""):
        super().__init__(can_shrink=True, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        self.set_size_request(width, height)
        self._key = (unit, width, height)
        self._asked = False
        # Même taille avant et après chargement : les lignes restent alignées.
        self.set_paintable(Gdk.Texture.new_for_pixbuf(placeholder(branch, width, height)))
        self.connect("map", self._load)

    def do_measure(self, orientation, for_size):
        # Taille fixe : sinon GtkPicture s'élargit avec la hauteur de la ligne et décale le texte.
        size = self._key[1] if orientation == Gtk.Orientation.HORIZONTAL else self._key[2]
        return size, size, -1, -1

    def _load(self, *_):
        if self._key in _textures:
            self.set_paintable(_textures[self._key])
        elif not self._asked:
            self._asked = True
            loader.request(self._key[0], lambda data: GLib.idle_add(self._show, data))

    def _show(self, data):
        self._asked = False
        if data:
            _, width, height = self._key
            try:
                stream = Gio.MemoryInputStream.new_from_bytes(GLib.Bytes.new(data))
                pixbuf = GdkPixbuf.Pixbuf.new_from_stream(stream, None)
                if not pixbuf.get_has_alpha():
                    pixbuf = pixbuf.add_alpha(False, 0, 0, 0)
                pixbuf = _trim(pixbuf)
                ratio = min(width / pixbuf.get_width(), height / pixbuf.get_height())
                pixbuf = pixbuf.scale_simple(max(1, round(pixbuf.get_width() * ratio)),
                                             max(1, round(pixbuf.get_height() * ratio)),
                                             GdkPixbuf.InterpType.BILINEAR)
            except GLib.Error:
                return False       # réponse qui n'est pas une image
            framed = _canvas(width, height)
            pixbuf.copy_area(0, 0, pixbuf.get_width(), pixbuf.get_height(), framed,
                             (width - pixbuf.get_width()) // 2, (height - pixbuf.get_height()) // 2)
            _textures[self._key] = Gdk.Texture.new_for_pixbuf(framed)
            self.set_paintable(_textures[self._key])
        return False


class Combo(Adw.ComboRow):
    """ComboRow à paires (clé, libellé) ; `key` donne la clé choisie."""

    def __init__(self, title, items=(), selected=None, on_change=None, search=False):
        super().__init__(title=title, use_markup=False)
        self._keys, self._labels, self._busy, self._on_change = [], [], False, on_change
        self._last = None
        if search:
            self.set_expression(Gtk.PropertyExpression.new(Gtk.StringObject, None, "string"))
            self.set_enable_search(True)
        self.set_items(items, selected)
        self.connect("notify::selected", self._changed)

    def connect_change(self, callback):
        self.connect("notify::selected", lambda *_: None if self._busy else callback())

    def set_items(self, items, selected=None):
        self._busy = True
        items = list(items)
        keys, labels = [key for key, _ in items], [label for _, label in items]
        # Remplacer le modèle pendant qu'un choix est en cours de notification relance
        # la notification : on ne le fait que si la liste a réellement changé.
        if keys != self._keys or labels != self._labels:
            self._keys, self._labels = keys, labels
            self.set_model(Gtk.StringList.new(labels))
        if selected in self._keys:
            self.set_selected(self._keys.index(selected))
        self._last = self.key
        self._busy = False

    @property
    def key(self):
        index = self.get_selected()
        return self._keys[index] if index < len(self._keys) else None

    def select(self, key):
        if key in self._keys:
            self.set_selected(self._keys.index(key))

    def restore(self, key):
        """Choisit `key` sans prévenir (au démarrage) ; ignore une clé qui n'existe plus."""
        if key in self._keys:
            self._busy = True
            self.set_selected(self._keys.index(key))
            self._last, self._busy = key, False

    def _changed(self, *_):
        if self._busy or self.key == self._last:
            return
        self._last = self.key
        if self._on_change:
            self._on_change(self.key)


class Pick(Gtk.Box):
    """Liste déroulante compacte avec son libellé au-dessus ; même interface que `Combo` (`key`, `select`, `restore`)."""

    def __init__(self, title, items, selected=None, on_change=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        items = list(items)
        self._keys, self._busy, self._on_change = [key for key, _ in items], True, on_change
        self.drop = Gtk.DropDown.new_from_strings([label for _, label in items])
        if selected in self._keys:
            self.drop.set_selected(self._keys.index(selected))
        self.append(Gtk.Label(label=title, xalign=0, css_classes=["caption", "dim-label"]))
        self.append(self.drop)
        self._busy = False
        self.drop.connect("notify::selected", self._changed)

    @property
    def key(self):
        index = self.drop.get_selected()
        return self._keys[index] if index < len(self._keys) else None

    def select(self, key):
        if key in self._keys:
            self.drop.set_selected(self._keys.index(key))

    def restore(self, key):
        self._busy = True
        self.select(key)
        self._busy = False

    def connect_change(self, callback):
        self.drop.connect("notify::selected", lambda *_: callback())

    def _changed(self, *_):
        if not self._busy and self._on_change:
            self._on_change(self.key)


def spin(title, value, lower, upper, step=1, digits=0, on_change=None, subtitle=""):
    row = Adw.SpinRow.new_with_range(lower, upper, step)
    row.set_title(title)
    row.set_subtitle(subtitle)
    row.set_digits(digits)
    row.set_value(value)
    if on_change:
        row.connect("notify::value", lambda r, _p: on_change(r.get_value()))
    return row


def switch(title, active, on_change, subtitle=""):
    row = Adw.SwitchRow(title=title, subtitle=subtitle, active=active)
    row.connect("notify::active", lambda r, _p: on_change(r.get_active()))
    return row


def _open_sheet(row, vehicle_id):
    from .vehicle_sheet import present        # import tardif : la fiche utilise ce module
    present(row, vehicle_id)


def name_widget(widget, label: str):
    """Nom lu par les lecteurs d'écran, pour un élément sans texte (bouton à icône, graphique…)."""
    widget.update_property([Gtk.AccessibleProperty.LABEL], [label])
    return widget


def icon_button(icon: str, label: str, kind=Gtk.Button, **properties):
    """Bouton à icône : le libellé sert d'infobulle et de nom pour les lecteurs d'écran."""
    return name_widget(kind(icon_name=icon, tooltip_text=label, **properties), label)


TEXT_SIZES = (100, 115, 130)
text_scale = 1.0                 # suivi par les dessins Cairo, que le CSS n'atteint pas


def high_contrast() -> bool:
    return Adw.StyleManager.get_default().get_high_contrast()


def rate_bar(value: float, name: str):
    """Barre horizontale d'un pourcentage, d'une seule couleur."""
    bar = Gtk.LevelBar(value=max(0.0, min(value / 100, 1.0)), valign=Gtk.Align.CENTER)
    bar.set_size_request(120, 8)
    for offset in ("low", "high", "full"):          # ce n'est pas une jauge d'alerte
        bar.remove_offset_value(offset)
    # Fenêtre étroite : la barre écraserait le titre de la ligne, le pourcentage écrit suffit.
    bar.connect("realize", _follow_width)
    return name_widget(bar, name)


def _follow_width(bar):
    window = bar.get_root()
    if window is not None and window.find_property("wide"):
        window.bind_property("wide", bar, "visible", GObject.BindingFlags.SYNC_CREATE)


class LoadingView(Gtk.Box):
    """Écran d'attente : des lignes fantômes à la place du contenu qui arrive, et le message d'avancement."""

    def __init__(self, title: str):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=24, margin_bottom=24,
                         margin_start=18, margin_end=18, vexpand=True)
        self.append(Gtk.Label(label=title, wrap=True, css_classes=["title-2"]))
        self.message = Gtk.Label(wrap=True, justify=Gtk.Justification.CENTER, css_classes=["dim-label"])
        self.append(self.message)
        self.skeleton = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"])
        name_widget(self.skeleton, title)
        for index in range(6):
            line = Gtk.Box(spacing=16, margin_top=12, margin_bottom=12, margin_start=12, margin_end=12)
            line.append(Gtk.Box(css_classes=["skeleton"], width_request=96, height_request=40))
            texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, valign=Gtk.Align.CENTER)
            for width in (220 - 24 * (index % 3), 140 + 18 * (index % 2)):      # longueurs variées
                texts.append(Gtk.Box(css_classes=["skeleton"], width_request=width, height_request=10,
                                     halign=Gtk.Align.START))
            line.append(texts)
            self.skeleton.append(Gtk.ListBoxRow(child=line, activatable=False))
        self.append(Adw.Clamp(maximum_size=600, child=self.skeleton))

    def set_description(self, text: str):
        self.message.set_label(text)


def action_row(title, subtitle="", suffix=None, vehicle=None):
    row = Adw.ActionRow(use_markup=False)
    if vehicle is not None:
        row.add_prefix(Thumbnail(vehicle.id, branch=vehicle.branch))
        row.set_activatable(True)
        row.connect("activated", _open_sheet, vehicle.id)
    row.set_title(title)
    row.set_subtitle(subtitle)
    if suffix is not None:
        widgets = suffix if isinstance(suffix, (list, tuple)) else [suffix]
        for widget in widgets:
            if isinstance(widget, str):
                widget = Gtk.Label(label=widget, css_classes=["numeric"])
            widget.set_valign(Gtk.Align.CENTER)
            row.add_suffix(widget)
    return row


class Rows(Gtk.ListBox):
    """Liste encadrée que l'on remplit à nouveau à chaque calcul."""

    def __init__(self):
        super().__init__(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"])

    def fill_paged(self, items, make, step, key, empty=None):
        """Les `step` premiers éléments, puis « Afficher plus ». `make(rang, élément)` construit une ligne.

        Le nombre affiché est gardé tant que `key` (les filtres) ne change pas."""
        items = list(items)
        if getattr(self, "page_key", None) != (key,):
            self.page_key, self.shown = (key,), step
        self.fill([make(index, item) for index, item in enumerate(items[:self.shown])], empty)
        self._offer_more(items, make, step)

    def _offer_more(self, items, make, step):
        if len(items) <= self.shown:
            return
        button = Gtk.Button(label=tr("Show more"), halign=Gtk.Align.CENTER, margin_top=8, margin_bottom=8,
                            css_classes=["pill"])
        last = Gtk.ListBoxRow(child=button, activatable=False, focusable=False)

        def clicked(_button):
            start, self.shown = self.shown, self.shown + step
            self.remove(last)                # on ajoute à la suite : la position de lecture ne bouge pas
            for index, item in enumerate(items[start:self.shown], start):
                self.append(make(index, item))
            self._offer_more(items, make, step)

        button.connect("clicked", clicked)
        self.append(last)

    def fill(self, rows, empty=None):
        self.remove_all()
        rows = list(rows)
        for row in rows or [action_row(empty or tr("No results."))]:
            self.append(row)


def group(title="", *children, description=""):
    result = Adw.PreferencesGroup(title=title, description=description)
    for child in children:
        result.add(child)
    return result


class Tiles(Gtk.FlowBox):
    """Grands chiffres de synthèse."""

    def __init__(self):
        super().__init__(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True,
                         column_spacing=12, row_spacing=12, max_children_per_line=6,
                         min_children_per_line=2)

    def fill(self, tiles):
        self.remove_all()
        for caption, value, *colour in tiles:     # un troisième élément facultatif : classe de couleur
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["card", "tile"])
            box.append(Gtk.Label(label=value, css_classes=["title-2", "numeric", *colour]))
            box.append(Gtk.Label(label=caption, css_classes=["caption", "dim-label"], wrap=True,
                                 justify=Gtk.Justification.CENTER))
            self.append(box)


class BattleTable(Gtk.Box):
    """Tableau riche des battles avec vue détaillée expansible."""

    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, css_classes=["battle-table"])
        self._rows = []
        self._expanded = set()

    def fill(self, battles, data, on_action=None):
        """Remplit le tableau avec les battles. `on_action(action, battle)` pour les boutons."""
        self._rows = []
        while child := self.get_first_child():
            self.remove(child)
        if not battles:
            self.append(Gtk.Label(label=tr("No battles to display."), css_classes=["dim-label"],
                                  margin_top=24, margin_bottom=24))
            return
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, css_classes=["battle-table-header"])
        header.append(Gtk.Label(label=tr("Date / Map"), xalign=0, hexpand=True))
        header.append(Gtk.Label(label=tr("BR"), width_chars=6))
        header.append(Gtk.Label(label=tr("Result"), width_chars=8))
        header.append(Gtk.Label(label=tr("K/D"), width_chars=6))
        header.append(Gtk.Label(label=tr("Score"), width_chars=8))
        self.append(header)
        for battle in battles:
            self._add_battle_row(battle, data, on_action)

    def _add_battle_row(self, battle, data, on_action):
        from ..gamedata import br_from_economic, MODES
        from ..core import history, matchmaking
        import datetime as dt

        row_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["battle-row"])
        sid = battle.get("session", "")
        is_expanded = sid in self._expanded
        if is_expanded:
            row_box.add_css_class("expanded")

        # Résumé
        summary = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, css_classes=["battle-summary"])
        main = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["battle-main"], hexpand=True)

        when = dt.datetime.fromtimestamp(battle["time"]).strftime("%d/%m/%Y %H:%M")
        map_name = history.map_name(battle.get("map", "")) or tr("Unknown map")
        mode = MODES[battle["mode"]] if battle.get("mode") is not None else ""
        my_br = br_from_economic(battle["mine"])
        top_br = br_from_economic(battle["top"])
        title = f"{map_name} · {mode}"
        subtitle = f"{when} · BR {br_text(my_br)} → {br_text(top_br)}"
        main.append(Gtk.Label(label=title, xalign=0, css_classes=["battle-title"]))
        main.append(Gtk.Label(label=subtitle, xalign=0, css_classes=["battle-subtitle"]))
        summary.append(main)

        # Stats
        stats = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, css_classes=["battle-stats"])
        kd = battle["kills"] / battle["deaths"] if battle["deaths"] else battle["kills"]
        for value, label in [(f"{kd:.2f}", tr("K/D")), (fmt(battle["score"]), tr("Score"))]:
            stat = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["battle-stat"])
            stat.append(Gtk.Label(label=value, css_classes=["battle-stat-value"]))
            stat.append(Gtk.Label(label=label, css_classes=["battle-stat-label"]))
            stats.append(stat)
        summary.append(stats)

        # Résultat
        status = battle.get("status", "other")
        result_label = {"success": tr("Victory"), "fail": tr("Defeat")}.get(status, tr("Other"))
        result_class = {"success": "win", "fail": "loss"}.get(status, "draw")
        result = Gtk.Label(label=result_label, css_classes=["battle-result", result_class])
        summary.append(result)

        # Bouton expand
        expand_btn = Gtk.Button(label=tr("−") if is_expanded else tr("+"),
                                css_classes=["battle-expand", "flat"])
        expand_btn.connect("clicked", lambda _b: self._toggle(sid, battles, data, on_action))
        summary.append(expand_btn)
        row_box.append(summary)

        # Détails expansibles
        if is_expanded:
            details = self._build_details(battle, data, on_action)
            row_box.append(details)

        self.append(row_box)

    def _toggle(self, sid, battles, data, on_action):
        if sid in self._expanded:
            self._expanded.discard(sid)
        else:
            self._expanded.add(sid)
        self.fill(battles, data, on_action)

    def _build_details(self, battle, data, on_action):
        from ..core import history
        details = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["battle-details"])

        # Stats-detailnées
        grid = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=24)
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True)
        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True)

        def stat_row(label, value):
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
            row.append(Gtk.Label(label=label, xalign=0, hexpand=True, css_classes=["dim-label"]))
            row.append(Gtk.Label(label=str(value), xalign=1, css_classes=["numeric"]))
            return row

        left.append(Gtk.Label(label=tr("Your performance"), xalign=0, css_classes=["heading"]))
        left.append(stat_row(tr("Kills"), battle.get("kills", 0)))
        left.append(stat_row(tr("Deaths"), battle.get("deaths", 0)))
        left.append(stat_row(tr("Assists"), battle.get("assists", 0)))
        left.append(stat_row(tr("Score"), fmt(battle.get("score", 0))))
        left.append(stat_row(tr("Place"), f"{battle.get('place', '?')} / {battle.get('players', '?')}"))
        left.append(stat_row(tr("Team place"), f"{battle.get('team_place', '?')} / {battle.get('team_players', '?')}"))

        right.append(Gtk.Label(label=tr("Objectives"), xalign=0, css_classes=["heading"]))
        right.append(stat_row(tr("Air kills"), battle.get("air", 0)))
        right.append(stat_row(tr("Ground kills"), battle.get("ground", 0)))
        right.append(stat_row(tr("Naval kills"), battle.get("naval", 0)))
        right.append(stat_row(tr("Captures"), battle.get("captures", 0)))
        right.append(stat_row(tr("Zone damage"), fmt(battle.get("zone_damage", 0))))
        right.append(stat_row(tr("Team kills"), battle.get("team_kills", 0)))

        grid.append(left)
        grid.append(right)
        details.append(grid)

        # Actions
        actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8, css_classes=["battle-actions"])
        for label, action in [(tr("Export CSV"), "export"), (tr("View details"), "details")]:
            btn = Gtk.Button(label=label, css_classes=["battle-action-btn"])
            btn.connect("clicked", lambda _b, a=action: on_action and on_action(a, battle))
            actions.append(btn)
        details.append(actions)
        return details


class Page(Adw.Bin):
    """Onglet : `refresh` est appelé à l'affichage et après un changement global."""
    title = ""
    icon = ""
    needs_game_data = True
    needs_stats = False
    uses_mode = True            # False : le sélecteur de mode de jeu de l'en-tête est masqué sur cet onglet

    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.page = Adw.PreferencesPage()
        self.set_child(self.page)

    def add(self, *args, **kwargs):
        result = group(*args, **kwargs)
        self.page.add(result)
        return result

    def remember(self, page: str, **filters):
        """Rétablit les filtres choisis la dernière fois et les enregistre à chaque changement."""
        saved = self.ctx.state["filters"].get(page, {})
        for name, widget in filters.items():
            widget.restore(saved.get(name))
            widget.connect_change(lambda n=name, w=widget: self._store(page, n, w.key))

    def _store(self, page, name, key):
        every = self.ctx.state["filters"]
        if key is not None and every.get(page, {}).get(name) != key:
            self.ctx.state["filters"] = {**every, page: {**every.get(page, {}), name: key}}

    def toast(self, message, undo=None):
        window = self.get_root()
        if hasattr(window, "toast"):
            window.toast(message, undo)

    def refresh(self):
        pass
