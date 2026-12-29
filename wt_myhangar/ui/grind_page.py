import datetime as dt
import math

from ..core import grind, rewards
from ..gamedata import BRANCHES, KINDS, NATIONS, ROMAN
from ..i18n import N_, options, tr
from .career_page import Chart
from .gi_setup import Adw, Gtk, Pango
from .widgets import (Combo, Page, Rows, Thumbnail, Tiles, action_row, br_text, fmt, group, run_async, spin,
                      switch)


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
        self.chart, self.chart_note = Chart(), Gtk.Label(wrap=True, xalign=0, css_classes=["dim-label", "caption"])
        self.progress_group = self.add(
            tr("RP progress"), self.chart, self.chart_note,
            description=tr("RP earned on the target vehicle over time (one point per day, from the value you enter "
                           "above); the dotted line is the plan at your pace."))
        self.steps = Rows()
        self.add(tr("Optimal path"), self.steps,
                 description=tr("Suggested order with the least RP, including the vehicles needed to open each rank"))

        self.build_views()

    def build_views(self):
        """Vue « Chemin » (la page), vue « Aperçu » et vue « Arbre », sans limite de largeur."""
        self.set_child(None)
        self.views = Adw.ViewStack(vexpand=True)
        self.views.add_titled_with_icon(self.page, "path", tr("Path"), "view-list-symbolic")

        # Vue « Aperçu » : coût total de l'arbre tech
        self.overview_page = Adw.PreferencesPage()
        self.overview_tiles = Tiles()
        self.overview_page.add(group(tr("Tree overview"), self.overview_tiles,
                                      description=tr("Total cost to research every vehicle in this tech tree.")))
        self.overview_rows = Rows()
        self.overview_page.add(group(tr("By rank"), self.overview_rows))
        self.views.add_titled_with_icon(self.overview_page, "overview", tr("Overview"), "view-fullscreen-symbolic")
        self.views.connect("notify::visible-child", lambda *_: self.refresh_overview())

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

        self.build_compare()
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        outer.append(Adw.ViewSwitcher(stack=self.views, policy=Adw.ViewSwitcherPolicy.NARROW,
                                      halign=Gtk.Align.CENTER, margin_top=6, margin_bottom=6))
        outer.append(self.views)
        self.set_child(outer)

    # ---- Comparaison de deux objectifs
    def build_compare(self):
        self.compare = Adw.PreferencesPage()
        self.sides, self.cticket = {}, 0
        for side, title in (("a", tr("Goal A")), ("b", tr("Goal B"))):
            conf = self.cfg["compare"][side]
            nation = Combo(tr("Nation"), options(NATIONS), conf["nation"], lambda k, s=side: self.set_side(s, "nation", k))
            branch = Combo(tr("Branch"), options(BRANCHES), conf["branch"], lambda k, s=side: self.set_side(s, "branch", k))
            target = Combo(tr("Target vehicle"), search=True, on_change=lambda k, s=side: self.set_side(s, "target", k))
            self.sides[side] = (nation, branch, target)
            self.compare.add(group(title, nation, branch, target))
        self.cmp_rows = Rows()
        self.compare.add(group(tr("Comparison"), self.cmp_rows,
                               description=tr("Same pace and average RP as in the Path view; vehicles you own are "
                                              "not counted.")))
        self.views.add_titled_with_icon(self.compare, "compare", tr("Compare"), "view-dual-symbolic")
        self.views.connect("notify::visible-child", lambda *_: self.refresh_compare())

    def refresh_overview(self):
        if not self.ctx.data or self.views.get_visible_child_name() != "overview":
            return
        data = self.ctx.data
        nation, branch = self.cfg["nation"], self.cfg["branch"]
        tree = [v for v in data.tree(nation, branch) if v.kind == "tree" and not v.reserve]
        owned = self.ctx.state.owned

        total_rp = sum(v.rp for v in tree if v.id not in owned)
        total_sl = sum(v.sl for v in tree if v.id not in owned)
        remaining = sum(1 for v in tree if v.id not in owned)

        self.overview_tiles.fill([
            (tr("vehicles in tree"), str(len(tree))),
            (tr("still to research"), str(remaining)),
            (tr("total RP"), fmt(total_rp)),
            (tr("total Silver Lions"), fmt(total_sl)),
        ])

        # Répartition par rang
        by_rank = {}
        for v in tree:
            if v.id in owned:
                continue
            r = by_rank.setdefault(v.rank, {"count": 0, "rp": 0, "sl": 0})
            r["count"] += 1
            r["rp"] += v.rp
            r["sl"] += v.sl
        rows = []
        for rank in sorted(by_rank):
            r = by_rank[rank]
            rows.append(action_row(
                tr("Rank {rank}", rank=ROMAN[rank]),
                tr("{n} vehicles", n=r["count"]),
                [fmt(r["rp"]) + " RP", fmt(r["sl"]) + " SL"],
            ))
        self.overview_rows.fill(rows, tr("All vehicles in this tree are already owned."))

    def set_side(self, side, key, value):
        conf = self.cfg["compare"][side]
        conf[key] = value
        if key != "target":
            conf["target"] = ""
        self.ctx.state.save()
        self.refresh_compare()

    def goal_items(self, nation, branch, mode):
        goals = sorted((v for v in self.ctx.data.tree(nation, branch) if v.kind == "tree" and not v.reserve),
                       key=lambda v: (-v.rank, v.order))
        return goals, [(v.id, tr("{name} — rank {rank}, BR {br}", name=v.name, rank=ROMAN[v.rank],
                                 br=br_text(v.br[mode]))) for v in goals]

    def make_plan(self, target, nation, branch, cfg, owned, stats, mode):
        """Même calcul que pour l'objectif principal ; à exécuter hors du fil d'interface."""
        data = self.ctx.data
        minutes = cfg["minutes"] or rewards.MINUTES[branch][mode]
        by_rank = rewards.median_rp_by_rank(data, stats or {}, nation, branch)
        rp = rewards.rp_function(by_rank, cfg["premium"], cfg["rp_per_battle"])
        return grind.plan(data, target, owned, rp, minutes, cfg.get("progress"))

    def refresh_compare(self):
        if not self.ctx.data or self.views.get_visible_child_name() != "compare":
            return
        mode, wanted = self.ctx.mode, {}
        for side, (nation, branch, target) in self.sides.items():
            conf = self.cfg["compare"][side]
            goals, items = self.goal_items(conf["nation"], conf["branch"], mode)
            if conf["target"] not in {v.id for v in goals}:
                conf["target"] = goals[0].id if goals else ""
            target.set_items(items, conf["target"])
            wanted[side] = (conf["target"], conf["nation"], conf["branch"])
        self.cticket += 1
        ticket, cfg = self.cticket, dict(self.cfg)
        owned, stats = self.ctx.state.owned, self.ctx.stats
        if not all(target for target, _n, _b in wanted.values()):
            self.cmp_rows.fill([], tr("Nothing to research in this branch."))
            return

        def work():
            return {side: self.make_plan(t, n, b, cfg, owned, stats, mode) for side, (t, n, b) in wanted.items()}

        def done(plans):
            if ticket == self.cticket:
                self.show_compare(plans, wanted, cfg)

        self.cmp_rows.fill([], tr("Computing the path…"))
        run_async(work, done, lambda error: ticket == self.cticket and self.cmp_rows.fill(
            [action_row(tr("Calculation failed"), str(error))]))

    def show_compare(self, plans, wanted, cfg):
        data, today = self.ctx.data, dt.date.today()
        a, b = plans["a"], plans["b"]
        names = [data.vehicles[wanted[s][0]].name for s in ("a", "b")]
        rows = [action_row("", "", [f"A · {names[0]}", f"B · {names[1]}", tr("Difference")])]
        for label, x, y in ((tr("vehicles to research"), len(a.steps), len(b.steps)),
                            (tr("research points"), a.rp, b.rp), (tr("Silver Lions"), a.sl, b.sl),
                            (tr("battles"), a.battles, b.battles), (tr("hours of play"), a.hours, b.hours)):
            delta = y - x
            rows.append(action_row(label, "", [fmt(x), fmt(y), "=" if round(delta) == 0 else
                                               ("+" if delta > 0 else "−") + fmt(abs(delta))]))
        end_a, end_b = (grind.finish_date(p, cfg["hours_per_day"], today) for p in (a, b))
        text = lambda d: d.strftime(tr("%d/%m/%Y")) if d else "—"
        gap = (end_b - end_a).days if end_a and end_b else None
        rows.append(action_row(tr("estimated finish"), "", [
            text(end_a), text(end_b),
            "—" if gap is None else "=" if gap == 0 else tr("{n} days", n=f"{gap:+d}".replace("-", "−"))]))
        self.cmp_rows.fill(rows)

    def draw_progress(self, plan, cfg):
        """Courbe des RP gagnés sur la cible, prolongée au rythme prévu par le plan."""
        data, today = self.ctx.data, dt.date.today()
        goal = data.vehicles.get(cfg["target"]) if data else None
        points = grind.history(self.ctx.state["grind_log"], cfg["target"]) if goal else []
        self.progress_group.set_visible(bool(goal) and goal.id not in self.ctx.state.owned)
        if not goal or not points:
            self.chart.fill([], 1, fmt)
            self.chart.set_visible(False)
            self.chart_note.set_label(tr("Enter the RP already earned on the target vehicle to start the curve."))
            return
        step = next((s for s in plan.steps if s.vehicle.id == goal.id), None)
        minutes = cfg["minutes"] or rewards.MINUTES[goal.branch][self.ctx.mode]
        per_day = step.rp_per_battle * cfg["hours_per_day"] * 60 / minutes if step else 0
        series = grind.progress_series(points, goal.rp, per_day, today)
        self.chart.set_visible(True)
        self.chart.fill([(dt.datetime.combine(day, dt.time()).timestamp(), actual) for day, actual, _p in series],
                        goal.rp, fmt, [projected for _d, _a, projected in series])
        last = points[-1][1]
        self.chart_note.set_label(tr("{earned} / {total} RP earned ({percent} %)", earned=fmt(last),
                                     total=fmt(goal.rp), percent=f"{100 * last / goal.rp:.0f}"))

    def set(self, key, value):
        self.cfg[key] = value
        self.ctx.state.save()
        self.refresh()

    def set_progress(self, value):
        if self.syncing or not self.cfg["target"]:
            return
        state = self.ctx.state
        state["grind_log"] = grind.log_progress(state["grind_log"], self.cfg["target"], int(value), dt.date.today())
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
        self.refresh_compare()
        self.refresh_overview()

        self.ticket += 1
        ticket, target, cfg = self.ticket, self.cfg["target"], dict(self.cfg)
        if not target:
            self.tiles.fill([])
            self.progress_group.set_visible(False)
            self.note.set_label("")
            self.steps.fill([], tr("Nothing to research in this branch."))
            self.draw_tree(tree, {})
            return
        owned, stats, month = self.ctx.state.owned, self.ctx.stats, self.ctx.stats_month

        def work():
            return self.make_plan(target, nation, branch, cfg, owned, stats, mode)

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
        self.draw_progress(plan, cfg)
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
                content.append(Thumbnail(v.id, 104, 52, v.branch))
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
