"""Habitudes de jeu : séries de victoires et de défaites, résultats selon l'heure et le jour."""
import datetime as dt

from . import matchmaking

# (clé, heure de début incluse, heure de fin exclue)
SLOTS = (("night", 0, 6), ("morning", 6, 12), ("afternoon", 12, 18), ("evening", 18, 24))


def streaks(battles: list) -> dict:
    """Série en cours et meilleures séries ; les parties sans résultat sont ignorées."""
    decided = [b["status"] for b in sorted(battles, key=lambda b: b["time"]) if b["status"] in ("success", "fail")]
    best = {"success": 0, "fail": 0}
    run, last = 0, None
    for status in decided:
        run = run + 1 if status == last else 1
        last = status
        best[status] = max(best[status], run)
    return {"current": run if decided else 0, "current_kind": last, "wins": best["success"], "losses": best["fail"]}


def _when(battle: dict) -> dt.datetime:
    return dt.datetime.fromtimestamp(battle["time"])


def slot_of(battle: dict) -> str:
    hour = _when(battle).hour
    return next(key for key, start, end in SLOTS if start <= hour < end)


def by_slot(battles: list) -> list:
    """[(plage, résumé)] pour chaque moment de la journée ayant au moins un combat."""
    rows = [(key, matchmaking.summary([b for b in battles if slot_of(b) == key])) for key, _s, _e in SLOTS]
    return [(key, part) for key, part in rows if part["battles"]]


def by_weekday(battles: list) -> list:
    """[(jour 0 = lundi, résumé)] pour chaque jour ayant au moins un combat."""
    rows = [(day, matchmaking.summary([b for b in battles if _when(b).weekday() == day])) for day in range(7)]
    return [(day, part) for day, part in rows if part["battles"]]
