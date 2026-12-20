"""Écart de BR entre son alignement et le haut de la partie, d'après les replays.

Les replays donnent le rang économique de matchmaking de chaque joueur ; l'écart
est compté en crans (1 cran = 0.3 ou 0.4 BR, 3 crans = 1.0 BR).
"""
from ..gamedata import br_from_economic

STEPS = 3          # au-delà (événements), on regroupe avec le cran 3


def step(battle: dict) -> int:
    return max(0, min(STEPS, battle["top"] - battle["mine"]))


def spread(battle: dict) -> float:
    """Écart en BR."""
    return round(br_from_economic(battle["top"]) - br_from_economic(battle["mine"]), 1)


def branch_of(data, vehicles: list) -> str:
    """"ground", "naval" ou "air", d'après l'alignement (un alignement terrestre a aussi des avions)."""
    found = {data.vehicles[v].branch for v in vehicles if v in data.vehicles}
    if "army" in found:
        return "ground"
    if found & {"ships", "boats"}:
        return "naval"
    return "air" if found else ""


def summary(battles: list) -> dict:
    count = len(battles)
    decided = [b for b in battles if b["status"] in ("success", "fail")]
    kills, deaths = sum(b["kills"] for b in battles), sum(b["deaths"] for b in battles)
    return {
        "battles": count,
        "win_rate": 100 * sum(b["status"] == "success" for b in decided) / len(decided) if decided else None,
        "kills": kills / count if count else 0,
        "deaths": deaths / count if count else 0,
        "kd": kills / deaths if deaths else None,
        "score": sum(b["score"] for b in battles) / count if count else 0,
        "spread": sum(spread(b) for b in battles) / count if count else 0,
        "top": 100 * sum(step(b) == 0 for b in battles) / count if count else 0,
        "full": 100 * sum(step(b) == STEPS for b in battles) / count if count else 0,
    }


def by_step(battles: list) -> list:
    return [summary([b for b in battles if step(b) == index]) for index in range(STEPS + 1)]


def by_br(battles: list) -> list:
    groups = {}
    for battle in battles:
        groups.setdefault(br_from_economic(battle["mine"]), []).append(battle)
    return [(br, summary(group)) for br, group in sorted(groups.items())]


def evolution(battles: list, window: int = 20) -> list:
    """[(horodatage, BR moyen joué, écart moyen)] en moyenne glissante sur les `window` dernières parties."""
    ordered = sorted(battles, key=lambda b: b["time"])
    points = []
    for index, battle in enumerate(ordered):
        recent = ordered[max(0, index - window + 1):index + 1]
        points.append((battle["time"],
                       sum(br_from_economic(b["mine"]) for b in recent) / len(recent),
                       sum(spread(b) for b in recent) / len(recent)))
    return points


MIN_KNOWN = 8          # joueurs dont le rang est connu en dessous desquels on n'estime pas le nombre de joueurs au-dessus
ABOVE_STEPS = (("none", 0, 0), ("few", 1, 3), ("several", 4, 7), ("many", 8, 10 ** 6))


def above_count(battle: dict):
    """Nombre de joueurs dont le BR est plus haut que le tien, ou None si trop peu de rangs sont connus.

    Un replay ne liste parfois qu'une partie des joueurs : le total est alors estimé d'après la part connue.
    """
    known = battle.get("known", 0)
    if known < MIN_KNOWN:
        return None
    others = max(battle.get("players", 0) - 1, known)
    return battle["above"] if known >= others else round(battle["above"] / known * others)


def by_above(battles: list) -> list:
    """[(« none » | « few » | « several » | « many », résumé)] selon le nombre de joueurs au-dessus de ton BR."""
    rows = []
    for key, low, high in ABOVE_STEPS:
        part = [b for b in battles if (n := above_count(b)) is not None and low <= n <= high]
        if part:
            rows.append((key, summary(part)))
    return rows


def above_overview(battles: list) -> dict:
    counts = [n for b in battles if (n := above_count(b)) is not None]
    if not counts:
        return {"battles": 0}
    return {"battles": len(counts), "average": sum(counts) / len(counts),
            "none": 100 * sum(n == 0 for n in counts) / len(counts), "most": max(counts)}
