"""Sauvegarde : exporter puis réimporter le garage, les lineups, les suivis et les réglages de calcul."""
import datetime as dt
import json
import math
from copy import deepcopy

from ..state import DEFAULTS

FORMAT = 1
# Ce qui a été saisi ou construit par l'utilisateur, avec le type attendu. Langue, accent et notifications
# restent propres à chaque ordinateur.
SECTIONS = {"owned": list, "lineups": list, "lineup_names": dict, "trackers": list, "grind": dict, "squadron": dict,
            "roster": dict, "lfg": dict, "battlepass": dict}

LINEUP_DEFAULTS = {"id": "", "name": "", "nation": "germany", "group": "ground", "mode": 1,
                   "top": 5.7, "planes": False, "vehicles": []}
TRACKER_DEFAULTS = {"kind": "event", "name": "Event", "target": 100000, "current": 0, "per_battle": 1000,
                    "minutes": 10, "daily_cap": 0, "start": "", "end": ""}


def export(data: dict, version: str, today: dt.date | None = None) -> bytes:
    payload = {"app": "wt-myhangar", "format": FORMAT, "version": version,
               "date": (today or dt.date.today()).isoformat(),
               "data": {key: data[key] for key in SECTIONS if key in data}}
    return json.dumps(payload, ensure_ascii=False, indent=1).encode()


def _number(value) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except (OverflowError, TypeError):
        return False


def _integer(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _text(value) -> bool:
    return isinstance(value, str)


def _strings(value) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def _string_map(value) -> bool:
    return isinstance(value, dict) and all(isinstance(key, str) and isinstance(item, str) for key, item in value.items())


def _number_map(value) -> bool:
    return isinstance(value, dict) and all(isinstance(key, str) and _number(item) for key, item in value.items())


def _invalid(section: str, field: str | None = None) -> None:
    suffix = f".{field}" if field else ""
    raise ValueError(f"invalid section {section}{suffix}")


def _check(value: dict, section: str, checks: dict) -> None:
    for key, check in checks.items():
        if key in value and not check(value[key]):
            _invalid(section, key)


def _merge(default, value, section: str):
    if isinstance(default, dict):
        if not isinstance(value, dict):
            _invalid(section)
        merged = deepcopy(default)
        for key, child in value.items():
            merged[key] = _merge(default[key], child, section) if key in default else child
        return merged
    if isinstance(default, bool):
        valid = isinstance(value, bool)
    elif _number(default):
        valid = _number(value)
    elif isinstance(default, str):
        valid = _text(value)
    elif isinstance(default, list):
        valid = isinstance(value, list)
    else:
        valid = True
    if not valid:
        _invalid(section)
    return value


def _normalize_lineups(value) -> list:
    if not isinstance(value, list):
        _invalid("lineups")
    found = []
    for item in value:
        if not isinstance(item, dict):
            _invalid("lineups")
        row = _merge(LINEUP_DEFAULTS, item, "lineups")
        _check(row, "lineups", {"id": lambda v: _text(v) and bool(v), "name": _text, "nation": _text,
                                "group": _text, "mode": _integer, "top": _number, "planes": lambda v: isinstance(v, bool),
                                "vehicles": _strings})
        if not row["name"]:
            row["name"] = row["id"]
        found.append(row)
    return found


def _normalize_trackers(value) -> list:
    if not isinstance(value, list):
        _invalid("trackers")
    found = []
    for item in value:
        if not isinstance(item, dict):
            _invalid("trackers")
        row = _merge(TRACKER_DEFAULTS, item, "trackers")
        _check(row, "trackers", {"kind": _text, "name": _text, "target": _number, "current": _number,
                                 "per_battle": _number, "minutes": _number, "daily_cap": _number,
                                 "start": _text, "end": _text})
        found.append(row)
    return found


def _normalize_grind(value) -> dict:
    row = _merge(DEFAULTS["grind"], value, "grind")
    _check(row, "grind", {"nation": _text, "branch": _text, "target": _text, "hours_per_day": _number,
                          "premium": lambda v: isinstance(v, bool), "rp_per_battle": _number, "minutes": _number})
    if not _number_map(row["progress"]):
        _invalid("grind", "progress")
    for side in ("a", "b"):
        part = row["compare"].get(side)
        if not isinstance(part, dict):
            _invalid("grind", "compare")
        _check(part, "grind", {"nation": _text, "branch": _text, "target": _text})
    return row


def _normalize_squadron(value) -> dict:
    row = _merge(DEFAULTS["squadron"], value, "squadron")
    _check(row, "squadron", {"weekly": _number})
    if not _number_map(row["progress"]):
        _invalid("squadron", "progress")
    return row


def _normalize_roster(value) -> dict:
    if not isinstance(value, dict):
        _invalid("roster")
    _check(value, "roster", {"nation": _text, "group": _text, "cls": _text, "top": _number,
                             "slots": _integer, "unowned": lambda v: isinstance(v, bool),
                             "planes": lambda v: isinstance(v, bool), "sources": _strings})
    return deepcopy(value)


def _normalize_lfg(value) -> dict:
    if not isinstance(value, dict):
        _invalid("lfg")
    _check(value, "lfg", {"goal": _text, "nation": _text, "branch": _text, "when": _text, "note": _text,
                          "lang": _text, "br": _number, "mode": _integer, "places": _integer,
                          "voice": lambda v: isinstance(v, bool)})
    return deepcopy(value)


def _normalize_battlepass(value) -> dict:
    if not isinstance(value, dict):
        _invalid("battlepass")
    _check(value, "battlepass", {"season": _integer, "level": _integer, "points": _integer, "logins": _integer,
                                 "special": _integer, "target": _integer,
                                 "owned": lambda v: v in ("none", "battle", "improved")})
    return deepcopy(value)


def _normalize_section(key: str, value):
    if key == "battlepass":
        return _normalize_battlepass(value)
    if key == "owned":
        if not _strings(value):
            _invalid(key)
        return list(value)
    if key == "lineup_names":
        if not _string_map(value):
            _invalid(key)
        return deepcopy(value)
    if key == "lineups":
        return _normalize_lineups(value)
    if key == "trackers":
        return _normalize_trackers(value)
    if key == "grind":
        return _normalize_grind(value)
    if key == "squadron":
        return _normalize_squadron(value)
    if key == "roster":
        return _normalize_roster(value)
    return _normalize_lfg(value)


def parse(raw: bytes) -> dict:
    """Sections validées et normalisées d'un fichier de sauvegarde ; ValueError s'il n'en est pas un."""
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise ValueError("not a JSON file") from None
    if not isinstance(payload, dict) or payload.get("app") != "wt-myhangar" or not isinstance(payload.get("data"), dict):
        raise ValueError("not a My Hangar backup")
    if type(payload.get("format")) is not int or not 1 <= payload["format"] <= FORMAT:
        raise ValueError("backup made by a newer version")
    found = {}
    for key in SECTIONS:
        value = payload["data"].get(key)
        if value is not None:
            found[key] = _normalize_section(key, value)
    if not found:
        raise ValueError("empty backup")
    return found
