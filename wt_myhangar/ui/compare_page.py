"""Deux véhicules côte à côte, et un calculateur de pénétration entre eux."""
from ..core import penetration, specs
from ..core.specs import delta_text
from ..gamedata import NATIONS
from ..i18n import N_, options, tr
from .gi_setup import Adw, Gio, GLib, Gtk
from .widgets import Combo, Page, Thumbnail, br_text, fmt, run_async, spin

CATEGORIES = {"army": N_("Ground"), "aviation": N_("Aviation"), "helicopters": N_("Helicopters"),
              "ships": N_("Ships")}
# clé : (libellé, unité, décimales, sens : 1 = plus grand est mieux, -1 = plus petit, 0 = neutre)
STATS = {
    "br": (N_("Battle rating"), "", 1, 0),
    "speed": (N_("Top speed"), "km/h", 0, 1),
    "vne": (N_("Never-exceed speed (IAS)"), "km/h", 0, 1),
    "mach": (N_("Never-exceed Mach"), "", 2, 1),
    "reverse": (N_("Reverse speed"), "km/h", 0, 1),
    "mass": (N_("Mass"), "t", 1, 0),
    "power": (N_("Engine power"), "hp", 0, 1),
    "power_ratio": (N_("Power-to-weight"), "hp/t", 1, 1),
    "fuel": (N_("Maximum fuel"), "kg", 0, 0),
    "crew": (N_("Crew"), "", 0, 1),
    "traverse": (N_("Turret traverse"), "°/s", 0, 1),
    "caliber": (N_("Main gun calibre"), "mm", 0, 1),
    "reload": (N_("Reload time"), "s", 1, -1),
    "rate": (N_("Rate of fire"), N_("rounds/min"), 1, 1),
    "hull_front": (N_("Hull, front"), "mm", 0, 1),
    "hull_side": (N_("Hull, side"), "mm", 0, 1),
    "hull_rear": (N_("Hull, rear"), "mm", 0, 1),
    "turret_front": (N_("Turret, front"), "mm", 0, 1),
    "turret_side": (N_("Turret, side"), "mm", 0, 1),
    "turret_rear": (N_("Turret, rear"), "mm", 0, 1),
    "hull_plate": (N_("Hull plating"), "mm", 0, 1),
    "superstructure": (N_("Superstructure plating"), "mm", 0, 1),
}
PLATES = ("hull_front", "hull_side", "hull_rear", "turret_front", "turret_side", "turret_rear",
          "hull_plate", "superstructure")
DISTANCES = (10, 500, 1000, 1500, 2000)


def number_text(value, digits: int) -> str:
    return f"{value:.{digits}f}" if digits else fmt(value)


def shell_label(shell: dict) -> str:
    return shell["id"].replace("_", " ")


class Side(Gtk.Box):
    """Choix d'un véhicule (nation puis modèle) et sa vignette."""

    def __init__(self, page, title, nation):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8, hexpand=True)
        self.page, self.sheet, self.ticket, self.error = page, None, 0, ""
        self.nation = Combo(tr("Nation"), options(NATIONS), nation, lambda _k: self.fill())
        self.vehicle = Combo(tr("Vehicle"), search=True, on_change=lambda _k: self.load())
        box = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"])
        box.append(self.nation)
        box.append(self.vehicle)
        self.picture = Adw.Bin(height_request=90)
        self.append(Gtk.Label(label=title, xalign=0, css_classes=["heading"]))
        self.append(box)
        self.append(self.picture)

    @property
    def unit(self):
        data = self.page.ctx.data
        return data.vehicles.get(self.vehicle.key) if data else None

    def fill(self):
        data, category = self.page.ctx.data, self.page.category.key
        branches = ("ships", "boats") if category == "ships" else (category,)
        mode = self.page.ctx.mode
        found = sorted((v for v in data.vehicles.values()
                        if v.nation == self.nation.key and v.branch in branches),
                       key=lambda v: (v.br[mode], v.name))
        self.vehicle.set_items([(v.id, f"{br_text(v.br[mode])} · {v.name}") for v in found], self.vehicle.key)
        self.load()

    def load(self):
        unit = self.unit
        if unit and self.sheet and self.sheet[0] == unit.id:
            self.page.draw()
            return
        self.ticket += 1
        ticket = self.ticket
        self.sheet, self.error = None, ""
        self.picture.set_child(Thumbnail(unit.id, 200, 90, unit.branch) if unit else None)

        def done(sheet):
            if ticket == self.ticket:
                self.sheet = (unit.id, sheet)
                self.page.draw()

        def failed(error):
            if ticket == self.ticket:
                self.error = str(error)
                self.page.draw()

        if unit:
            run_async(lambda: specs.load(unit.id, unit.branch), done, failed)
        self.page.draw()


class ComparePage(Page):
    title = N_("Comparator")
    icon = "view-dual-symbolic"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.tables = None                # (tables de pente, équivalents TNT)
        self.loading_tables = False
        self.ready = False
        self.category = Combo(tr("Category"), options(CATEGORIES), "army", lambda _k: self.fill_sides())
        self.add("", self.category)
        self.sides = [Side(self, tr("Vehicle A"), "germany"), Side(self, tr("Vehicle B"), "ussr")]
        columns = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True, column_spacing=12,
                             row_spacing=12, min_children_per_line=1, max_children_per_line=2)
        for side in self.sides:
            columns.append(side)
        self.add("", columns)

        self.status = Gtk.Label(wrap=True, xalign=0, css_classes=["dim-label"])
        self.grid = Gtk.Grid(column_spacing=18, row_spacing=6, margin_top=12, margin_bottom=12,
                             margin_start=12, margin_end=12)
        self.frame = Gtk.Box(css_classes=["card"])
        self.frame.append(self.grid)
        self.table = []                      # lignes affichées, pour l'export texte
        copy = Gtk.Button(label=tr("Copy as text"), css_classes=["pill"])
        copy.connect("clicked", lambda _b: self.copy_text())
        save = Gtk.Button(label=tr("Save as image…"), css_classes=["pill"])
        save.connect("clicked", lambda _b: self.save_image())
        buttons = Gtk.Box(spacing=8, halign=Gtk.Align.START, margin_top=6)
        buttons.append(copy)
        buttons.append(save)
        self.add(tr("Characteristics"), self.status, self.frame, buttons,
                 description=tr("Values read from the game files for the stock vehicle. Armor is the nominal "
                                "thickness of the base steel plates: composite and add-on armor are not counted."))

        self.attacker = Combo(tr("Shooter"), [(0, tr("A fires at B")), (1, tr("B fires at A"))], 0,
                              lambda _k: self.fill_shells())
        self.shell = Combo(tr("Shell"), on_change=lambda _k: self.compute())
        self.plate = Combo(tr("Armor hit"), on_change=lambda _k: self.compute())
        self.thickness = spin(tr("Thickness (mm)"), 80, 1, 1000, 5, 0, lambda _v: self.compute())
        self.distance = spin(tr("Range (m)"), 500, 10, 4000, 100, 0, lambda _v: self.compute())
        self.angle = spin(tr("Impact angle (°)"), 0, 0, 80, 5, 0, lambda _v: self.compute(),
                          subtitle=tr("0° = straight on"))
        self.verdict = Gtk.Label(wrap=True, css_classes=["title-2"])
        self.detail = Gtk.Label(wrap=True, css_classes=["dim-label"])
        self.calculator = self.add(tr("Penetration calculator"), self.attacker, self.shell, self.plate,
                                   self.thickness, self.distance, self.angle,
                                   description=tr("Estimate: ricochets, spaced and composite armor are "
                                                  "not simulated."))
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_top=12)
        box.append(self.verdict)
        box.append(self.detail)
        self.calculator.add(box)

    def refresh(self):
        if not self.ctx.data:
            return
        self.fill_sides()

    def preselect(self, vehicle):
        """Place ce véhicule du côté A (depuis sa fiche)."""
        self.category.select("ships" if vehicle.branch == "boats" else vehicle.branch)
        side = self.sides[0]
        side.nation.select(vehicle.nation)
        side.fill()
        side.vehicle.select(vehicle.id)

    def fill_sides(self):
        self.ready = False
        for side in self.sides:
            side.fill()
        self.ready = True
        self.load_tables()
        self.draw()

    def load_tables(self):
        if self.tables or self.loading_tables:
            return
        self.loading_tables = True

        def done(tables):
            self.tables, self.loading_tables = tables, False
            self.compute()

        def failed(_error):
            self.loading_tables = False

        run_async(lambda: (specs.slope_tables(), specs.explosives()), done, failed)

    def sheets(self):
        return [side.sheet[1] if side.sheet else None for side in self.sides]

    def value(self, index, key):
        if key == "br":
            unit = self.sides[index].unit
            return unit.br[self.ctx.mode] if unit else None
        sheet = self.sheets()[index]
        return sheet["values"].get(key) if sheet else None

    def draw(self):
        if not self.ready:
            return
        errors = [side.error for side in self.sides if side.error]
        waiting = any(side.unit and not side.sheet and not side.error for side in self.sides)
        self.status.set_label(tr("Could not load the game data.") + f"\n{errors[0]}" if errors
                              else tr("Loading…") if waiting else "")
        self.status.set_visible(bool(errors) or waiting)

        while child := self.grid.get_first_child():
            self.grid.remove(child)

        def cell(text, column, row, classes=(), align=0.5):
            self.grid.attach(Gtk.Label(label=text, wrap=True, xalign=align, css_classes=list(classes),
                                       hexpand=True), column, row, 1, 1)

        row = 0
        names = [side.unit.name if side.unit else "—" for side in self.sides]
        self.table = [("", names[0], names[1], tr("Difference"))]
        cell("", 0, row)
        for index, name in enumerate(names):
            cell(name, index + 1, row, ["heading"])
        cell(tr("Difference"), 3, row, ["heading", "dim-label"])
        for key, (label, unit, digits, better) in STATS.items():
            values = [self.value(0, key), self.value(1, key)]
            if values == [None, None]:
                continue
            row += 1
            texts = []
            cell(tr(label), 0, row, ["dim-label"], 0)
            for index, value in enumerate(values):
                other = values[1 - index]
                wins = better and value is not None and other is not None and (value - other) * better > 0
                text = "—" if value is None else number_text(value, digits)
                if value is not None and unit:
                    text += " " + (tr(unit) if unit == "rounds/min" else unit)
                texts.append(text)
                cell(text, index + 1, row, ["numeric", "success", "heading"] if wins else ["numeric"])
            shown_unit = tr(unit) if unit == "rounds/min" else unit
            diff = delta_text(values[0], values[1], digits, shown_unit)
            gap = None if None in values else (values[1] - values[0]) * better
            cell(diff, 3, row, ["numeric", "success"] if gap and gap > 0 else
                 ["numeric", "error"] if gap and gap < 0 else ["numeric", "dim-label"])
            self.table.append((tr(label), texts[0], texts[1], diff))
        guns = [sheet["guns"] if sheet else [] for sheet in self.sheets()]
        if any(guns):
            row += 1
            cell(tr("Guns"), 0, row, ["dim-label"], 0)
            for index, listed in enumerate(guns):
                text = "\n".join(f"{g['count']} × {g['name']} ({g['caliber']:g} mm"
                                 + (f", {fmt(g['rate'])} " + tr("rounds/min") if g["rate"] else "") + ")"
                                 for g in listed)
                cell(text or "—", index + 1, row)
                one_line = (text or "—").replace("\n", "; ")
                if index == 0:
                    pending = [tr("Guns"), one_line]
                else:
                    self.table.append((pending[0], pending[1], one_line, ""))
        self.fill_shells()

    def as_text(self) -> str:
        """Tableau en texte aligné, collable dans Discord ou un forum (police à chasse fixe)."""
        rows = [tuple(r) for r in self.table if r[1] or r[2]]
        if not rows:
            return ""
        widths = [max(len(r[i]) for r in rows) for i in range(4)]
        lines = [" | ".join(cell.ljust(widths[i]) for i, cell in enumerate(r)).rstrip() for r in rows]
        lines.insert(1, "-+-".join("-" * w for w in widths))
        return "\n".join(lines)

    def copy_text(self):
        text = self.as_text()
        if text:
            self.get_clipboard().set("```\n" + text + "\n```")
            self.toast(tr("Comparison copied to the clipboard"))

    def write_image(self, path, width, height) -> bool:
        snapshot = Gtk.Snapshot()
        snapshot.scale(2, 2)                   # deux fois la taille à l'écran : lisible une fois partagée
        Gtk.WidgetPaintable(widget=self.frame).snapshot(snapshot, width, height)
        texture = self.get_native().get_renderer().render_texture(snapshot.to_node(), None)
        return texture.save_to_png(path)

    def save_image(self):
        width, height = self.frame.get_width(), self.frame.get_height()
        if not width or not self.table:
            return
        dialog = Gtk.FileDialog(title=tr("Save as image…"), initial_name="comparison.png")

        def finished(_dialog, result):
            try:
                path = dialog.save_finish(result).get_path()
            except GLib.Error:
                return
            if self.write_image(path, width, height):
                self.toast(tr("Image saved"))
        dialog.save(self.get_root(), None, finished)

    def fill_shells(self):
        shooter = self.attacker.key or 0
        sheets = self.sheets()
        own, target = sheets[shooter], sheets[1 - shooter]
        shells = own["shells"] if own else []
        self.calculator.set_visible(any(s and s["shells"] for s in sheets))
        items = [(s["id"], f"{shell_label(s)} · {s['caliber']:g} mm") for s in shells]
        self.shell.set_items(items, self.shell.key)
        plates = [(key, f"{tr(STATS[key][0])} ({target['values'][key]:.0f} mm)")
                  for key in PLATES if target and target["values"].get(key)]
        self.plate.set_items([*plates, ("custom", tr("Custom thickness"))], self.plate.key)
        self.compute()

    def compute(self):
        if not self.ready:
            return
        shooter = self.attacker.key or 0
        sheets = self.sheets()
        own, target = sheets[shooter], sheets[1 - shooter]
        custom = self.plate.key == "custom"
        self.thickness.set_visible(custom)
        shell = next((s for s in (own["shells"] if own else []) if s["id"] == self.shell.key), None)
        if not shell or not self.tables:
            self.verdict.set_label("—")
            self.detail.set_label("" if shell or not own else tr("This vehicle has no gun shells to simulate."))
            return
        slopes, explosives = self.tables
        bullet = shell["bullet"]
        tnt = explosives.get(bullet.get("explosiveType", ""), {}).get("strengthEquivalent", 1.0)
        pen = penetration.penetration(bullet, self.distance.get_value(), tnt)
        if pen is None:
            self.verdict.set_label("—")
            self.detail.set_label(tr("Penetration of this shell type cannot be estimated."))
            return
        thickness = (self.thickness.get_value() if custom or not target
                     else target["values"].get(self.plate.key) or self.thickness.get_value())
        multiplier = penetration.slope_multiplier(slopes, bullet.get("slopeEffectPreset", ""),
                                                  self.angle.get_value(), shell["caliber"], thickness)
        effective = thickness * multiplier
        self.verdict.set_label(tr("Penetrates") if pen >= effective else tr("Does not penetrate"))
        for name in ("success", "error"):
            self.verdict.remove_css_class(name)
        self.verdict.add_css_class("success" if pen >= effective else "error")
        curve = " · ".join(f"{d} m: {p:.0f}" for d in DISTANCES
                           if (p := penetration.penetration(bullet, d, tnt)) is not None)
        self.detail.set_label(tr("Penetration {pen} mm against {effective} mm of effective armor",
                                 pen=f"{pen:.0f}", effective=f"{effective:.0f}") + "\n" + curve + " mm")
