"""Historique des combats : filtres sur les parties lues dans les replays."""
from ..gamedata import br_from_economic
from . import matchmaking

RESULTS = ("success", "fail", "other")


def result_of(battle: dict) -> str:
    return battle["status"] if battle["status"] in ("success", "fail") else "other"


def played_br(battle: dict) -> float:
    return br_from_economic(battle["mine"])


def map_name(map_id: str) -> str:
    """Nom lisible d'une carte, d'après son identifiant (les noms localisés ne sont pas dans le replay)."""
    return map_id.replace("_", " ").title() if map_id else ""


def maps_in(battles: list) -> dict:
    """{carte: nombre de combats}."""
    count = {}
    for battle in battles:
        if battle.get("map"):
            count[battle["map"]] = count.get(battle["map"], 0) + 1
    return count


def by_map(battles: list) -> list:
    """[(carte, résumé)] des plus jouées aux moins jouées."""
    groups = {}
    for battle in battles:
        if battle.get("map"):
            groups.setdefault(battle["map"], []).append(battle)
    rows = [(name, matchmaking.summary(group)) for name, group in groups.items()]
    return sorted(rows, key=lambda item: (-item[1]["battles"], item[0]))


def brs(battles: list) -> list:
    return sorted({played_br(b) for b in battles})


def vehicles_in(battles: list) -> dict:
    """{id de véhicule: nombre de combats où il figure dans l'alignement}."""
    count = {}
    for battle in battles:
        for vehicle in battle["vehicles"]:
            count[vehicle] = count.get(vehicle, 0) + 1
    return count


def nations_in(battles: list) -> list:
    return sorted({b["nation"] for b in battles if b["nation"]})


def select(data, battles: list, nation="", branch="", mode=None, br=None, result="", vehicle="", map_id="") -> list:
    """Combats correspondant à tous les filtres renseignés, du plus récent au plus ancien.

    `vehicle` : le véhicule figure dans l'alignement (le replay ne dit pas lequel a été conduit).
    """
    found = [b for b in battles
             if (not nation or b["nation"] == nation)
             and (mode is None or b["mode"] == mode)
             and (br is None or played_br(b) == br)
             and (not result or result_of(b) == result)
             and (not vehicle or vehicle in b["vehicles"])
             and (not map_id or b.get("map") == map_id)
             and (not branch or matchmaking.branch_of(data, b["vehicles"]) == branch)]
    return sorted(found, key=lambda b: -b["time"])
