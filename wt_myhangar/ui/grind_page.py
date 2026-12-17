import datetime as dt
import math

from ..core import grind, rewards
from ..gamedata import BRANCHES, KINDS, NATIONS, ROMAN
from ..i18n import N_, options, tr
from .gi_setup import Adw, Gtk, Pango
from .widgets import Combo, Page, Rows, Thumbnail, Tiles, action_row, br_text, fmt, run_async, spin, switch


class GrindPage(Page):
    title = N_("Grind")
    icon = "go-up-symbolic"
    needs_stats = True

    def __init__(self, ctx):
        super().__init__(ctx)
        self.cfg = ctx.state["grind"]
        self.ticket = 0      # numéro du dernier calcul demandé
        self.syncing = False
        self.nation = Combo(tr("Nation"), options(NATIONS), self.cfg["nation"], lambda k: self.set_tree("nation", k))
        self.branch = Combo(tr("Branch"), options(BRANCHES), self.cfg["branch"], lambda k: self.set_tree("branch", k))
        self.target = Combo(tr("Target vehicle"), on_change=lambda k: self.set("target", k), search=True)
        self.earned = spin(tr("RP already earned"), 0, 0, 10**7, 1000, 0, self.set_progress,
                           tr("On the target vehicle, as shown in the game's research screen"))
        self.add(tr("Goal"), self.nation, self.branch, self.target, self.earned)

        self.add(
            tr("Your pace"),
            spin(tr("Hours played per day"), self.cfg["hours_per_day"], 0.25, 16, 0.25, 2,
                 lambda v: self.set("hours_per_day", v)),
            switch(tr("Premium account"), self.cfg["premium"], lambda v: self.set("premium", v),
                   tr("Doubles the automatic RP estimate")),
            spin(tr("Your average RP per battle"), self.cfg["rp_per_battle"], 0, 30000, 50, 0,
                 lambda v: self.set("rp_per_battle", v), tr("0 = community average")),
            spin(tr("Battle length (minutes)"), self.cfg["minutes"], 0, 60, 1, 0,
                 lambda v: self.set("minutes", v), tr("0 = usual length for the mode")),
        )
        self.tiles = Tiles()
        self.note = Gtk.Label(wrap=True, xalign=0, css_classes=["dim-label", "caption"])
        self.add(tr("Estimate"), self.tiles, self.note)
        self.steps = Rows()
        self.add(tr("Optimal path"), self.steps,
                 description=tr("Suggested order with the least RP, including the vehicles needed to open each rank"))

        self.build_views()

    def build_views(self):
        """Vue « Chemin » (la page) et vue « Arbre », sans limite de largeur."""
        self.set_child(None)
        self.views = Adw.ViewStack(vexpand=True)
        self.views.add_titled_with_icon(self.page, "path", tr("Path"), "view-list-symbolic")

        tree_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        bar = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, column_spacing=8, row_spacing=6, max_children_per_line=4,
                          margin_start=12, margin_end=12, margin_top=6)
        self.quick = []
        for combo, items in ((self.nation, NATIONS), (self.branch, BRANCHES)):
            drop = Gtk.DropDown.new_from_strings([tr(label) for label in items.values()])
            drop.set_selected(list(items).index(combo.key))
            drop.connect("notify::selected", lambda d, _p, c=combo, i=list(items): c.select(i[d.get_selected()]))
            bar.append(drop)
            self.quick.append((drop, combo, list(items)))
        self.specials = Gtk.CheckButton(label=tr("Premium and events"))
        self.specials.connect("toggled", lambda _b: self.refresh())
        bar.append(self.specials)
        tree_box.append(bar)
        tree_box.append(Gtk.Label(label=tr("Click a vehicle to add it to your garage"), wrap=True,
                                  css_classes=["dim-label"], xalign=0, margin_start=12, margin_end=12))
        self.grid = Gtk.Grid(column_spacing=4, row_spacing=10, margin_start=6, margin_end=6,
                             margin_top=6, margin_bottom=18, halign=Gtk.Align.CENTER)
        tree_box.append(Gtk.ScrolledWindow(child=self.grid, vexpand=True, overlay_scrolling=False))
        self.views.add_titled_with_icon(tree_box, "tree", tr("Tree and garage"), "view-grid-symbolic")

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        outer.append(Adw.ViewSwitcher(stack=self.views, policy=Adw.ViewSwitcherPolicy.NARROW,
                                      halign=Gtk.Align.CENTER, margin_top=6, margin_bottom=6))
        outer.append(self.views)
        self.set_child(outer)

    def set(self, key, value):
        self.cfg[key] = value
        self.ctx.state.save()
        self.refresh()

    def set_progress(self, value):
        if self.syncing or not self.cfg["target"]:
            return
        progress = dict(self.cfg.get("progress", {}))
        if value:
            progress[self.cfg["target"]] = int(value)
        else:
            progress.pop(self.cfg["target"], None)
        self.set("progress", progress)

    def set_tree(self, key, value):
        self.cfg["target"] = ""
        self.set(key, value)

    def toggle_owned(self, vehicle, active):
        ids = {vehicle.id}
        if active:
            ids |= grind.with_prerequisites(self.ctx.data, ids)
        for vehicle_id in ids:
            self.ctx.state.set_owned(vehicle_id, active)
        self.refresh()

    def refresh(self):
        data = self.ctx.data
        if not data:
            return
        nation, branch, mode = self.cfg["nation"], self.cfg["branch"], self.ctx.mode
        for drop, combo, keys in self.quick:
            drop.set_selected(keys.index(combo.key))
        tree = data.tree(nation, branch)
        goals = sorted((v for v in tree if v.kind == "tree" and not v.reserve), key=lambda v: (-v.rank, v.order))
        if self.cfg["target"] not in {v.id for v in goals}:
            self.cfg["target"] = goals[0].id if goals else ""
        self.target.set_items([(v.id, tr("{name} — rank {rank}, BR {br}", name=v.name, rank=ROMAN[v.rank], br=br_text(v.br[mode])))
                               for v in goals], self.cfg["target"])

        goal = data.vehicles.get(self.cfg["target"])
        self.syncing = True          # le champ suit la cible : ce n'est pas une saisie
        self.earned.set_visible(bool(goal) and goal.id not in self.ctx.state.owned)
        if goal:
            self.earned.get_adjustment().set_upper(max(goal.rp, 1))
            self.earned.set_value(min(self.cfg.get("progress", {}).get(goal.id, 0), goal.rp))
        self.syncing = False

        self.ticket += 1
        ticket, target, cfg = self.ticket, self.cfg["target"], dict(self.cfg)
        if not target:
            self.tiles.fill([])
            self.note.set_label("")
            self.steps.fill([], tr("Nothing to research in this branch."))
            self.draw_tree(tree, {})
            return
        owned, stats, month = self.ctx.state.owned, self.ctx.stats, self.ctx.stats_month
        minutes = cfg["minutes"] or rewards.MINUTES[branch][mode]

        def work():
            by_rank = rewards.median_rp_by_rank(data, stats or {}, nation, branch)
            rp = rewards.rp_function(by_rank, cfg["premium"], cfg["rp_per_battle"])
            return grind.plan(data, target, owned, rp, minutes, cfg.get("progress"))

        def done(plan):
            if ticket == self.ticket:       # sinon un choix plus récent est en cours
                source = (tr("your average") if cfg["rp_per_battle"] else
                          tr("community average ({month})", month=month) if stats else
                          tr("flat values, statistics unavailable"))
                self.show_plan(plan, tree, mode, cfg, source)

        def failed(error):
            if ticket == self.ticket:
                self.steps.fill([action_row(tr("Calculation failed"), str(error))])

        self.steps.fill([], tr("Computing the path…"))
        self.draw_tree(tree, {})
        run_async(work, done, failed)

    def show_plan(self, plan, tree, mode, cfg, source):
        days = math.ceil(plan.hours / cfg["hours_per_day"])
        end = dt.date.today() + dt.timedelta(days=min(days, 36500))
        self.tiles.fill([(tr("vehicles to research"), str(len(plan.steps))), (tr("research points"), fmt(plan.rp)),
                         (tr("Silver Lions"), fmt(plan.sl)), (tr("battles"), fmt(plan.battles)),
                         (tr("hours of play"), fmt(plan.hours)),
                         (tr("estimated finish"), end.strftime(tr("%d/%m/%Y")) if plan.steps else "—")])
        text = tr("RP per battle: {source}. You play your highest-ranked vehicle; the rank difference penalty "
                  "is applied. Boosters, talismans and skill bonuses are not counted.", source=source)
        if plan.missing_ranks:
            text += " " + tr("Warning: the tree cannot satisfy every rank requirement.")
        self.note.set_label(text)
        chosen, rows = {}, []
        for index, step in enumerate(plan.steps, 1):
            v = step.vehicle
            chosen[v.id] = index
            penalty = " · " + tr("RP ×{factor} (rank penalty)", factor=f"{step.factor:.1f}") if step.factor < 1 else ""
            rows.append(action_row(
                f"{index}. {v.name}",
                tr("Rank {rank}", rank=ROMAN[v.rank]) + f" · BR {br_text(v.br[mode])} · {fmt(v.sl)} SL{penalty}",
                [f"{fmt(step.remaining)} RP" if step.remaining == v.rp else
                 tr("{left} / {total} RP left", left=fmt(step.remaining), total=fmt(v.rp)),
                 tr("≈ {n} battles", n=fmt(math.ceil(step.battles)))], vehicle=v))
        self.steps.fill(rows, tr("You already own this vehicle."))
        self.draw_tree(tree, chosen)

    def draw_tree(self, tree, chosen):
        while child := self.grid.get_first_child():
            self.grid.remove(child)
        owned = self.ctx.state.owned
        # Sans la case cochée, seuls l'arbre et vos véhicules : la grille est plus étroite.
        if not self.specials.get_active():
            tree = [v for v in tree if v.kind == "tree" or v.id in owned]
        columns = sorted({v.column for v in tree})
        cells = {}
        for v in tree:
            cells.setdefault((columns.index(v.column), v.rank), []).append(v)
        for rank in sorted({v.rank for v in tree}):
            self.grid.attach(Gtk.Label(label=ROMAN[rank], css_classes=["heading"]), 0, rank, 1, 1)
        for (column, rank), vehicles in cells.items():
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            for v in vehicles:
                mark = f"{chosen[v.id]}. " if v.id in chosen else ""
                label = Gtk.Label(label=f"{mark}{v.name}", ellipsize=Pango.EllipsizeMode.END,
                                  width_chars=9, max_width_chars=9)
                content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                content.append(Thumbnail(v.id, 104, 52))
                content.append(label)
                button = Gtk.ToggleButton(child=content, active=v.id in owned or v.reserve,
                                          sensitive=not v.reserve)
                button.add_css_class("tree-cell")
                button.set_tooltip_text(f"{v.name} · BR {br_text(v.br[self.ctx.mode])} · {tr(KINDS[v.kind])}")
                if v.kind != "tree":
                    button.add_css_class("special")
                if v.id in chosen:
                    button.add_css_class("on-path")
                if v.id == self.cfg["target"]:
                    button.add_css_class("target")
                button.connect("toggled", lambda b, veh=v: self.toggle_owned(veh, b.get_active()))
                box.append(button)
            self.grid.attach(box, column + 1, rank, 1, 1)
