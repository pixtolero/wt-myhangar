"""Suivi des événements et du battle pass : reste à faire et rythme."""
import datetime as dt
import math
from dataclasses import dataclass


@dataclass
class Forecast:
    remaining: float
    battles: int
    hours: float
    days_left: int            # 0 si l'échéance est passée ou absente
    per_day: float            # points à faire chaque jour
    battles_per_day: int
    minutes_per_day: float
    expected: float           # points attendus aujourd'hui à rythme régulier
    feasible: bool
    status: str               # "done", "ahead", "behind", "late", "open"


def parse_date(text: str):
    try:
        return dt.date.fromisoformat((text or "")[:10])
    except ValueError:
        return None


def forecast(tracker: dict, today: dt.date) -> Forecast:
    target = max(0.0, tracker.get("target", 0))
    current = max(0.0, tracker.get("current", 0))
    per_battle = max(0.0, tracker.get("per_battle", 0))
    minutes = max(0.0, tracker.get("minutes", 10))
    cap = max(0.0, tracker.get("daily_cap", 0))
    start, end = parse_date(tracker.get("start")), parse_date(tracker.get("end"))

    remaining = max(0.0, target - current)
    battles = math.ceil(remaining / per_battle) if per_battle else 0
    days_left = max(0, (end - today).days + 1) if end else 0    # le dernier jour compte
    per_day = remaining / days_left if days_left else 0.0
    battles_day = math.ceil(per_day / per_battle) if per_battle else 0

    expected = 0.0
    if start and end and end >= start:
        total = (end - start).days + 1
        expected = target * max(0, min(total, (today - start).days)) / total

    feasible = not (end and remaining and (not days_left or (cap and per_day > cap)))
    if not remaining:
        status = "done"
    elif end and not feasible:
        status = "late"
    elif not (start and end):
        status = "open"
    else:
        status = "ahead" if current >= expected else "behind"
    return Forecast(remaining, battles, battles * minutes / 60, days_left, per_day,
                    battles_day, battles_day * minutes, expected, feasible, status)


def load_entries(*sources) -> list:
    """Sources par ordre de priorité croissante (fichier fourni, dépôt en ligne, fichier de l'utilisateur) :
    une entrée plus prioritaire remplace celle de même id."""
    merged = {}
    for source in sources:
        entries = source.get("entries") if isinstance(source, dict) else None
        for entry in entries if isinstance(entries, list) else []:
            if isinstance(entry, dict) and entry.get("name") and entry.get("id"):
                merged[entry["id"]] = entry
    return list(merged.values())
