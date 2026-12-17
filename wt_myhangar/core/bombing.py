"""Bombes nécessaires par base (données de wt-bombing-calculator, licence MIT)."""
import math

from .. import net
from ..config import BOMBING

BLEED = 0.9018     # une base achève de brûler seule à environ 90 % de dégâts


def load() -> dict:
    return {name: net.fetch_json(f"{BOMBING}/{name}.json", 3 * net.DAY)
            for name in ("bombs", "base-hp", "aircraft", "battle-ratings")}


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
