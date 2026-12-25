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
        self.status = Rows()
        self.status_group = self.add("", self.status)
        self.nation = Combo(tr("Nation"), options(NATIONS), "germany", self.nation_changed)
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
        self.status_group.set_visible(False)
        bombs = sorted((b for b in data["bombs"] if b.get("damageValue")), key=lambda b: label(b))
        self.damage = {b["id"]: b["damageValue"] for b in bombs}
        self.names = {b["id"]: label(b) for b in data["bombs"]}
        self.bomb.set_items([(b["id"], f"{bomb_label(b)} ({b['massLabel']})") for b in bombs])
        self.nation_changed(self.nation.key)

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
        self.plans_group.set_description(description)
        plane = self.plane(self.aircraft.key)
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
            if schedule.get("sheetPlan"):
                notes.append(tr("Adapted to the aircraft's hardpoints"))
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
