"""Sauvegarde : exporter puis réimporter le garage, les lineups, les suivis et les réglages de calcul."""
import datetime as dt
import json

FORMAT = 1
# Ce qui a été saisi ou construit par l'utilisateur, avec le type attendu. Langue, accent et notifications
# restent propres à chaque ordinateur.
SECTIONS = {"owned": list, "lineups": list, "lineup_names": dict, "trackers": list, "grind": dict, "squadron": dict,
            "roster": dict, "lfg": dict}


def export(data: dict, version: str, today: dt.date | None = None) -> bytes:
    payload = {"app": "wt-myhangar", "format": FORMAT, "version": version,
               "date": (today or dt.date.today()).isoformat(),
               "data": {key: data[key] for key in SECTIONS if key in data}}
    return json.dumps(payload, ensure_ascii=False, indent=1).encode()


def parse(raw: bytes) -> dict:
    """Sections valides d'un fichier de sauvegarde ; ValueError s'il n'en est pas un."""
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise ValueError("not a JSON file") from None
    if not isinstance(payload, dict) or payload.get("app") != "wt-myhangar" or not isinstance(payload.get("data"), dict):
        raise ValueError("not a My Hangar backup")
    if not isinstance(payload.get("format"), int) or payload["format"] > FORMAT:
        raise ValueError("backup made by a newer version")
    found = {}
    for key, kind in SECTIONS.items():
        value = payload["data"].get(key)
        if value is None:
            continue
        if not isinstance(value, kind):
            raise ValueError(f"invalid section {key}")
        found[key] = value
    if not found:
        raise ValueError("empty backup")
    if not all(isinstance(i, str) for i in found.get("owned", [])):
        raise ValueError("invalid section owned")
    return found
