"""Récapitulatif de la semaine : combats des 7 derniers jours et RP gagnés."""
import datetime as dt

from . import history, matchmaking

DAYS = 7


def week(battles: list, log: list, now: dt.datetime, days: int = DAYS) -> dict:
    start = now - dt.timedelta(days=days)
    recent = [b for b in battles if start.timestamp() <= b["time"] <= now.timestamp()]
    total = matchmaking.summary(recent)
    maps = [(name, part) for name, part in history.by_map(recent)]
    return {"battles": total["battles"], "win_rate": total["win_rate"], "kd": total["kd"],
            "score": total["score"], "top_map": maps[0][0] if maps else "",
            "rp": rp_gained(log, start.date(), now.date())}


def rp_gained(log: list, start: dt.date, end: dt.date) -> int:
    """RP gagnés entre `start` (exclu) et `end` (inclus) d'après le journal, par véhicule."""
    per_vehicle = {}
    for entry in log:
        per_vehicle.setdefault(entry["vehicle"], []).append((entry["date"], entry["rp"]))
    total = 0
    for points in per_vehicle.values():
        points.sort()
        before = [rp for date, rp in points if date <= start.isoformat()]
        inside = [rp for date, rp in points if start.isoformat() < date <= end.isoformat()]
        if inside:
            baseline = before[-1] if before else inside[0]
            total += max(0, inside[-1] - baseline)
    return total
