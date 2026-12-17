"""Note « meta » de 0 à 100.

Chaque véhicule est comparé aux véhicules de la même branche qu'il rencontre
(BR ± 1.0) : taux de victoire et victoires par apparition, pondérés selon son
rôle. Les petits échantillons sont ramenés vers la moyenne.
"""
import math
from statistics import fmean, pstdev

# Poids : (victoires, frags terrestres, frags aériens, frags navals)
WEIGHTS = {
    "tank": (0.30, 0.65, 0.05, 0), "heavy_tank": (0.30, 0.65, 0.05, 0),
    "tank_destroyer": (0.25, 0.70, 0.05, 0), "SPAA": (0.20, 0.20, 0.60, 0),
    "fighter": (0.35, 0.05, 0.60, 0), "assault": (0.35, 0.45, 0.20, 0),
    "bomber": (0.45, 0.45, 0.10, 0), "helicopter": (0.35, 0.50, 0.15, 0),
}
NAVAL = (0.35, 0.0, 0.15, 0.50)
CONFIDENCE_BATTLES = 3000


def _values(row):
    spawns = max(row["spawns"], 1)
    return (row["winrate"], row["ground"] / spawns, row["air"] / spawns, row["naval"] / spawns)


def scores(data, stats: dict, mode: int) -> dict:
    pool = {}
    for unit, row in stats.items():
        v = data.vehicles.get(unit)
        if v and row["battles"] >= 100:
            pool.setdefault(v.branch, []).append((v, row, _values(row)))
    result = {}
    for branch, entries in pool.items():
        cache = {}
        for v, row, values in entries:
            br = v.br[mode]
            if br not in cache:
                peers = [e[2] for e in entries if abs(e[0].br[mode] - br) <= 1.01]
                cache[br] = [(fmean(column), pstdev(column)) for column in zip(*peers)]
            weights = NAVAL if branch in ("ships", "boats") else WEIGHTS.get(v.cls, (0.4, 0.3, 0.3, 0))
            z = 0.0
            for value, weight, (mean, deviation) in zip(values, weights, cache[br]):
                if deviation > 0:
                    z += weight * max(-3.0, min(3.0, (value - mean) / deviation))
            z *= row["battles"] / (row["battles"] + CONFIDENCE_BATTLES)
            result[v.id] = 100 / (1 + math.exp(-1.3 * z))
    return result


def heatmap(data, score: dict, mode: int, branch: str, top: int = 5) -> dict:
    """{(nation, BR entier): (force, véhicules)} : moyenne des `top` meilleures notes."""
    cells = {}
    for unit, value in score.items():
        v = data.vehicles[unit]
        if v.branch == branch:
            cells.setdefault((v.nation, int(v.br[mode])), []).append((value, v))
    result = {}
    for key, entries in cells.items():
        entries.sort(key=lambda e: -e[0])
        result[key] = (fmean(e[0] for e in entries[:top]), entries)
    return result
