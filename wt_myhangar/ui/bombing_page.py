from ..core import armament as armament_core
from ..core import bombing
from ..gamedata import NATIONS
from ..i18n import N_, options, tr
from .gi_setup import Gtk
from .widgets import Combo, Page, Rows, action_row, fmt, run_async, spin, switch


def label(bomb):
    return bomb.get("chartName") or bomb.get("fullName") or bomb["id"]


def bomb_label(bomb):
    text = label(bomb)
    return f"{text} · {tr('Estimate')}" if bomb.get("damageSource") == "estimate" else text


def items_key(items):
    return tuple(sorted((item["bombId"], item["count"]) for item in items))


def item_text(items, names):
    return " + ".join(f"{item['count']} × {names.get(item['bombId'], item['bombId'])}" for item in items)


def build_text(build, armament, names):
    parts = []
    for slot, name in sorted(build.items()):
        option = armament_core.option_at(armament, slot, name)
        labels = []
        for entry in (option or {}).get("stores", []):
            store = entry["store"]
            bomb, missile = store.get("bomb"), store.get("missile")
            if bomb:
                labels.append(f"{entry['count'] * bomb['count']} × {names.get(bomb['id'], bomb['id'])}")
            elif missile:
                labels.append(f"{entry['count'] * missile['count']} × {store.get('short') or store['name']}")
            else:
                labels.append(store["name"])
        parts.append(f"{slot}: {', '.join(labels)}")
    return "; ".join(parts)


def plan_text(bases, names):
    if not bases:
        return ""
    first = items_key(bases[0]["items"])
    if all(items_key(base["items"]) == first for base in bases):
        return " ; ".join(tr("{bomb}: {n} per base", bomb=names.get(item["bombId"], item["bombId"]),
                             n=item["count"]) for item in bases[0]["items"])
    return " · ".join(f"{index}: {item_text(base['items'], names)}" for index, base in enumerate(bases, 1))


class BombingPage(Page):
    title = N_("Bombing Calculator")
    icon = "weather-severe-alert-symbolic"
    needs_game_data = False

    def __init__(self, ctx):
        super().__init__(ctx)
        self.data, self.loading, self.three = None, False, False
        self.mounts, self.estimates = {}, set()
        self.armament_data = None
        self.armament_loading = False
        self.armament_cache = {}
        self.planner_cache = {}
        self.planner_loading = False
        self.planner_requested = set()
        self.status = Rows()
        self.status_group = self.add("", self.status)
        self.nation = Combo(tr("Nation"), options(NATIONS), "germany", self.nation_changed)
        self.remember("bombing", nation=self.nation)
        self.aircraft = Combo(tr("Aircraft"), on_change=self.aircraft_changed, search=True)
        self.br = spin(tr("Match BR"), 5.0, 1.0, 15.0, 0.3, 1, lambda _v: self.draw(),
                       tr("The match BR sets the base hit points"))
        self.add(tr("My aircraft"), self.nation, self.aircraft, self.br,
                 switch(tr("3-base map"), False, self.set_three))
        self.loadouts = Rows()
        self.plans_group = self.add(tr("Suggested loadouts"), self.loadouts)
        self.bomb = Combo(tr("Bomb"), on_change=lambda _k: self.draw(), search=True)
        self.count = Rows()
        self.add(tr("A specific bomb"), self.bomb, self.count)
        credit = Gtk.LinkButton(
            uri="https://github.com/PablitoEssasito/wt-bombing-calculator",
            label=tr("Data: wt-bombing-calculator (Pawel Adamkiewicz, MIT), based on LEGION's Loadouts"))
        credit.get_child().set_wrap(True)
        self.add("", credit)

    def set_three(self, value):
        self.three = value
        self.draw()

    def refresh(self):
        if self.data:
            self.draw()
            return
        if not self.loading:
            self.loading = True
            self.status.fill([action_row(tr("Loading bombing data…"))])
            run_async(bombing.load, self.ready, self.failed)

    def failed(self, error):
        self.loading = False
        self.status.fill([action_row(tr("Data unavailable"), str(error))])

    def ready(self, data):
        self.data = data
        self.mounts = data.get("mounts") or {}
        self.estimates = {b["id"] for b in data["bombs"] if b.get("damageSource") == "estimate"}
        self.bombs_by_id = {b["id"]: b for b in data["bombs"]}
        self.planner_cache = {}
        self.status_group.set_visible(False)
        bombs = sorted((b for b in data["bombs"] if b.get("damageValue")), key=lambda b: label(b))
        self.damage = {b["id"]: b["damageValue"] for b in bombs}
        self.names = {b["id"]: label(b) for b in data["bombs"]}
        self.bomb.set_items([(b["id"], f"{bomb_label(b)} ({b['massLabel']})") for b in bombs])
        self.nation_changed(self.nation.key)

    def ensure_armament(self, aircraft_id=None):
        if not self.data or self.armament_data is not None or self.armament_loading:
            return
        plane = self.plane(aircraft_id or self.aircraft.key)
        if not plane or self.mounts.get(plane["id"]) != "pylons":
            return
        self.armament_loading = True
        run_async(armament_core.load, self.armament_ready, self.armament_failed)

    def armament_ready(self, data):
        self.armament_data = data
        self.armament_loading = False
        self.armament_cache = {}
        self.planner_cache = {}
        self.draw()

    def armament_failed(self, _error):
        self.armament_data = {"armament": {}, "images": {}}
        self.armament_loading = False
        self.draw()

    def armament_for(self, plane_id):
        if not self.armament_data:
            return None
        unit_id = (self.armament_data.get("images") or {}).get(plane_id)
        source = self.armament_data.get("armament") or {}
        if not unit_id or unit_id not in source.get("units", {}):
            return None
        if unit_id not in self.armament_cache:
            try:
                self.armament_cache[unit_id] = armament_core.decode(source, unit_id)
            except (KeyError, IndexError, TypeError, ValueError):
                self.armament_cache[unit_id] = None
        return self.armament_cache[unit_id]

    def ensure_planner(self, plane, armament):
        if not plane or armament is None or self.planner_loading:
            return
        jobs = {}
        for option in plane.get("options", []):
            if option.get("gameSetup"):
                continue
            for schedule in option.get("schedules", []):
                if schedule.get("noSetup"):
                    continue
                items = bombing.payload(schedule)
                key = (plane["id"], items_key(items))
                if items and key not in self.planner_cache:
                    jobs[key] = (items, armament)
        if not jobs:
            return
        self.planner_loading = True
        self.planner_requested = set(jobs)

        def work():
            results = {}
            for key, (items, unit) in jobs.items():
                try:
                    results[key] = armament_core.plan_loadout(unit, items, self.bombs_by_id)
                except (KeyError, IndexError, TypeError, ValueError):
                    results[key] = None
            return results

        run_async(work, self.planner_ready, self.planner_failed)

    def planner_ready(self, results):
        self.planner_cache.update(results)
        self.planner_loading = False
        self.planner_requested = set()
        self.draw()

    def planner_failed(self, _error):
        for key in self.planner_requested:
            self.planner_cache[key] = None
        self.planner_loading = False
        self.planner_requested = set()
        self.draw()

    def nation_changed(self, nation):
        if not self.data:
            return
        planes = sorted((a for a in self.data["aircraft"] if a["nation"] == nation), key=lambda a: a["name"])
        self.aircraft.set_items((a["id"], a["name"]) for a in planes)
        self.aircraft_changed(self.aircraft.key)

    def aircraft_changed(self, aircraft_id):
        plane = self.plane(aircraft_id)
        if plane:
            air = self.data["battle-ratings"].get(aircraft_id, {}).get("air") or []
            br = air[self.ctx.mode] if len(air) == 3 and air[self.ctx.mode] else plane["br"]
            self.br.set_value(br)
        self.ensure_armament(aircraft_id)
        self.draw()

    def mode_changed(self):
        if self.data:
            self.aircraft_changed(self.aircraft.key)

    def plane(self, aircraft_id):
        return next((a for a in self.data["aircraft"] if a["id"] == aircraft_id), None)

    def draw(self):
        if not self.data:
            return
        br = self.br.get_value()
        source_hp = bombing.base_hp(self.data["base-hp"], br, False, False)
        hp = bombing.base_hp(self.data["base-hp"], br, self.ctx.mode == 0, self.three)
        description = tr("Base: {hp} HP · number of bases recalculated for this BR", hp=fmt(hp))
        meta = self.data.get("meta") or {}
        version, date = meta.get("sheetVersion"), meta.get("generatedAt")
        if version or date:
            description += "\n" + tr("Data version: {version} · {date}", version=version or "—", date=date or "—")
        plane = self.plane(self.aircraft.key)
        if plane and plane.get("source") == "game":
            description += "\n" + tr("Generated from game files")
        self.plans_group.set_description(description)
        armament = self.armament_for(plane["id"]) if plane and self.mounts.get(plane["id"]) == "pylons" else None
        armament_loaded = bool(plane and self.mounts.get(plane["id"]) == "pylons"
                               and self.armament_data and self.armament_data.get("armament")
                               and (self.armament_data.get("images") or {}).get(plane["id"]))
        self.ensure_planner(plane, armament)
        rows, seen = [], set()
        for option in (plane or {}).get("options", []):
            schedule = bombing.schedule_for(option, source_hp)
            if not schedule:
                continue
            splittable = not option.get("gameSetup") and self.mounts.get((plane or {}).get("id")) != "setups"
            plan = bombing.build_plan(schedule, self.damage, source_hp, hp, realistic=self.ctx.mode == 1,
                                      three_bases=self.three, splittable=splittable)
            destroyed = 0 if schedule.get("noSetup") else plan["destroyed"]
            items = bombing.payload(schedule)
            key = (items_key(items), tuple((index, items_key(base["items"]))
                                           for index, base in enumerate(plan["bases"])),
                   bool(option.get("gameSetup")), bool(schedule.get("noSetup")),
                   bool(option.get("discouraged")), bool(schedule.get("sheetPlan")))
            if not items or key in seen:
                continue
            seen.add(key)
            notes = []
            if option.get("note"):
                notes.append(option["note"])
            if schedule.get("bracketNote"):
                notes.append(schedule["bracketNote"])
            if plan["source"] == "recomputed":
                notes.append(tr("Recomputed for these conditions"))
            if not splittable:
                notes.append(tr("Fixed setup: payload cannot be split"))
            substitutions = [item for base in schedule.get("bases", []) for item in base.get("items", [])
                             if item.get("sheetBombId")]
            if schedule.get("sheetPlan") or substitutions:
                detail = ", ".join(dict.fromkeys(f"{item['sheetBombId']} → {item['bombId']}"
                                                  for item in substitutions))
                notes.append(tr("Adapted to the aircraft's hardpoints") + (f": {detail}" if detail else ""))
            if splittable and not schedule.get("noSetup"):
                if armament is not None:
                    planner_key = (plane["id"], items_key(items))
                    if planner_key in self.planner_cache:
                        planner = self.planner_cache[planner_key]
                        if planner:
                            notes.append(tr("Pylons: {build}", build=build_text(planner["build"], armament, self.names)))
                            if planner["missiles"]:
                                missiles = "; ".join(f"{item['count']} × {item['name']}" for item in planner["missiles"])
                                notes.append(tr("AAM: {missiles}", missiles=missiles))
                            if planner["unmet"]:
                                dependencies = ", ".join(f"{rule[0]}:{rule[1]} → {rule[2]}:{rule[3]}"
                                                         for rule in planner["unmet"])
                                notes.append(tr("Unmet hardpoint dependencies") + f": {dependencies}")
                        elif armament_loaded:
                            notes.append(tr("No valid setup for this payload"))
                elif armament_loaded:
                    notes.append(tr("No valid setup for this payload"))
            if schedule.get("noSetup"):
                notes.append(tr("No valid setup for this payload"))
            if plan["unlisted"]:
                notes.append(tr("Source counts bases without itemized payload"))
            if any(item["bombId"] in self.estimates for item in items):
                notes.append(tr("Estimate"))
            note = "\n".join(notes)
            subtitle = "\n".join(part for part in (plan_text(plan["bases"], self.names), note) if part)
            rows.append(((bool(option.get("discouraged")), bool(schedule.get("noSetup")), -destroyed),
                         action_row(item_text(items, self.names), subtitle, tr("bases: {n}", n=destroyed))))
        rows.sort(key=lambda row: row[0])
        self.loadouts.fill((row for _, row in rows), tr("No known loadout for this aircraft."))
        bomb = next((b for b in self.data["bombs"] if b["id"] == self.bomb.key), None)
        damage = self.damage.get(self.bomb.key, 0)
        subtitle = tr("Damage per bomb: {damage}", damage=fmt(damage))
        if bomb and bomb.get("damageSource") == "estimate":
            subtitle += f" · {tr('Estimate')}"
        self.count.fill([action_row(tr("Bombs needed to destroy one base: {n}", n=bombing.per_base(damage, hp)),
                                    subtitle)])
