"""Équilibre du garage : couverture de l'arbre de recherche par nation, branche et rang."""

MAX_RANK = 8


def tree_vehicles(data, nation: str = "", branch: str = "") -> list:
    """Véhicules de l'arbre à rechercher (hors réserve, premium, escadron et événements)."""
    return [v for v in data.vehicles.values()
            if v.kind == "tree" and not v.reserve
            and (not nation or v.nation == nation) and (not branch or v.branch == branch)]


def coverage(vehicles: list, owned: set) -> dict:
    total = len(vehicles)
    have = sum(v.id in owned for v in vehicles)
    ranks = [v.rank for v in vehicles if v.id in owned]
    return {"total": total, "owned": have, "share": 100 * have / total if total else 0.0,
            "top_rank": max(ranks) if ranks else 0}


def by_nation(data, owned: set, branch: str = "") -> list:
    """[(nation, couverture)] triées de la plus développée à la moins développée."""
    nations = sorted({v.nation for v in tree_vehicles(data)})
    rows = [(n, coverage(tree_vehicles(data, n, branch), owned)) for n in nations]
    rows = [(n, c) for n, c in rows if c["total"]]
    return sorted(rows, key=lambda item: (-item[1]["share"], item[0]))


def by_branch(data, owned: set, nation: str = "") -> list:
    branches = sorted({v.branch for v in tree_vehicles(data, nation)})
    return [(b, coverage(tree_vehicles(data, nation, b), owned)) for b in branches]


def by_rank(data, owned: set, nation: str = "", branch: str = "") -> list:
    """[(rang, couverture)] pour les rangs présents."""
    vehicles = tree_vehicles(data, nation, branch)
    return [(rank, coverage([v for v in vehicles if v.rank == rank], owned))
            for rank in sorted({v.rank for v in vehicles})]


def to_strengthen(data, owned: set, count: int = 3) -> list:
    """Combinaisons (nation, branche) où le garage est le plus en retrait, parmi celles déjà entamées.

    Une combinaison sans aucun véhicule possédé est ignorée : ce n'est pas un déséquilibre mais un choix.
    """
    found = []
    for nation in sorted({v.nation for v in tree_vehicles(data)}):
        for branch, part in by_branch(data, owned, nation):
            if part["owned"]:
                found.append((nation, branch, part))
    return sorted(found, key=lambda item: (item[2]["share"], item[0]))[:count]


def next_step(data, owned: set, nation: str, branch: str):
    """Premier véhicule non possédé de la branche dont le prérequis est possédé (ou sans prérequis)."""
    options = [v for v in tree_vehicles(data, nation, branch)
               if v.id not in owned and (not v.parent or v.parent in owned)]
    return min(options, key=lambda v: (v.rank, v.order), default=None)
