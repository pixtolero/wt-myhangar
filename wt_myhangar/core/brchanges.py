"""Changements de BR d'une version du jeu à l'autre.

Les données de jeu en cache ne contiennent que la version courante : l'application garde donc elle-même
un instantané des BR (dans son état) et le compare à chaque nouvelle version."""
from .roster import MAX_SPREAD


def snapshot(data) -> dict:
    return {unit: list(v.br) for unit, v in data.vehicles.items()}


def sync(record: dict, data) -> dict:
    """Met à jour l'enregistrement `{version, br, changes, seen, since}` avec la version de `data`.

    Les changements pas encore vus restent d'une version à l'autre : le BR d'origine est celui d'avant le
    premier changement. Un véhicule déjà vu qui change de nouveau redevient à regarder."""
    current = snapshot(data)
    if not record or not record.get("version"):
        return {"version": data.version, "br": current, "changes": {}, "seen": [], "since": ""}
    if record["version"] == data.version:
        return record
    before, pending = record.get("br", {}), record.get("changes", {})
    seen = set(record.get("seen", []))
    changes = {}
    for unit, new in current.items():
        if unit in before and before[unit] != new:
            old = pending[unit]["old"] if unit in pending else before[unit]
            seen.discard(unit)
        elif unit in pending:
            old = pending[unit]["old"]
        else:
            continue
        if old != new:
            changes[unit] = {"old": list(old), "new": list(new)}
    since = record.get("since") or record["version"] if changes else ""
    return {"version": data.version, "br": current, "changes": changes,
            "seen": sorted(seen & set(changes)), "since": since if changes else ""}


def affected(record: dict, mode: int) -> list:
    """[(identifiant, ancien BR, nouveau BR)] pour le mode choisi, du plus gros changement au plus petit."""
    found = [(unit, c["old"][mode], c["new"][mode]) for unit, c in record.get("changes", {}).items()
             if c["old"][mode] != c["new"][mode]]
    return sorted(found, key=lambda item: (-abs(item[2] - item[1]), -item[2], item[0]))


def pending(record: dict, mode: int) -> int:
    seen = set(record.get("seen", []))
    return sum(unit not in seen for unit, _o, _n in affected(record, mode))


def mark(record: dict, units, seen=True) -> dict:
    """Marque comme vus (ou à revoir) ces véhicules ; renvoie un nouvel enregistrement."""
    now = set(record.get("seen", []))
    now = now | set(units) if seen else now - set(units)
    return {**record, "seen": sorted(now & set(record.get("changes", {})))}


def lineups_to_check(data, record: dict, lineups: list) -> list:
    """Alignements enregistrés qui contiennent un véhicule dont le BR a changé (dans le mode de l'alignement).

    [(alignement, écart actuel, véhicules concernés, dépasse 1.0)] : ceux qui dépassent viennent d'abord."""
    changes, found = record.get("changes", {}), []
    for lineup in lineups:
        mode = lineup.get("mode", 1)
        vehicles = [data.vehicles[u] for u in lineup.get("vehicles", []) if u in data.vehicles]
        moved = [v for v in vehicles if v.id in changes and changes[v.id]["old"][mode] != changes[v.id]["new"][mode]]
        if not moved:
            continue
        brs = [v.fight_br(mode, lineup.get("group", "air")) for v in vehicles]
        gap = round(max(brs) - min(brs), 1)
        found.append((lineup, gap, moved, gap > MAX_SPREAD))
    return sorted(found, key=lambda item: (not item[3], -item[1]))
