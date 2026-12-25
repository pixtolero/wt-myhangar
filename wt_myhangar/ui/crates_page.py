"""Onglet Crates : simulation d'ouverture de boîtes Silver Lions."""
import time

from ..core import crates
from ..i18n import N_, tr
from .gi_setup import Adw, Gtk
from .widgets import Page, Rows, Tiles, action_row, run_async


class CratesPage(Page):
    title = N_("Crates")
    icon = "package-x-generic-symbolic"
    needs_game_data = False
    uses_mode = False

    def __init__(self, ctx):
        super().__init__(ctx)
        self.simulator = crates.CrateSimulator()
        self.crate_combo = None

        # Sélection de la crate
        crate_items = [(c.id, c.name) for c in self.simulator.crates.values()]
        from .widgets import Combo
        self.crate_combo = Combo(tr("Crate"), crate_items, crate_items[0][0] if crate_items else "")
        self.add(tr("Simulation"), self.crate_combo)

        # Boutons d'action
        actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6, halign=Gtk.Align.CENTER)
        open_one = Gtk.Button(label=tr("Open one"), css_classes=["suggested-action"])
        open_one.connect("clicked", lambda _b: self.open_crate(1))
        open_ten = Gtk.Button(label=tr("Open 10"))
        open_ten.connect("clicked", lambda _b: self.open_crate(10))
        open_hundred = Gtk.Button(label=tr("Open 100"))
        open_hundred.connect("clicked", lambda _b: self.open_crate(100))
        actions.append(open_one)
        actions.append(open_ten)
        actions.append(open_hundred)
        self.add(tr("Actions"), actions)

        # Statistiques
        self.stats_tiles = Tiles()
        self.add(tr("Statistics"), self.stats_tiles)

        # Valeur attendue
        self.ev_rows = Rows()
        self.add(tr("Expected value"), self.ev_rows,
                 description=tr("Estimated return based on configured probabilities."))

        # Historique
        self.history_rows = Rows()
        self.add(tr("Recent openings"), self.history_rows)

        self.draw()

    def open_crate(self, count: int):
        crate_id = self.crate_combo.key
        if not crate_id:
            return

        def work():
            records = self.simulator.open_many(crate_id, count)
            for r in records:
                r.timestamp = time.time()
            return records

        def done(records):
            self.draw()
            last = records[-1] if records else None
            if last:
                self.toast(tr("Last reward: {name}", name=last.reward_name))

        run_async(work, done)

    def draw(self):
        crate_id = self.crate_combo.key
        crate = self.simulator.crates.get(crate_id)

        # Stats globales
        stats = self.simulator.stats()
        if stats.get("total"):
            self.stats_tiles.fill([
                (tr("total openings"), str(stats["total"])),
                (tr("unique rewards"), str(stats["unique_rewards"])),
            ])
        else:
            self.stats_tiles.fill([(tr("total openings"), "0")])

        # Valeur attendue
        if crate:
            ev = self.simulator.expected_value(crate_id)
            rows = [
                action_row(tr("Price"), "", [str(ev.get("price", 0)) + " SL"]),
                action_row(tr("Expected SL return"), "", [str(ev.get("expected_sl", 0)) + " SL"]),
                action_row(tr("Vehicle drop chance"), "", [str(ev.get("vehicle_chance", 0)) + " %"]),
                action_row(tr("Expected profit"), "",
                           [("+" if ev.get("profit", 0) >= 0 else "") + str(ev.get("profit", 0)) + " SL"]),
            ]
            self.ev_rows.fill(rows)
        else:
            self.ev_rows.fill([])

        # Historique récent
        recent = self.simulator.history[-20:][::-1]
        rows = []
        for record in recent:
            when = time.strftime("%H:%M:%S", time.localtime(record.timestamp))
            rows.append(action_row(
                tr(crate_name(record.crate_id, self.simulator)),
                when,
                [record.reward_name],
            ))
        self.history_rows.fill(rows, tr("No openings yet. Click 'Open one' to start!"))


def crate_name(crate_id: str, simulator) -> str:
    crate = simulator.crates.get(crate_id)
    return crate.name if crate else crate_id
