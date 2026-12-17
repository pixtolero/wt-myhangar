from ..core import bombing
from ..gamedata import NATIONS
from ..i18n import N_, options, tr
from .gi_setup import Gtk
from .widgets import Combo, Page, Rows, action_row, fmt, run_async, spin, switch


def label(bomb):
    return bomb.get("chartName") or bomb.get("fullName") or bomb["id"]


class BombingPage(Page):
    title = N_("Bombing Calculator")
    icon = "weather-severe-alert-symbolic"
    needs_game_data = False

    def __init__(self, ctx):
        super().__init__(ctx)
        self.data, self.loading, self.three = None, False, False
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
        self.status_group.set_visible(False)
        bombs = sorted((b for b in data["bombs"] if b.get("damageValue")), key=lambda b: label(b))
        self.damage = {b["id"]: b["damageValue"] for b in bombs}
        self.names = {b["id"]: label(b) for b in data["bombs"]}
        self.bomb.set_items([(b["id"], f"{label(b)} ({b['massLabel']})") for b in bombs])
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
        hp = bombing.base_hp(self.data["base-hp"], self.br.get_value(), self.ctx.mode == 0, self.three)
        self.plans_group.set_description(tr("Base: {hp} HP · number of bases recalculated for this BR", hp=fmt(hp)))
        plane = self.plane(self.aircraft.key)
        rows, seen = [], set()
        for option in (plane or {}).get("options", []):
            for schedule in option.get("schedules", []):
                items = bombing.payload(schedule)
                key = tuple(sorted((i["bombId"], i["count"]) for i in items))
                if not items or key in seen:
                    continue
                seen.add(key)
                text = " + ".join(f"{i['count']} × {self.names.get(i['bombId'], i['bombId'])}" for i in items)
                each = " ; ".join(tr("{bomb}: {n} per base", bomb=self.names.get(i['bombId'], i['bombId']),
                                     n=bombing.per_base(self.damage.get(i['bombId'], 0), hp) or '—')
                                  for i in items)
                note = f"\n{option['note']}" if option.get("note") else ""
                destroyed = bombing.bases_destroyed(items, self.damage, hp)
                rows.append((destroyed, action_row(text, each + note,
                                                   tr("bases: {n}", n=destroyed))))
        rows.sort(key=lambda r: -r[0])
        self.loadouts.fill((r for _, r in rows), tr("No known loadout for this aircraft."))
        damage = self.damage.get(self.bomb.key, 0)
        self.count.fill([action_row(tr("Bombs needed to destroy one base: {n}", n=bombing.per_base(damage, hp)),
                                    tr("Damage per bomb: {damage}", damage=fmt(damage)))])
