"""Statistiques personnelles calculées à partir des parties lues dans les replays."""
import datetime as dt

from .matchmaking import summary


def by_mode(battles: list) -> list:
    return [(mode, summary([b for b in battles if b["mode"] == mode])) for mode in (0, 1, 2)]


def by_nation(battles: list) -> list:
    groups = {}
    for battle in battles:
        groups.setdefault(battle.get("nation", ""), []).append(battle)
    return sorted(((n, summary(g)) for n, g in groups.items() if n), key=lambda item: -item[1]["battles"])


def evolution(battles: list, window: int = 20) -> list:
    """[(horodatage, % de victoires ou None, K/D ou None)] en moyenne glissante."""
    ordered = sorted(battles, key=lambda b: b["time"])
    points = []
    for index, battle in enumerate(ordered):
        recent = summary(ordered[max(0, index - window + 1):index + 1])
        points.append((battle["time"], recent["win_rate"], recent["kd"]))
    return points


PERIODS = {"all": None, "7": 7, "30": 30, "90": 90}


def in_period(battles: list, days: int | None, now: int | None = None) -> list:
    """Parties des `days` derniers jours (toutes si `days` est None)."""
    if not days:
        return battles
    import time as _time
    cutoff = (now if now is not None else _time.time()) - days * 86400
    return [b for b in battles if b["time"] >= cutoff]


def by_vehicle(battles: list, vehicle_ids=None) -> list:
    """Une ligne par véhicule emmené en combat : la partie compte pour chacun d'eux.

    Le replay ne dit pas quels véhicules ont réellement servi ; ce sont donc les résultats des parties
    où le véhicule faisait partie de la sélection."""
    groups = {}
    for battle in battles:
        for vehicle in battle.get("vehicles", []):
            if vehicle_ids is None or vehicle in vehicle_ids:
                groups.setdefault(vehicle, []).append(battle)
    rows = []
    for vehicle, group in groups.items():
        part = summary(group)
        part.update(id=vehicle, wins=sum(b["status"] == "success" for b in group),
                    losses=sum(b["status"] == "fail" for b in group))
        rows.append(part)
    return rows


SORTS = {
    "played": lambda r: (-r["battles"], r["id"]),
    "losses": lambda r: (-r["losses"], -r["battles"], r["id"]),
    "worst": lambda r: (r["win_rate"] is None, r["win_rate"] or 0, -r["battles"], r["id"]),
    "best": lambda r: (r["win_rate"] is None, -(r["win_rate"] or 0), -r["battles"], r["id"]),
    "kd": lambda r: (r["kd"] is None, -(r["kd"] or 0), -r["battles"], r["id"]),
}
MIN_FOR_RANKING = 3          # en dessous, un taux de victoire ne dit rien


def ranked(rows: list, order: str) -> list:
    """Trie les véhicules ; les classements par taux ou K/D ignorent ceux joués trop peu."""
    if order in ("worst", "best", "kd"):
        rows = [r for r in rows if r["battles"] >= MIN_FOR_RANKING]
    return sorted(rows, key=SORTS[order])


def day(time: int) -> dt.date:
    return dt.date.fromtimestamp(time)
