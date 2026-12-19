"""Historique des combats : filtres sur les parties lues dans les replays."""
import csv
import datetime as dt
import io

from ..gamedata import MODES, br_from_economic
from . import lineups, matchmaking

RESULTS = ("success", "fail", "other")
KINDS = ("domination", "conquest", "battle", "other")
MIN_MAP_BATTLES = 5       # en dessous, une carte ne donne pas de tendance fiable
WEAK_RATE = 35            # taux de victoire sous lequel on signale une carte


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


def select(data, battles: list, nation="", branch="", mode=None, br=None, result="", vehicle="", map_id="", kind="", lineup="") -> list:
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
             and (not kind or b.get("kind") == kind)
             and (not lineup or lineups.key_of(b["vehicles"]) == lineup)
             and (not branch or matchmaking.branch_of(data, b["vehicles"]) == branch)]
    return sorted(found, key=lambda b: -b["time"])


def by_kind(battles: list) -> list:
    """[(type de partie, résumé)] des plus jouées aux moins jouées."""
    groups = {}
    for battle in battles:
        if battle.get("kind"):
            groups.setdefault(battle["kind"], []).append(battle)
    rows = [(kind, matchmaking.summary(group)) for kind, group in groups.items()]
    return sorted(rows, key=lambda item: (-item[1]["battles"], item[0]))


def map_extremes(battles: list):
    """(meilleure, pire) carte par taux de victoire, parmi celles jouées au moins MIN_MAP_BATTLES fois.

    Chaque élément est (carte, résumé) ; None quand aucune carte n'a assez de combats ou qu'une seule existe.
    """
    rated = [(name, part) for name, part in by_map(battles)
             if part["battles"] >= MIN_MAP_BATTLES and part["win_rate"] is not None]
    if len(rated) < 2:
        return None, None
    rated.sort(key=lambda item: (-item[1]["win_rate"], item[0]))
    return rated[0], rated[-1]


def weak_maps(battles: list) -> list:
    """Cartes très jouées où le taux de victoire est faible, de la pire à la moins mauvaise."""
    found = [(name, part) for name, part in by_map(battles)
             if part["battles"] >= MIN_MAP_BATTLES and part["win_rate"] is not None
             and part["win_rate"] <= WEAK_RATE]
    return sorted(found, key=lambda item: item[1]["win_rate"])


def _safe(text) -> str:
    """Un tableur interprète une cellule commençant par = + - @ comme une formule."""
    text = str(text)
    return "'" + text if text[:1] in ("=", "+", "-", "@") else text


def to_csv(data, battles: list) -> str:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["date", "mode", "nation", "branch", "map", "game_type", "my_br", "top_br", "br_spread",
                     "result", "kills", "deaths", "assists", "score", "place", "players", "team_place", "squad_size",
                     "air_kills", "ground_kills", "naval_kills", "ai_kills", "captures", "team_kills", "lineup"])
    for b in sorted(battles, key=lambda b: b["time"]):
        mode = MODES[b["mode"]] if b["mode"] is not None else ""
        writer.writerow([dt.datetime.fromtimestamp(b["time"]).strftime("%Y-%m-%d %H:%M:%S"), mode, _safe(b["nation"]),
                         matchmaking.branch_of(data, b["vehicles"]), _safe(b.get("map", "")), b.get("kind", ""),
                         f"{played_br(b):.1f}", f"{br_from_economic(b['top']):.1f}",
                         f"{matchmaking.spread(b):.1f}", b["status"], b["kills"], b["deaths"], b["assists"],
                         b["score"], b.get("place", ""), b.get("players", ""), b.get("team_place", ""),
                         b.get("squad", ""), b.get("air", ""), b.get("ground", ""), b.get("naval", ""),
                         b.get("bots", ""), b.get("captures", ""), b.get("team_kills", ""), _safe("; ".join(data.vehicles[v].name if v in data.vehicles else v
                                                     for v in b["vehicles"]))])
    return out.getvalue()
