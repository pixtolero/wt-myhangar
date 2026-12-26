"""Véhicules joués et parties disputées, d'après les replays (.wrpl) d'un dossier.

Rien n'est envoyé sur le réseau. Les identifiants et pseudonymes des coéquipiers ne sont conservés
localement que si l'option correspondante est activée.
La lecture du bloc de résultats (BLK binaire) est adaptée de WTACRP
(tools/wrpl_header.py), © 2026 ShioUmiusi, licence MIT : voir
assets/WTACRP-LICENSE.txt.
"""
import json
import struct
import threading
from pathlib import Path

from . import net
from .config import CACHE_DIR

MAGIC = 0x1000ACE5
RESULTS_OFFSET = 0x2AC       # position du bloc de résultats, dans l'en-tête
BATTLE_CLASS = 0x3C8         # "test" pour un essai de véhicule
HEADER = 1224
MAX_RESULTS = 8_000_000
CACHE_VERSION = 10
DIFFICULTY = 0x2B0           # quartet bas : 0 arcade, 5 réaliste, 10 simulateur
SESSION = 0x2DC              # identifiant de la partie (64 bits)
LEVEL = 0x08                # chemin de la carte : "levels/avg_<carte>.bin"
START_TIME = 0x38C           # début de la partie, secondes Unix
MODES = {0: 0, 5: 1, 10: 2}

HOME = Path.home()
CANDIDATES = [
    HOME / ".local/share/Steam/steamapps/common/War Thunder/Replays",
    HOME / ".steam/steam/steamapps/common/War Thunder/Replays",
    HOME / ".var/app/com.valvesoftware.Steam/.local/share/Steam/steamapps/common/War Thunder/Replays",
    HOME / "WarThunder/Replays",
    HOME / ".local/share/WarThunder/Replays",
]


def guess_folder() -> str:
    return next((str(p) for p in CANDIDATES if p.is_dir()), "")


def _uleb(buf, p):
    value = shift = 0
    while True:
        byte = buf[p]
        p += 1
        value |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return value, p
        shift += 7
        if shift > 35:
            raise ValueError("integer too long")


def parse_blk(raw: bytes) -> dict:
    """BLK binaire « FAT » -> dictionnaire (seuls les textes et les entiers sont décodés)."""
    if not raw or raw[0] != 0x01:
        raise ValueError("unknown block format")
    buf = raw[1:]
    names_count, p = _uleb(buf, 0)
    names_size, p = _uleb(buf, p)
    if names_count > names_size or names_size > len(buf):
        raise ValueError("inconsistent name table")
    names = [n.decode("utf-8", "replace") for n in buf[p:p + names_size].split(b"\0")[:names_count]]
    p += names_size
    blocks_count, p = _uleb(buf, p)
    params_count, p = _uleb(buf, p)
    data_size, p = _uleb(buf, p)
    data = buf[p:p + data_size]
    p += data_size
    if blocks_count > len(buf) or p + params_count * 8 > len(buf):
        raise ValueError("truncated block")

    params = []
    for _ in range(params_count):
        head, value = struct.unpack_from("<II", buf, p)
        p += 8
        name_id, kind = head & 0xFFFFFF, head >> 24
        if kind == 0x01:          # texte
            start = value & 0x7FFFFFFF
            value = data[start:data.find(b"\0", start)].decode("utf-8", "replace")
        elif kind == 0x0C:        # entier 64 bits
            value = struct.unpack_from("<q", data, value)[0]
        elif kind == 0x09:
            value = bool(value)
        params.append((names[name_id], value))

    blocks, first_param = [], 0
    for _ in range(blocks_count):
        name_id, p = _uleb(buf, p)
        count, p = _uleb(buf, p)
        children, p = _uleb(buf, p)
        first_child = 0
        if children:
            first_child, p = _uleb(buf, p)
        blocks.append((names[name_id - 1] if name_id else "", first_param, count, first_child, children))
        first_param += count

    def build(index, depth):
        _, start, count, first_child, children = blocks[index]
        out = dict(params[start:start + count])
        if depth < 16:
            for child in range(first_child, first_child + children):
                if child <= index:
                    raise ValueError("cyclic tree")
                name, value = blocks[child][0], build(child, depth + 1)
                if name not in out:
                    out[name] = value
                elif isinstance(out[name], list):
                    out[name].append(value)
                else:
                    out[name] = [out[name], value]
        return out

    return build(0, 0)


def map_of(header: bytes) -> str:
    """Identifiant de la carte, sans préfixe de mode ("avg_", "avn_"…) ni extension."""
    raw = header[LEVEL:LEVEL + 120].split(b"\0")[0].decode("ascii", "ignore")
    name = raw.rsplit("/", 1)[-1].removesuffix(".bin")
    return name[4:] if name[:4] in ("avg_", "avn_", "avh_", "avl_") else name


def kind_of(header: bytes) -> str:
    """Type de partie : "domination", "conquest", "battle" ou "other" (champ texte à 0x3C8)."""
    raw = header[BATTLE_CLASS:BATTLE_CLASS + 40].split(b"\0")[0].decode("ascii", "ignore").lower()
    for name, marker in (("conquest", "conq"), ("domination", "dom"), ("battle", "bttl"), ("battle", "battle")):
        if marker in raw:
            return name
    return "other"


def _number(value) -> int:
    return value if isinstance(value, int) else 0


def _listed(value) -> list:
    """Un bloc répété devient une liste, un bloc unique reste un dictionnaire."""
    return value if isinstance(value, list) else [value]


def _average(values: list):
    return round(sum(values) / len(values), 2) if values else None


def _lineup(player: dict) -> list:
    return sorted({v for v in player.get("crafts", {}).values() if isinstance(v, str)})


def _standing(results, author, players, me, include_squadmates: bool = False) -> dict:
    """Place dans la partie, escouade, force des équipes et détail des kills et objectifs."""
    team = me.get("team")
    everyone = [p for p in _listed(results.get("player")) if isinstance(p, dict) and p.get("team") in (1, 2)]
    mine = next((p for p in everyone if str(p.get("userId")) == author), {})
    score = _number(mine.get("score"))
    mates = [p for p in everyone if p.get("team") == mine.get("team")]
    team_score = sum(_number(p.get("score")) for p in mates)
    squad_id = mine.get("squadId")
    squad = [p for p in mates if squad_id and p.get("squadId") == squad_id and str(p.get("userId")) != author]
    allies = [q.get("mrank") for q in players if q.get("team") == team and isinstance(q.get("mrank"), int)]
    enemies = [q.get("mrank") for q in players if q.get("team") not in (team, 0) and isinstance(q.get("mrank"), int)]
    mine_rank = me.get("mrank") if isinstance(me.get("mrank"), int) else None
    others = [q["mrank"] for q in players if str(q.get("id")) != author and isinstance(q.get("mrank"), int)]
    place = lambda group: 1 + sum(_number(p.get("score")) > score for p in group)
    return {
        "players": len(everyone), "place": place(everyone) if mine else 0, "team_place": place(mates) if mine else 0,
        "team_players": len(mates), "share": round(100 * score / team_score, 1) if team_score > 0 else 0.0,
        "squad": 1 + len(squad) if squad_id and squad else 1,
        "mates": [[str(p.get("userId")), str(p.get("name", ""))] for p in squad] if include_squadmates else [],
        # Alignements des autres joueurs (véhicules seulement : ni pseudo ni identifiant).
        "enemies": [_lineup(q) for q in players if q.get("team") not in (team, 0)],
        "allies": [_lineup(q) for q in players if q.get("team") == team and str(q.get("id")) != author],
        # Joueurs dont le BR est plus haut que le tien, parmi ceux dont le rang est connu.
        "above": sum(rank > mine_rank for rank in others) if mine_rank is not None else 0,
        "known": len(others) if mine_rank is not None else 0,
        "ally_rank": _average(allies), "ally_n": len(allies),
        "enemy_rank": _average(enemies), "enemy_n": len(enemies),
        "air": _number(mine.get("kills")), "ground": _number(mine.get("groundKills")),
        "naval": _number(mine.get("navalKills")),
        "bots": sum(_number(mine.get(k)) for k in ("aiKills", "aiGroundKills", "aiNavalKills")),
        "team_kills": _number(mine.get("teamKills")), "captures": _number(mine.get("captureZone")),
        "zone_damage": _number(mine.get("damageZone")), "award_damage": _number(mine.get("awardDamage")),
        "evades": _number(mine.get("missileEvades")), "intercepts": _number(mine.get("shellIntgerceptions")),
    }


def _battle(header, results, author, players, me, include_squadmates: bool = False):
    """Résultat d'une partie, ou None si le BR de matchmaking n'est pas indiqué."""
    ranks = [p.get("mrank") for p in players if isinstance(p.get("mrank"), int)]
    if not isinstance(me.get("mrank"), int) or len(ranks) < 2:
        return None
    stats = next((p for p in _listed(results.get("player")) if isinstance(p, dict) and str(p.get("userId")) == author), {})
    return {
        "session": str(struct.unpack_from("<Q", header, SESSION)[0]),
        "time": struct.unpack_from("<I", header, START_TIME)[0],
        "mode": MODES.get(header[DIFFICULTY] & 0x0F),
        "map": map_of(header),
        "kind": kind_of(header),
        "nation": str(me.get("country", "")).removeprefix("country_"),
        "mine": me["mrank"],          # rang économique : 12 pour un BR 5.0
        "top": max(ranks),
        "status": results.get("status", ""),
        "kills": sum(_number(stats.get(k)) for k in ("kills", "groundKills", "navalKills")),
        "deaths": _number(stats.get("deaths")),
        "assists": _number(stats.get("assists")),
        "score": _number(stats.get("score")),
        **_standing(results, author, players, me, include_squadmates),
    }


SKIPS = ("unfinished", "test", "invalid", "unreadable")     # motifs pour lesquels un fichier n'est pas retenu
BATTLE_FIELDS = {"session", "time", "mode", "map", "kind", "nation", "mine", "top", "status", "kills", "deaths",
                 "assists", "score", "players", "place", "team_place", "team_players", "share", "squad", "mates",
                 "enemies", "allies", "above", "known", "ally_rank", "ally_n", "enemy_rank", "enemy_n", "air",
                 "ground", "naval", "bots", "team_kills", "captures", "zone_damage", "award_damage", "evades",
                 "intercepts", "vehicles"}


def inspect(path: Path, include_squadmates: bool = False):
    """(entrée, motif) : l'entrée de `read_replay`, ou None et la raison pour laquelle le fichier est écarté.

    Motifs : « invalid » (pas un replay), « test » (essai d'un véhicule), « unfinished » (aucun résultat : partie
    quittée avant la fin, ou replay encore en cours d'écriture), « unreadable » (résultats introuvables).
    """
    with open(path, "rb") as handle:
        header = handle.read(HEADER)
        if len(header) < HEADER or struct.unpack_from("<I", header)[0] != MAGIC:
            return None, "invalid"
        if header[BATTLE_CLASS:BATTLE_CLASS + 5] == b"test\0":
            return None, "test"         # un essai ne prouve pas qu'on possède le véhicule
        offset = struct.unpack_from("<I", header, RESULTS_OFFSET)[0]
        if offset < HEADER:
            return None, "unfinished"   # partie sans résultats (quittée avant la fin)
        handle.seek(offset)
        results = parse_blk(handle.read(MAX_RESULTS))
    author = str(results.get("authorUserId", ""))
    players = [p for p in results.get("uiScriptsData", {}).get("playersInfo", {}).values() if isinstance(p, dict)]
    for player in players:
        if str(player.get("id")) == author:
            vehicles = sorted({v for v in player.get("crafts", {}).values() if isinstance(v, str)})
            battle = _battle(header, results, author, players, player, include_squadmates)
            if battle:
                battle["vehicles"] = vehicles
            return {"uid": author, "name": str(player.get("name") or "?"), "vehicles": vehicles, "battle": battle}, ""
    return None, "unreadable"


def read_replay(path: Path, include_squadmates: bool = False):
    """Identité, véhicules et résultat de l'auteur du replay, ou None."""
    return inspect(path, include_squadmates)[0]


def fingerprint(folder) -> tuple:
    """(nombre de replays, date du plus récent) : un coup d'œil qui évite de relire un dossier inchangé."""
    count, newest = 0, 0
    for path in Path(folder).rglob("*.wrpl"):
        try:
            newest = max(newest, path.stat().st_mtime_ns)
        except OSError:
            continue
        count += 1
    return count, newest


_PRIVACY_GENERATION = 0
_SCAN_LOCK = threading.Lock()
_CACHE_LOCK = threading.Lock()


def _cache_path(include_squadmates: bool) -> Path:
    suffix = "-squadmates" if include_squadmates else ""
    return CACHE_DIR / f"replays-{CACHE_VERSION}{suffix}.json"


def _read_cache(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return {}
    return value if isinstance(value, dict) else {}


def _valid_entry(entry) -> bool:
    if not isinstance(entry, dict):
        return False
    if "skip" in entry:
        return "uid" not in entry and isinstance(entry["skip"], str) and entry["skip"] in SKIPS
    if not all(key in entry for key in ("uid", "name", "vehicles", "battle")):
        return False
    if not isinstance(entry["uid"], str) or not isinstance(entry["name"], str):
        return False
    if not isinstance(entry["vehicles"], list) or not all(isinstance(v, str) for v in entry["vehicles"]):
        return False
    battle = entry["battle"]
    if battle is None:
        return True
    return (isinstance(battle, dict) and BATTLE_FIELDS <= battle.keys()
            and isinstance(battle.get("session"), str) and isinstance(battle.get("time"), (int, float))
            and isinstance(battle.get("mates"), list))


def _strip_squadmates(value):
    if isinstance(value, dict):
        return {key: ([] if key == "mates" else _strip_squadmates(child)) for key, child in value.items()}
    if isinstance(value, list):
        return [_strip_squadmates(child) for child in value]
    return value


def remove_stale_caches() -> None:
    """Supprime les caches d'analyse des versions précédentes : ils ne sont plus lus, mais peuvent encore contenir
    des identités de coéquipiers enregistrées avant que cette option existe."""
    keep = {_cache_path(False).name, _cache_path(True).name}
    with _CACHE_LOCK:
        try:
            paths = list(CACHE_DIR.glob("replays-*.json"))
        except OSError:
            return
        for path in paths:
            if path.name not in keep:
                try:
                    path.unlink()
                except OSError:
                    continue


def purge_squadmates() -> None:
    """Supprime les identités des coéquipiers des caches et invalide les scans en cours."""
    global _PRIVACY_GENERATION
    with _CACHE_LOCK:
        _PRIVACY_GENERATION += 1
        private_path = _cache_path(False)
        try:
            paths = list(CACHE_DIR.glob("replays-*.json"))
        except OSError:
            return
        for path in paths:
            try:
                if path != private_path:
                    path.unlink()
                    continue
                try:
                    value = json.loads(path.read_text(encoding="utf-8"))
                    if not isinstance(value, dict):
                        raise ValueError("invalid replay cache")
                except (OSError, ValueError, TypeError):
                    path.unlink()
                    continue
                cleaned = _strip_squadmates(value)
                if cleaned != value:
                    net.atomic_write(path, json.dumps(cleaned).encode())
            except OSError:
                continue


def scan(folder, progress=lambda done, total: None, include_squadmates: bool = False) -> dict:
    """Parcourt le dossier avec un cache privé ou explicitement identifiable."""
    with _SCAN_LOCK:
        return _scan(folder, progress, include_squadmates)


def _scan(folder, progress, include_squadmates: bool) -> dict:
    """Parcourt le dossier et fusionne les entrées valides avec le cache du mode choisi.

    Renvoie aussi le bilan : `skipped` (nombre de fichiers écartés par motif, voir SKIPS) et `problems`
    (noms des fichiers illisibles, 20 au plus).
    """
    folder_path = Path(folder).resolve()
    files = sorted(folder_path.rglob("*.wrpl"))
    cache_path = _cache_path(include_squadmates)
    cache = _read_cache(cache_path)
    if not include_squadmates:
        cache = _strip_squadmates(cache)
    privacy_generation = _PRIVACY_GENERATION
    accounts, read, skipped, problems = {}, 0, {reason: 0 for reason in SKIPS}, []
    current_keys = set()
    for index, path in enumerate(files, 1):
        progress(index, len(files))
        key = None
        try:
            info = path.stat()
            key = f"{path}|{info.st_size}|{info.st_mtime_ns}"
            current_keys.add(key)
            if not _valid_entry(cache.get(key)):
                entry, reason = inspect(path, include_squadmates)
                if entry is not None and not _valid_entry(entry):
                    raise ValueError("invalid replay entry")
                cache[key] = entry or {"skip": reason}
        except (OSError, ValueError, IndexError, KeyError, TypeError, AttributeError, struct.error):
            if key is not None:
                cache.pop(key, None)
            skipped["unreadable"] += 1          # non mis en cache : on réessaie au prochain passage
            if len(problems) < 20:
                problems.append(path.name)
            continue
        entry = cache[key]
        if "uid" not in entry:
            reason = entry["skip"]
            skipped[reason] += 1
            if reason == "unreadable" and len(problems) < 20:
                problems.append(path.name)
            continue
        account = accounts.setdefault(entry["uid"], {"name": entry["name"], "replays": 0, "vehicles": {},
                                                     "battles": {}})
        account["replays"] += 1
        read += 1
        for vehicle in entry["vehicles"]:
            account["vehicles"][vehicle] = account["vehicles"].get(vehicle, 0) + 1
        battle = entry["battle"]
        if battle:                       # une partie enregistrée deux fois ne compte qu'une
            account["battles"][battle["session"]] = battle
    for key in list(cache):
        if key in current_keys:
            continue
        try:
            cached_folder = Path(key.rsplit("|", 2)[0]).resolve()
            cached_folder.relative_to(folder_path)
        except (ValueError, IndexError, OSError):
            continue
        del cache[key]
    for account in accounts.values():
        account["battles"] = sorted(account["battles"].values(), key=lambda b: -b["time"])
    with _CACHE_LOCK:
        if privacy_generation == _PRIVACY_GENERATION:
            net.atomic_write(cache_path, json.dumps(cache).encode())
    return {"files": len(files), "read": read, "skipped": skipped, "problems": problems, "accounts": accounts}
