"""Détection, d'après les actualités, des mises à jour sorties et du premier devblog de la suivante.

Rien n'est écrit sur disque : le résultat est recalculé à partir des actualités conservées, et
les dates du fichier d'historique (updates.json) restent prioritaires. Les titres de warthunder.com
ne suivent pas de format fixe ; la détection est donc volontairement prudente (elle préfère
ne rien trouver que se tromper) et s'appuie sur le nom de la mise à jour, cité dans les devblogs.
"""
import datetime as dt
import re

MIN_DAYS = 10         # un premier devblog ne paraît jamais moins de 10 jours après la sortie précédente
GENERIC = {"new", "major", "next", "latest", "big", "upcoming", "this", "mid", "minor", "big", "the", "a"}
NAME = re.compile(
    r"[\"“‘«]([^\"”’»]{2,40})[\"”’»]\s+[Uu]pdate"                      # "Spectre 35" update
    r"|[Uu]pdate\s+[\"“‘«]([^\"”’»]{2,40})[\"”’»]"                      # Update "Spectre 35"
    r"|\b(?:in|of|for|with|from|to)\s+the\s+((?:[A-Z0-9][\w'’-]*\s+){0,3}[A-Z0-9][\w'’-]*)\s+[Uu]pdate\b")
RELEASED = re.compile(r"\b(?:is|are|now|has been)\s+(?:out|live|available|released)\b|\breleased\b|\bhas arrived\b"
                      r"|\bis here\b|\bhas landed\b", re.I)


def parse(text):
    try:
        return dt.date.fromisoformat((text or "")[:10])
    except ValueError:
        return None


def version_key(version: str):
    return [int(part) for part in version.split(".")]


def next_version(version: str) -> str:
    major, minor = version_key(version)
    return f"{major}.{minor + 2}"


def update_name(title: str) -> str:
    """Nom de la mise à jour cité dans un titre (« … in the Spectre 35 Update! »), ou vide."""
    found = NAME.search(title or "")
    name = next((g for g in found.groups() if g), "").strip() if found else ""
    words = name.lower().split()
    return "" if not words or words[0] in GENERIC else name


def _items(news, start, today):
    return sorted((i for i in news if (parse(i.get("date")) or today) >= start and (parse(i.get("date")) or today) <= today),
                  key=lambda i: i["id"])


def apply(releases: list, news: list, today: dt.date):
    """(historique complété, évènements détectés) ; un évènement : {version, kind, date, name}."""
    rows = {r["version"]: dict(r) for r in releases}
    odd = sorted((v for v in rows if version_key(v)[1] % 2 == 1), key=version_key)
    done = [v for v in odd if rows[v].get("release") and parse(rows[v]["release"]) <= today]
    if not done:
        return releases, []
    events = []
    last = done[-1]
    for _ in range(3):                      # une sortie détectée peut laisser voir le devblog de la suivante
        since = parse(rows[last]["release"])
        version = next_version(last)
        row = rows.setdefault(version, {"version": version, "name": "", "release": None,
                                        "devblog": None, "announcement": None})
        if row.get("release"):
            last = version
            continue
        candidates = _items(news, since + dt.timedelta(days=MIN_DAYS), today)
        if not row.get("devblog"):
            for item in candidates:
                name = update_name(item.get("title", ""))
                if name and (not row.get("name") or name.lower() == row["name"].lower()):
                    row["name"] = row.get("name") or name
                    row["devblog"] = item["date"]
                    events.append({"version": version, "kind": "devblog", "date": item["date"], "name": row["name"]})
                    break
        released = None
        if row.get("name") and row.get("devblog"):
            name = row["name"].lower()
            for item in _items(news, parse(row["devblog"]), today):
                title = item.get("title", "")
                if (name in title.lower() and RELEASED.search(title)) or (
                        item.get("tag") in ("update", "changelog") and re.search(rf"\b{re.escape(version)}\.\d", title)):
                    released = item["date"]
                    break
        if not released:
            break
        row["release"] = released
        events.append({"version": version, "kind": "release", "date": released, "name": row["name"]})
        last = version
    if not events:
        return releases, []
    merged = sorted(rows.values(), key=lambda r: version_key(r["version"]))
    return merged, events
