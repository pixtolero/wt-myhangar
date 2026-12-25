"""Hardpoint decoding and loadout/missile planning for the bombing calculator."""
import re

from .. import net
from ..config import BOMBING

SEARCH_LIMIT = 50_000
MAX_OVERSHOOT = 4


def _fetch(name: str) -> dict:
    try:
        value = net.fetch_json(f"{BOMBING}/{name}.json", 3 * net.DAY)
        return value if isinstance(value, dict) else {}
    except (net.Unavailable, ValueError, TypeError):
        return {}


def load() -> dict:
    """Charge paresseusement les hardpoints et leur correspondance avec les avions."""
    return {"armament": _fetch("armament"), "images": _fetch("images")}


def decode(source: dict, unit_id: str) -> dict | None:
    """Déplie le format compact d'`armament.json` pour un avion."""
    unit = source.get("units", {}).get(unit_id)
    if not unit:
        return None
    files, stores = source.get("files", []), source.get("stores", [])

    def store_at(index: int) -> dict:
        raw = stores[index]
        store = {"name": raw.get("n") or files[index], "short": raw.get("s"), "massKg": raw.get("kg"),
                 "kind": raw.get("k"), "bomb": None, "holds": raw.get("h", 1), "iconType": raw.get("i"),
                 "missile": None}
        if raw.get("b"):
            store["bomb"] = {"id": raw["b"][0], "count": raw["b"][1]}
        if raw.get("a"):
            store["missile"] = {"id": raw["a"][0], "count": raw["a"][1], "ir": raw["a"][2] == 1,
                                "rangeM": raw["a"][3]}
        return store

    hardpoints = []
    for slot in unit.get("slots", []):
        options = []
        for option in slot.get("o", []):
            weights = option.get("w")
            entries = [(weights, 1)] if isinstance(weights, (int, float)) else (weights or [])
            options.append({"name": option["n"], "iconType": option.get("i"), "machLimit": option.get("m"),
                            "stores": [{"store": store_at(index), "count": count} for index, count in entries]})
        hardpoints.append({"index": slot["i"], "options": options})
    return {"maxLoadKg": unit.get("max"), "perWingKg": unit.get("left"), "disbalanceKg": unit.get("diff"),
            "hardpoints": hardpoints,
            "exclusions": [tuple(rule) for rule in unit.get("bans", [])],
            "dependencies": [tuple(rule) for rule in unit.get("reqs", [])]}


def option_at(armament: dict, slot: int, name: str) -> dict | None:
    hardpoint = next((item for item in armament["hardpoints"] if item["index"] == slot), None)
    if not hardpoint:
        return None
    return next((option for option in hardpoint["options"] if option["name"] == name), None)


def mass_of_option(option: dict) -> float:
    return sum((entry["store"].get("massKg") or 0) * entry["count"] for entry in option["stores"])


def mass_of(build: dict, armament: dict) -> float:
    return sum(mass_of_option(option) for slot, name in build.items()
               if (option := option_at(armament, slot, name)) is not None)


def _designation(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def variant_of(bomb: dict | None, of: dict | None) -> bool:
    """Indique si une arme peut remplacer une variante nommée par la feuille."""
    if not bomb or not of or bomb.get("kind") != of.get("kind"):
        return False
    if of.get("damageValue") is None or bomb.get("damageValue") != of.get("damageValue"):
        return False
    name = _designation(of.get("chartName") or of.get("fullName") or "")
    return bool(name) and name in _designation(bomb.get("fullName") or "")


def _empty_score() -> dict:
    return {"total": 0, "ir": 0, "rangeM": 0}


def _add_score(first: dict, second: dict) -> dict:
    return {key: first[key] + second[key] for key in ("total", "ir", "rangeM")}


def _score_value(score: dict) -> tuple:
    return score["total"], min(score["ir"], 2), score["rangeM"]


def _target(wanted: list) -> dict:
    target = {}
    for item in wanted:
        if item["count"] > 0:
            target[item["bombId"]] = target.get(item["bombId"], 0) + item["count"]
    return target


def _key_of(bomb_id: str, target: dict, bombs: dict) -> str | None:
    if bomb_id in target:
        return bomb_id
    bomb = bombs.get(bomb_id)
    for wanted_id in target:
        if variant_of(bomb, bombs.get(wanted_id)):
            return wanted_id
    return None


def _option_rounds(option: dict, target: dict, bombs: dict) -> dict | None:
    rounds = {key: 0 for key in target}
    for entry in option["stores"]:
        bomb = entry["store"].get("bomb")
        if not bomb:
            return None
        key = _key_of(bomb["id"], target, bombs)
        if key is None:
            return None
        rounds[key] += bomb["count"] * entry["count"]
    return rounds if any(rounds.values()) else None


def _option_missile_score(option: dict) -> dict | None:
    if not option["stores"] or not all(entry["store"].get("missile") for entry in option["stores"]):
        return None
    score = _empty_score()
    for entry in option["stores"]:
        missile = entry["store"]["missile"]
        count = missile["count"] * entry["count"]
        score["total"] += count
        score["ir"] += count if missile["ir"] else 0
        score["rangeM"] += missile["rangeM"] * count
    return score


def _barred(armament: dict) -> dict:
    barred = {}
    for slot, option, other_slot, other_option in armament.get("exclusions", []):
        barred.setdefault((slot, option), set()).add((other_slot, other_option))
        barred.setdefault((other_slot, other_option), set()).add((slot, option))
    return barred


def unmet_dependencies(build: dict, armament: dict) -> list:
    """Dépendances déclarées mais non satisfaites ; elles sont signalées, pas bloquées."""
    return [rule for rule in armament.get("dependencies", [])
            if build.get(rule[0]) == rule[1] and build.get(rule[2]) != rule[3]]


def missiles_in(build: dict, armament: dict) -> list:
    counts = {}
    for slot, name in build.items():
        option = option_at(armament, slot, name)
        for entry in (option or {}).get("stores", []):
            missile = entry["store"].get("missile")
            if not missile:
                continue
            known = counts.setdefault(missile["id"], {"id": missile["id"],
                                                      "name": entry["store"].get("short") or entry["store"]["name"],
                                                      "count": 0})
            known["count"] += missile["count"] * entry["count"]
    return sorted(counts.values(), key=lambda item: (-item["count"], item["name"]))


def missile_score(build: dict, armament: dict) -> dict:
    score = _empty_score()
    for slot, name in build.items():
        option = option_at(armament, slot, name)
        for entry in (option or {}).get("stores", []):
            missile = entry["store"].get("missile")
            if not missile:
                continue
            count = missile["count"] * entry["count"]
            score["total"] += count
            score["ir"] += count if missile["ir"] else 0
            score["rangeM"] += missile["rangeM"] * count
    return score


def _stations(armament: dict, target: dict, bombs: dict, allow_missiles: bool) -> list:
    stations = []
    for hardpoint in armament["hardpoints"]:
        bomb_choices, missile_choices = [], []
        for option in hardpoint["options"]:
            rounds = _option_rounds(option, target, bombs)
            if rounds is not None:
                bomb_choices.append({"name": option["name"], "rounds": rounds, "kg": mass_of_option(option),
                                     "score": _empty_score()})
            score = _option_missile_score(option) if allow_missiles else None
            if score is not None:
                missile_choices.append({"name": option["name"], "rounds": {key: 0 for key in target},
                                        "kg": mass_of_option(option), "score": score})
        bomb_choices.sort(key=lambda choice: -sum(choice["rounds"].values()))
        missile_choices.sort(key=lambda choice: _score_value(choice["score"]), reverse=True)
        stations.append({"slot": hardpoint["index"], "choices": bomb_choices + missile_choices})
    return stations


def _search(armament: dict, target: dict, bombs: dict, overshoot: int, allow_missiles: bool) -> dict | None:
    stations = _stations(armament, target, bombs, allow_missiles)
    keys = list(target)
    room = [[0] * len(keys) for _ in range(len(stations) + 1)]
    missile_room = [_empty_score() for _ in range(len(stations) + 1)]
    for index in range(len(stations) - 1, -1, -1):
        choices = stations[index]["choices"]
        room[index] = [room[index + 1][position] + max((choice["rounds"].get(key, 0) for choice in choices), default=0)
                       for position, key in enumerate(keys)]
        missile_room[index] = {field: missile_room[index + 1][field]
                               + max((choice["score"][field] for choice in choices), default=0)
                               for field in ("total", "ir", "rangeM")}
    barred = _barred(armament)
    limit = armament.get("maxLoadKg")
    chosen, best_build, best_value = {}, None, None
    steps = 0

    def visit(index: int, left: list, spare: int, kg: float, score: dict) -> None:
        nonlocal best_build, best_value, steps
        steps += 1
        if steps > SEARCH_LIMIT or any(left[position] > room[index][position] for position in range(len(keys))):
            return
        bound = _add_score(score, missile_room[index])
        if best_value is not None and _score_value(bound) <= best_value:
            return
        if index == len(stations):
            if all(count <= 0 for count in left):
                value = _score_value(score)
                if best_value is None or value > best_value:
                    best_build, best_value = dict(chosen), value
            return
        station = stations[index]
        for choice in station["choices"]:
            extra = sum(max(0, choice["rounds"].get(key, 0) - max(left[position], 0))
                        for position, key in enumerate(keys))
            if spare + extra > overshoot:
                continue
            next_kg = kg + choice["kg"]
            if limit is not None and next_kg > limit:
                continue
            pick = (station["slot"], choice["name"])
            if any(other in barred.get(pick, set()) for other in chosen.items()):
                continue
            chosen[station["slot"]] = choice["name"]
            visit(index + 1, [left[position] - choice["rounds"].get(key, 0)
                              for position, key in enumerate(keys)], spare + extra, next_kg,
                  _add_score(score, choice["score"]))
            del chosen[station["slot"]]
        visit(index + 1, left, spare, kg, score)

    visit(0, [target[key] for key in keys], 0, 0, _empty_score())
    return best_build


def plan_loadout(armament: dict | None, wanted: list, bombs: dict) -> dict | None:
    """Monte les bombs demandées et remplit les pylônes libres avec les meilleurs missiles."""
    target = _target(wanted)
    if not armament or not target:
        return None
    best_build = None
    for overshoot in range(MAX_OVERSHOOT + 1):
        candidate = _search(armament, target, bombs, overshoot, True)
        if candidate is not None:
            best_build = candidate
            break
    if best_build is None:
        for overshoot in range(MAX_OVERSHOOT + 1):
            candidate = _search(armament, target, bombs, overshoot, False)
            if candidate is not None:
                best_build = candidate
                break
    if best_build is None:
        return None
    return {"build": best_build, "missiles": missiles_in(best_build, armament),
            "score": missile_score(best_build, armament), "unmet": unmet_dependencies(best_build, armament)}
