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


def select(data, battles: list, nation="", branch="", mode=None, br=None, result="", vehicle="", map_id="", kind="", lineup="", since=None, until=None) -> list:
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
             and (since is None or b["time"] >= since)
             and (until is None or b["time"] < until)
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


def _midnight(day: dt.date) -> float:
    return dt.datetime.combine(day, dt.time()).timestamp()


def parse_day(text: str):
    """Date AAAA-MM-JJ saisie par l'utilisateur, ou None si elle est vide ou invalide."""
    try:
        return dt.date.fromisoformat(text.strip())
    except ValueError:
        return None


def released(releases: list, today: dt.date, count: int = 4) -> list:
    """Les `count` dernières mises à jour déjà sorties, de la plus récente à la plus ancienne."""
    done = [r for r in releases if r.get("release") and parse_day(r["release"]) and parse_day(r["release"]) <= today]
    return done[::-1][:count]


def period(key: str, releases: list, today: dt.date, start: str = "", end: str = ""):
    """(depuis, jusqu'à) en secondes, début inclus et fin exclue ; None = sans borne.

    `key` : "" (tout), "7d", "30d", "update:<version>" (depuis la sortie de cette mise à jour) ou "custom"
    (dates `start` et `end` incluses, AAAA-MM-JJ ; une date invalide est ignorée).
    """
    if key in ("7d", "30d"):
        return _midnight(today - dt.timedelta(days=int(key[:-1]) - 1)), None
    if key.startswith("update:"):
        found = next((parse_day(r["release"]) for r in releases
                      if r["version"] == key[7:] and r.get("release")), None)
        return (_midnight(found), None) if found else (None, None)
    if key == "custom":
        first, last = parse_day(start), parse_day(end)
        return (_midnight(first) if first else None,
                _midnight(last + dt.timedelta(days=1)) if last else None)
    return None, None


SORTS = ("newest", "oldest", "score", "place", "kills", "spread", "above")


def sort(battles: list, key: str) -> list:
    """Trie la liste des combats ; à égalité, le plus récent d'abord. Une valeur inconnue passe en dernier."""
    def above(b):
        n = matchmaking.above_count(b)
        return (1, 0) if n is None else (0, -n)         # beaucoup de joueurs au-dessus d'abord, inconnu en dernier
    ordered = sorted(battles, key=lambda b: -b["time"])
    keys = {"oldest": lambda b: b["time"], "score": lambda b: -b["score"],
            "place": lambda b: b.get("place") or 10 ** 6, "kills": lambda b: -b["kills"],
            "spread": lambda b: -matchmaking.spread(b), "above": above}
    if key in keys:
        ordered.sort(key=keys[key])
    return ordered
