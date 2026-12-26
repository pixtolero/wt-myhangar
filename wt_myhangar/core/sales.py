"""Prochaines soldes : estimées d'après les dates des années précédentes (calendrier de la communauté).

Une solde revient à peu près à la même période et le même jour de la semaine : on reporte chaque date récente sur
l'année visée en gardant le jour de la semaine, puis on prend la médiane. Ce n'est pas une annonce officielle."""
import datetime as dt
from statistics import median

KINDS = ("game", "store")       # début en jeu, début en boutique
YEARS = 3                       # nombre d'années récentes utilisées
HIGH, MEDIUM = 3, 7             # étendue (jours) de la fourchette pour une confiance haute / moyenne


def _date(value):
    try:
        return dt.date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def load_catalogue(*sources) -> list:
    """Fusionne les soldes fournies et celles de l'utilisateur (par `id`, les années s'ajoutent)."""
    found = {}
    for source in sources:
        for entry in (source or {}).get("sales", []) if isinstance(source, dict) else []:
            if not isinstance(entry, dict) or not isinstance(entry.get("id"), str) \
                    or not isinstance(entry.get("name"), str) or not isinstance(entry.get("years"), dict):
                continue
            sale = found.setdefault(entry["id"], {"id": entry["id"], "name": entry["name"], "season": "", "years": {}})
            sale["name"], sale["season"] = entry["name"], str(entry.get("season", sale["season"]))
            for year, row in entry["years"].items():
                if not (isinstance(year, str) and year.isdigit() and isinstance(row, dict)):
                    continue
                kept = {kind: _date(row.get(kind)) for kind in KINDS if _date(row.get(kind))}
                if kept or row.get("offer"):
                    sale["years"].setdefault(int(year), {}).update(kept, offer=str(row.get("offer", "")))
    return list(found.values())


def _align(day: dt.date, year: int) -> dt.date:
    """Date de l'année `year` la plus proche du même jour du calendrier, au même jour de la semaine."""
    try:
        base = dt.date(year, day.month, day.day)
    except ValueError:                       # 29 février
        base = dt.date(year, day.month, 28)
    shift = (day.weekday() - base.weekday()) % 7
    return base + dt.timedelta(days=shift - 7 if shift > 3 else shift)


def estimate(history: dict, year: int):
    """{expected, earliest, latest, confidence, years} d'après les `YEARS` dernières années avant `year`.

    `history` : {année: date}. None s'il y a moins de deux années récentes."""
    recent = sorted(y for y in history if y < year)[-YEARS:]
    if len(recent) < 2 or year - recent[0] > YEARS + 2:
        return None
    days = sorted(_align(history[y], year) for y in recent)
    expected = dt.date.fromordinal(round(median(d.toordinal() for d in days)))
    width = (days[-1] - days[0]).days
    return {"expected": expected, "earliest": days[0], "latest": days[-1], "years": recent,
            "confidence": "high" if width <= HIGH else "medium" if width <= MEDIUM else "low"}


def upcoming(sales: list, today: dt.date) -> list:
    """Prochaine solde de chaque type, la plus proche d'abord.

    [{id, name, season, date, offer, parts: [{kind, expected, earliest, latest, confidence}]}] ; une date déjà
    connue (ajoutée dans le fichier de l'utilisateur) a la confiance « known »."""
    found = []
    for sale in sales:
        parts = []
        for kind in KINDS:
            history = {y: row[kind] for y, row in sale["years"].items() if kind in row}
            for year in (today.year, today.year + 1):
                if year in history:
                    if history[year] >= today:
                        parts.append({"kind": kind, "expected": history[year], "earliest": history[year],
                                      "latest": history[year], "confidence": "known"})
                        break
                    continue
                guess = estimate(history, year)
                if guess and guess["latest"] >= today:
                    parts.append({"kind": kind, **{k: guess[k] for k in ("expected", "earliest", "latest", "confidence")}})
                    break
        if not parts:
            continue
        past = [y for y in sale["years"] if sale["years"][y].get("offer")]
        offer = sale["years"][max(past)]["offer"] if past else ""
        found.append({"id": sale["id"], "name": sale["name"], "season": sale["season"], "parts": parts,
                      "date": min(p["expected"] for p in parts), "offer": offer,
                      "offer_year": max(past) if past else None})
    return sorted(found, key=lambda s: (s["date"], s["name"]))


def starting_soon(upcoming_sales: list, today: dt.date, days: int = 3) -> list:
    """[(solde, partie)] dont la date attendue tombe dans les `days` prochains jours."""
    return [(sale, part) for sale in upcoming_sales for part in sale["parts"]
            if 0 <= (part["expected"] - today).days <= days]
