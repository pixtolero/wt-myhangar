"""Mods de son : réglage `enable_mod` du bloc `sound` de config.blk, sans toucher au reste du fichier.

config.blk est un fichier texte que le jeu réécrit à sa fermeture : on ne modifie que la ligne voulue, on garde
une copie avant chaque changement, et on ne le fait pas pendant que le jeu tourne."""
import os
import re
import shutil
import tempfile
from pathlib import Path

HOME = Path.home()
GAME_FOLDERS = [
    HOME / ".local/share/Steam/steamapps/common/War Thunder",
    HOME / ".steam/steam/steamapps/common/War Thunder",
    HOME / ".var/app/com.valvesoftware.Steam/.local/share/Steam/steamapps/common/War Thunder",
    HOME / "WarThunder",
    HOME / ".local/share/WarThunder",
]
CONFIG = "config.blk"
BACKUP = "config.blk.myhangar.bak"
SOUND = "sound"
MOD_KEY = "enable_mod"
MOD_FOLDER = ("sound", "mod")
_QUOTED = re.compile(r'"[^"]*"')
REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")      # « propriétaire/dépôt » GitHub
_YES, _NO = ("yes", "true", "1"), ("no", "false", "0")


def find_game(saved: str = "") -> str:
    """Dossier du jeu (celui qui contient config.blk) : le choix enregistré, sinon le premier trouvé."""
    for folder in ([Path(saved)] if saved else []) + GAME_FOLDERS:
        if (folder / CONFIG).is_file():
            return str(folder)
    return ""


def _depth_change(line: str) -> int:
    bare = _QUOTED.sub('""', line.split("//")[0])
    return bare.count("{") - bare.count("}")


def _block(lines: list, name: str):
    """(ouverture, fermeture) : indices des lignes du bloc de premier niveau `name{ … }`, ou None s'il n'existe
    pas (un bloc écrit sur une seule ligne n'est pas géré)."""
    opening = re.compile(rf"^\s*{re.escape(name)}\s*\{{")
    level, start = 0, None
    for index, line in enumerate(lines):
        if start is None and level == 0 and opening.match(line):
            start = index
        level += _depth_change(line)
        if start is not None and level <= 0:
            return (start, index) if index > start else None
    return None


def _key_pattern(key: str):
    return re.compile(rf"^(\s*{re.escape(key)}:\s*[a-z]+\s*=\s*)(.*?)(\s*)$", re.IGNORECASE)


def read_value(text: str, block: str, key: str):
    """Valeur (texte, sans guillemets) de `key` dans le bloc de premier niveau `block`, ou None."""
    lines = text.splitlines()
    span = _block(lines, block)
    if not span:
        return None
    pattern = _key_pattern(key)
    for line in lines[span[0] + 1:span[1]]:
        found = pattern.match(line)
        if found:
            return found.group(2).strip().strip('"')
    return None


def enabled(text: str, block: str = SOUND, key: str = MOD_KEY):
    """True ou False selon la valeur booléenne de la clé ; None si elle n'est pas écrite."""
    value = read_value(text, block, key)
    if value is None:
        return None
    return value.lower() in _YES


def _literal(value) -> str:
    """(type BLK, valeur écrite) pour un booléen, un entier, un réel ou un texte."""
    if isinstance(value, bool):
        return "b", "yes" if value else "no"
    if isinstance(value, int):
        return "i", str(value)
    if isinstance(value, float):
        return "r", repr(value)
    return "t", '"' + str(value).replace('"', "") + '"'


def set_value(text: str, block: str, key: str, value) -> str:
    """Texte de config.blk avec `key` fixée à `value` dans `block` : seule cette ligne change (ou est ajoutée)."""
    newline = "\r\n" if "\r\n" in text else "\n"
    lines = text.splitlines()
    kind, written = _literal(value)
    span = _block(lines, block)
    if not span:
        lines += [f"{block}{{", f"  {key}:{kind}={written}", "}"]
        return newline.join(lines) + newline
    pattern = _key_pattern(key)
    for index in range(span[0] + 1, span[1]):
        found = pattern.match(lines[index])
        if found:
            lines[index] = f"{found.group(1)}{written}"
            break
    else:
        indent = next((re.match(r"\s*", l).group() for l in lines[span[0] + 1:span[1]] if l.strip()), "  ")
        lines.insert(span[1], f"{indent}{key}:{kind}={written}")
    return newline.join(lines) + (newline if text.endswith(("\n", "\r\n")) or not text else "")


def game_running() -> bool:
    """Le jeu tourne-t-il ? (Dans un Flatpak, les autres processus ne sont pas visibles : réponse False.)"""
    try:
        for entry in os.scandir("/proc"):
            if not entry.name.isdigit():
                continue
            try:
                with open(f"/proc/{entry.name}/comm", encoding="utf-8") as handle:
                    if handle.read().strip().lower() in ("aces", "warthunder", "war thunder"):
                        return True
            except OSError:
                continue
    except OSError:
        pass
    return False


def writable(folder: str) -> bool:
    path = Path(folder) / CONFIG
    return path.is_file() and os.access(path, os.W_OK) and os.access(path.parent, os.W_OK)


def sights_accounts(config_home=None) -> list:
    """Dossiers `production` des comptes War Thunder de ~/.config/WarThunder/Saves/<compte>/ (Linux), triés."""
    home = Path(config_home) if config_home else Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    saves = home / "WarThunder" / "Saves"
    try:
        return sorted(d / "production" for d in saves.iterdir() if (d / "production").is_dir())
    except OSError:
        return []


def mod_files(folder: str, where=MOD_FOLDER) -> int | None:
    """Nombre de fichiers dans un dossier du jeu (sound/mod par défaut) ; None s'il n'existe pas."""
    path = Path(folder).joinpath(*where)
    if not path.is_dir():
        return None
    return sum(1 for item in path.rglob("*") if item.is_file())


def apply(folder: str, settings: dict, block: str = SOUND) -> None:
    """Écrit `settings` ({clé: valeur}) dans un bloc de config.blk (`sound` par défaut), après une copie de sauvegarde.

    OSError si le fichier n'est pas modifiable ; RuntimeError si le jeu tourne."""
    if game_running():
        raise RuntimeError("game running")
    path = Path(folder) / CONFIG
    text = path.read_text(encoding="utf-8")
    result = text
    for key, value in settings.items():
        result = set_value(result, block, key, value)
    if result == text:
        return
    shutil.copy2(path, path.with_name(BACKUP))
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=".config-", suffix=".tmp")
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="") as out:
            out.write(result)
        shutil.copymode(path, temporary)
        os.replace(temporary, path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


def missing(text: str, settings: dict, block: str = SOUND) -> dict:
    """Réglages de `settings` qui ne sont pas (déjà) écrits avec cette valeur dans le bloc."""
    todo = {}
    for key, value in settings.items():
        current = read_value(text, block, key)
        same = (current is not None and
                ((current.lower() in _YES) == value if isinstance(value, bool) else current.lower() == str(value).lower()))
        if not same:
            todo[key] = value
    return todo


def requires(value) -> dict:
    """Dépendances entre paquets d'un mod : {nom: [noms]} ; ce qui n'a pas la bonne forme est ignoré."""
    if not isinstance(value, dict):
        return {}
    return {str(k): [str(n) for n in v if isinstance(n, str)] for k, v in value.items() if isinstance(v, list)}


def load_catalogue(bundled, personal=None, kind: str = "sound") -> list:
    """Mods de la liste fournie avec l'application, complétés ou remplacés (par `id`) par le fichier de l'utilisateur."""
    found = {}
    for source in (bundled, personal):
        for entry in (source or {}).get(kind, []) if isinstance(source, dict) else []:
            if isinstance(entry, dict) and isinstance(entry.get("id"), str) and isinstance(entry.get("name"), str):
                config = entry.get("config")
                found[entry["id"]] = {
                    "id": entry["id"], "name": entry["name"], "author": str(entry.get("author", "")),
                    "url": str(entry.get("url", "")), "description": str(entry.get("description", "")),
                    "note": str(entry.get("note", "")),
                    "warning": str(entry.get("warning", "")),
                    "github": str(entry["github"]) if isinstance(entry.get("github"), str)
                              and REPO.match(entry["github"]) else "",
                    "download": str(entry["download"]) if isinstance(entry.get("download"), str)
                                and entry["download"].startswith("https://") else "",
                    "prerelease": entry.get("prerelease") is True,
                    "requires": requires(entry.get("requires")),
                    "folder": str(entry.get("folder", "")) if isinstance(entry.get("folder"), str) else "",
                    "asset": str(entry.get("asset", "")) if isinstance(entry.get("asset"), str) else "",
                    "tags": [t.strip().lower() for t in entry.get("tags", []) if isinstance(t, str) and t.strip()]
                            if isinstance(entry.get("tags"), list) else [],
                    "config": {k: v for k, v in config.items() if isinstance(k, str) and isinstance(v, (bool, int, float, str))}
                              if isinstance(config, dict) else {}}
    return list(found.values())
