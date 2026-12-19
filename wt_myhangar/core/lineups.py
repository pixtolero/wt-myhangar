"""Résultats par alignement exact : le replay donne tout l'alignement, même s'il ne dit pas le véhicule conduit."""
from . import matchmaking

SHOWN = 3          # nombre de véhicules cités dans le nom automatique d'un alignement


def key_of(vehicles: list) -> str:
    """Identifiant stable d'un alignement : ses véhicules, sans tenir compte de l'ordre des emplacements."""
    return "|".join(sorted(vehicles))


def groups(battles: list) -> dict:
    found = {}
    for battle in battles:
        if battle["vehicles"]:
            found.setdefault(key_of(battle["vehicles"]), []).append(battle)
    return found


def rows(battles: list) -> list:
    """[(clé, résumé)] des alignements les plus joués aux moins joués (à égalité, le plus récent d'abord)."""
    items = [(key, matchmaking.summary(group), max(b["time"] for b in group)) for key, group in groups(battles).items()]
    items.sort(key=lambda item: (-item[1]["battles"], -item[2]))
    return [(key, part) for key, part, _last in items]


def label(data, key: str, names: dict, saved: list) -> str:
    """Nom choisi par l'utilisateur, sinon celui d'un lineup enregistré dans le Roster, sinon les véhicules."""
    if names.get(key):
        return names[key]
    for lineup in saved:
        if key_of(lineup["vehicles"]) == key:
            return lineup["name"]
    ids = key.split("|")
    shown = [data.vehicles[i].name if i in data.vehicles else i for i in ids[:SHOWN]]
    return ", ".join(shown) + (f" +{len(ids) - SHOWN}" if len(ids) > SHOWN else "")


def members(data, key: str) -> str:
    return ", ".join(data.vehicles[i].name if i in data.vehicles else i for i in key.split("|"))
