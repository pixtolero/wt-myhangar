"""Place dans la partie, escouade, force relative des équipes, kills et objectifs (champs lus dans les replays)."""
from . import matchmaking

REGULAR_MIN = 3        # combats en commun pour qu'un équipier compte comme régulier
EVEN = 1.0             # écart de rang économique (1 rang ≈ 0,33 BR) en deçà duquel les équipes sont à égalité
MIN_COVERED = 4        # joueurs connus par équipe pour que la comparaison soit fiable
COMBAT = ("air", "ground", "naval", "bots", "assists", "captures", "zone_damage", "award_damage", "evades",
          "intercepts", "team_kills")


def placement(battles: list) -> dict:
    """Place moyenne, part du score de l'équipe et fréquence dans le haut du classement."""
    rated = [b for b in battles if b.get("place")]
    if not rated:
        return {"battles": 0}
    n = len(rated)
    return {"battles": n,
            "place": sum(b["place"] for b in rated) / n,
            "players": sum(b["players"] for b in rated) / n,
            "top_pct": sum(100 * b["place"] / b["players"] for b in rated) / n,
            "team_top3": 100 * sum(b["team_place"] <= 3 for b in rated) / n,
            "team_first": 100 * sum(b["team_place"] == 1 for b in rated) / n,
            "share": sum(b["share"] for b in rated) / n,
            "best": min(b["place"] for b in rated)}


def squad_split(battles: list) -> list:
    """[(taille, résumé)] : 1 = seul, 2 = duo, 3 = trois joueurs ou plus."""
    groups = {}
    for b in battles:
        if b.get("squad"):
            groups.setdefault(min(b["squad"], 3), []).append(b)
    return [(size, matchmaking.summary(groups[size])) for size in sorted(groups)]


def regulars(battles: list) -> list:
    """[(nom, résumé)] des équipiers rencontrés au moins REGULAR_MIN fois, les plus fréquents d'abord."""
    groups, names = {}, {}
    for b in battles:
        for ident, name in b.get("mates", ()):
            groups.setdefault(ident, []).append(b)
            names[ident] = name or ident
    rows = [(names[i], matchmaking.summary(group)) for i, group in groups.items() if len(group) >= REGULAR_MIN]
    return sorted(rows, key=lambda item: (-item[1]["battles"], item[0]))


def strength_gap(battle: dict):
    """Rang moyen de ton équipe moins celui de l'équipe adverse, ou None si trop peu de joueurs sont connus."""
    if battle.get("ally_n", 0) < MIN_COVERED or battle.get("enemy_n", 0) < MIN_COVERED:
        return None
    return battle["ally_rank"] - battle["enemy_rank"]


def by_strength(battles: list) -> list:
    """[(« weaker » | « even » | « stronger », résumé)] selon la force de ton équipe face à l'adversaire."""
    groups = {}
    for b in battles:
        gap = strength_gap(b)
        if gap is not None:
            groups.setdefault("weaker" if gap <= -EVEN else "stronger" if gap >= EVEN else "even", []).append(b)
    return [(key, matchmaking.summary(groups[key])) for key in ("weaker", "even", "stronger") if key in groups]


def combat(battles: list) -> dict:
    """Moyenne par combat de chaque compteur (kills par type, assistances, objectifs…)."""
    rated = [b for b in battles if "air" in b]
    if not rated:
        return {}
    return {key: sum(b.get(key, 0) for b in rated) / len(rated) for key in COMBAT}
