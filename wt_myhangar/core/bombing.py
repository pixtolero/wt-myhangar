"""Bombes nécessaires par base (données de wt-bombing-calculator, licence MIT)."""
import math

from .. import net
from ..config import BOMBING

BLEED = 0.9018     # une base achève de brûler seule à environ 90 % de dégâts


def load() -> dict:
    data = {name: net.fetch_json(f"{BOMBING}/{name}.json", 3 * net.DAY)
            for name in ("bombs", "base-hp", "aircraft", "battle-ratings")}
    for name in ("meta", "mounts"):
        try:
            value = net.fetch_json(f"{BOMBING}/{name}.json", 3 * net.DAY)
            data[name] = value if isinstance(value, dict) else {}
        except (net.Unavailable, ValueError, TypeError):
            data[name] = {}
    return data


def level_of(br: float) -> int:
    """Inverse de la formule du jeu : BR 1.0 -> 0, 1.3 -> 1, 2.0 -> 3…"""
    whole = int(br + 1e-6)
    tenth = round((br - whole) * 10)
    return (whole - 1) * 3 + {0: 0, 3: 1, 7: 2}.get(tenth, 0)


def base_hp(table: dict, br: float, arcade: bool, three_bases: bool) -> float:
    level = level_of(br)
    for step in table["three" if three_bases else "four"]:
        if step["maxLevel"] is None or level <= step["maxLevel"]:
            mul = (step.get("arcadeMul", 2) if arcade else 1)
            return step["hp"] * mul
    raise ValueError("incomplete base HP table")


def per_base(damage: float, hp: float) -> int:
    return math.ceil(hp * BLEED / damage) if damage > 0 else 0


def bases_destroyed(items: list, damage: dict, hp: float) -> int:
    """Nombre de bases détruites par une charge [{bombId, count}], base après base."""
    need = hp * BLEED
    stock = sorted(([damage.get(i["bombId"], 0), i["count"]] for i in items), reverse=True)
    destroyed = 0
    while True:
        done = 0.0
        for entry in stock:
            if entry[0] > 0 and entry[1] > 0 and done < need:
                used = min(entry[1], math.ceil((need - done) / entry[0]))
                entry[1] -= used
                done += used * entry[0]
        if done < need - 1e-9:
            return destroyed
        destroyed += 1


def payload(schedule: dict) -> list:
    """Charge totale d'un plan de largage, toutes bases confondues."""
    total = {}
    for base in schedule.get("bases", []):
        for item in base["items"]:
            total[item["bombId"]] = total.get(item["bombId"], 0) + item["count"]
    return [{"bombId": k, "count": v} for k, v in total.items()]


def schedule_for(option: dict, base_hp: float) -> dict | None:
    """Choisit le schedule du palier demandé, ou le plus proche inférieur."""
    schedules = option.get("schedules") or []
    if not schedules:
        return None
    exact = next((schedule for schedule in schedules if schedule.get("baseHp") == base_hp), None)
    if exact is not None:
        return exact
    below = [schedule for schedule in schedules
             if isinstance(schedule.get("baseHp"), (int, float)) and schedule["baseHp"] <= base_hp]
    return max(below, key=lambda schedule: schedule["baseHp"]) if below else schedules[0]


def _measure_base(base: dict, damage: dict, threshold: float) -> dict:
    items = [dict(item) for item in base.get("items", [])]
    value = sum(damage.get(item["bombId"], 0) * item["count"] for item in items)
    return {"items": items, "damage": value, "destroys": value >= threshold}


def _source_plan(schedule: dict, damage: dict, hp: float, cap: bool) -> dict:
    threshold = hp * BLEED
    bases = [_measure_base(base, damage, threshold) for base in schedule.get("bases", [])]
    unlisted = 0
    if cap:
        counted = schedule.get("basesDestroyed")
        counted = len(bases) if counted is None else counted
        for index, base in enumerate(bases):
            base["destroys"] = index < counted and base["destroys"]
        unlisted = max(0, counted - len(bases))
    return {"bases": bases, "destroyed": sum(base["destroys"] for base in bases) + unlisted,
            "unlisted": unlisted, "leftover": [], "source": "sheet" if cap else "fixed"}


def _draw_one_base(pool: list, damage: dict, threshold: float) -> list | None:
    if threshold <= 0:
        return []
    draft = [dict(item) for item in pool]
    taken = {}
    remaining = threshold
    while remaining > 1e-9:
        available = [item for item in draft if item["count"] > 0 and damage.get(item["bombId"], 0) > 0]
        if not available:
            return None
        fits = [item for item in available if damage[item["bombId"]] <= remaining + 1e-9]
        chosen = (max(fits, key=lambda item: damage[item["bombId"]]) if fits
                  else min(available, key=lambda item: damage[item["bombId"]]))
        bomb_id = chosen["bombId"]
        chosen["count"] -= 1
        taken[bomb_id] = taken.get(bomb_id, 0) + 1
        remaining -= damage[bomb_id]
    for item in pool:
        item["count"] -= taken.get(item["bombId"], 0)
    return [{"bombId": bomb_id, "count": count} for bomb_id, count in taken.items()]


def plan_payload(items: list, damage: dict, hp: float, max_bases: int) -> dict:
    """Distribue une charge sur le plus de bases possible pour les HP demandés."""
    totals = {}
    for item in items:
        bomb_id = item["bombId"]
        totals[bomb_id] = totals.get(bomb_id, 0) + item["count"]
    pool = [{"bombId": bomb_id, "count": count} for bomb_id, count in totals.items()]
    threshold = hp * BLEED
    bases = []
    while len(bases) < max_bases:
        drawn = _draw_one_base(pool, damage, threshold)
        if drawn is None:
            break
        bases.append(_measure_base({"items": drawn}, damage, threshold))
    return {"bases": bases, "destroyed": len(bases), "unlisted": 0,
            "leftover": [item for item in pool if item["count"] > 0], "source": "recomputed"}


def build_plan(schedule: dict, damage: dict, source_hp: float, effective_hp: float,
               realistic: bool = False, three_bases: bool = False, splittable: bool = True) -> dict:
    """Conserve le plan source dans son cas d'origine, sinon redistribue le payload."""
    source_case = realistic and not three_bases and source_hp == schedule.get("baseHp")
    if source_case or not splittable:
        return _source_plan(schedule, damage, effective_hp, cap=source_case)
    max_bases = 16 if realistic and not three_bases else (3 if three_bases else 4)
    return plan_payload(payload(schedule), damage, effective_hp, max_bases)
