"""Véhicules joués et parties disputées, d'après les replays (.wrpl) d'un dossier.

Rien n'est envoyé sur le réseau et aucun pseudo d'un autre joueur n'est conservé.
La lecture du bloc de résultats (BLK binaire) est adaptée de WTACRP
(tools/wrpl_header.py), © 2026 ShioUmiusi, licence MIT : voir
assets/WTACRP-LICENSE.txt.
"""
import json
import struct
from pathlib import Path

from . import net
from .config import CACHE_DIR

MAGIC = 0x1000ACE5
RESULTS_OFFSET = 0x2AC       # position du bloc de résultats, dans l'en-tête
BATTLE_CLASS = 0x3C8         # "test" pour un essai de véhicule
HEADER = 1224
MAX_RESULTS = 8_000_000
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


def _battle(header, results, author, players, me):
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
    }


def read_replay(path: Path):
    """Identité, véhicules et résultat de l'auteur du replay, ou None."""
    with open(path, "rb") as handle:
        header = handle.read(HEADER)
        if len(header) < HEADER or struct.unpack_from("<I", header)[0] != MAGIC:
            return None
        if header[BATTLE_CLASS:BATTLE_CLASS + 5] == b"test\0":
            return None             # un essai ne prouve pas qu'on possède le véhicule
        offset = struct.unpack_from("<I", header, RESULTS_OFFSET)[0]
        if offset < HEADER:
            return None             # partie sans résultats (quittée avant la fin)
        handle.seek(offset)
        results = parse_blk(handle.read(MAX_RESULTS))
    author = str(results.get("authorUserId", ""))
    players = [p for p in results.get("uiScriptsData", {}).get("playersInfo", {}).values() if isinstance(p, dict)]
    for player in players:
        if str(player.get("id")) == author:
            vehicles = sorted({v for v in player.get("crafts", {}).values() if isinstance(v, str)})
            battle = _battle(header, results, author, players, player)
            if battle:
                battle["vehicles"] = vehicles
            return {"uid": author, "name": player.get("name", "?"), "vehicles": vehicles, "battle": battle}
    return None


def scan(folder, progress=lambda done, total: None) -> dict:
    """Parcourt le dossier. Les fichiers déjà lus sont repris du cache."""
    files = sorted(Path(folder).rglob("*.wrpl"))
    cache_path = CACHE_DIR / "replays-5.json"
    try:
        cache = json.loads(cache_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cache = {}
    accounts, read = {}, 0
    for index, path in enumerate(files, 1):
        progress(index, len(files))
        try:
            info = path.stat()
            key = f"{path}|{info.st_size}|{info.st_mtime_ns}"
            if key not in cache:
                cache[key] = read_replay(path)
        except (OSError, ValueError, IndexError, KeyError, TypeError, AttributeError, struct.error):
            continue
        entry = cache[key]
        if not entry:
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
    for account in accounts.values():
        account["battles"] = sorted(account["battles"].values(), key=lambda b: -b["time"])
    net.atomic_write(cache_path, json.dumps(cache).encode())
    return {"files": len(files), "read": read, "accounts": accounts}
