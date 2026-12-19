"""Véhicules les plus présents dans les alignements adverses (d'après les replays).

Un replay donne l'alignement complet de chaque joueur, pas le véhicule qu'il a conduit : on mesure la présence
dans les alignements, pas des rencontres. Certains replays ne listent qu'une partie des joueurs.
"""
MIN_LINEUPS = 20       # alignements adverses observés en dessous desquels les pourcentages ne sont pas affichés


def _count(battles: list, side: str):
    seen, lineups = {}, 0
    for battle in battles:
        for lineup in battle.get(side, ()):
            if not lineup:
                continue
            lineups += 1
            for vehicle in lineup:
                seen[vehicle] = seen.get(vehicle, 0) + 1
    return seen, lineups


def observed(battles: list) -> int:
    """Nombre d'alignements adverses lus dans ces combats."""
    return _count(battles, "enemies")[1]


def most_seen(battles: list, count: int = 15) -> list:
    """[(véhicule, % des alignements adverses, % des alignements alliés)] du plus au moins présent."""
    enemy, enemy_total = _count(battles, "enemies")
    ally, ally_total = _count(battles, "allies")
    if enemy_total < MIN_LINEUPS:
        return []
    rows = [(vehicle, 100 * n / enemy_total, 100 * ally.get(vehicle, 0) / ally_total if ally_total else 0.0)
            for vehicle, n in enemy.items()]
    return sorted(rows, key=lambda row: (-row[1], row[0]))[:count]


def by_nation(data, battles: list) -> list:
    """[(nation, % des véhicules adverses)] des plus aux moins présentes."""
    seen, total = _count(battles, "enemies")
    if total < MIN_LINEUPS:
        return []
    nations = {}
    for vehicle, n in seen.items():
        if vehicle in data.vehicles:
            nation = data.vehicles[vehicle].nation
            nations[nation] = nations.get(nation, 0) + n
    everything = sum(nations.values())
    return sorted(((nation, 100 * n / everything) for nation, n in nations.items()), key=lambda item: -item[1])
