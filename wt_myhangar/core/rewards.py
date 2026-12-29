"""Estimations de gains par partie."""
from statistics import median

# Durée moyenne d'une partie, en minutes (valeurs par défaut, modifiables dans l'interface).
MINUTES = {"army": (9, 11, 20), "aviation": (8, 10, 25), "helicopters": (9, 11, 20),
           "ships": (10, 12, 20), "boats": (10, 12, 20)}
# Repli quand aucune statistique n'est disponible (RP par partie, rangs I à IX).
FALLBACK_RP = (0, 200, 300, 450, 600, 800, 1000, 1200, 1400, 1600)


def median_rp_by_rank(data, stats: dict, nation: str, branch: str) -> dict:
    """RP médians par partie des véhicules standards, par rang (toutes nations si peu de données)."""
    def collect(same_nation):
        by_rank = {}
        for v in data.vehicles.values():
            row = stats.get(v.id)
            if (row and v.kind == "tree" and v.branch == branch and row["rp"] > 0
                    and row["battles"] >= 100 and (not same_nation or v.nation == nation)):
                by_rank.setdefault(v.rank, []).append(row["rp"])
        return by_rank

    everyone, local = collect(False), collect(True)
    result = {}
    for rank, values in everyone.items():
        result[rank] = median(local[rank]) if len(local.get(rank, [])) >= 5 else median(values)
    return result


def rp_function(by_rank: dict, premium_account: bool, override: float = 0):
    """Renvoie rang -> RP par partie. `override` est la moyenne mesurée par le joueur."""
    def rp_for_rank(rank: int) -> float:
        if override > 0:
            return override
        value = by_rank.get(rank) or FALLBACK_RP[min(rank, 9)]
        return value * (2.0 if premium_account else 1.0)
    return rp_for_rank


def farm_rows(data, stats: dict, mode: int, vehicles, minutes_for) -> list:
    rows = []
    for v in vehicles:
        row = stats.get(v.id)
        if not row or row["battles"] < 100:
            continue
        repair = v.repair[mode] * row["deaths"] / row["battles"]
        per_hour = 60 / minutes_for(v.branch)
        rows.append({"vehicle": v, "rp": row["rp"], "sl": row["sl"], "net_sl": row["sl"] - repair,
                     "rp_hour": row["rp"] * per_hour, "sl_hour": (row["sl"] - repair) * per_hour})
    return rows


def break_even(price, net_per_battle):
    """Combats nécessaires pour rembourser le prix d'achat ; None si le véhicule ne rapporte rien."""
    if not price or not net_per_battle or net_per_battle <= 0:
        return None
    return price / net_per_battle
