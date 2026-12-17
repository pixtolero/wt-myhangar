"""Ce qui mérite une alerte : actualités jamais vues, changement de la prochaine mise à jour estimée."""
import datetime as dt

KEEP = 400


def unseen(items: list, seen) -> list:
    """Actualités dont l'identifiant n'est pas dans `seen`, plus récentes d'abord."""
    known = set(seen or ())
    return [item for item in items if item["id"] not in known]


def remember(items: list, seen) -> list:
    """Nouvelle liste d'identifiants vus (les plus récents d'abord, bornée)."""
    ids = [item["id"] for item in items]
    ids += [i for i in (seen or ()) if i not in set(ids)]
    return sorted(ids, reverse=True)[:KEEP]


def estimate_key(estimates: list) -> str:
    """Résumé de la prochaine mise à jour estimée, ex. « 2.63|2026-12-16 » ; vide sans estimation."""
    if not estimates:
        return ""
    first = estimates[0]
    return f"{first['version']}|{first['expected'].isoformat()}"


def estimate_change(old: str, new: str):
    """(version, date) si l'estimation a changé depuis un état déjà connu, sinon None."""
    if not old or not new or old == new:
        return None
    version, day = new.split("|")
    return version, dt.date.fromisoformat(day)
