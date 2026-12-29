"""Mods installés par l'application et mises à jour disponibles (accueil et notification)."""
import json

from .. import net
from ..config import ASSETS_DIR, DATA_DIR
from . import gamemods, langinstall, modsource, packs

KINDS = ("lang", "sound", "sights")


def _read(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def installed(game_dir: str) -> list:
    """[(type, mod, manifeste)] des mods installés dont on sait chercher la dernière version."""
    catalogue = {kind: {m["id"]: m for m in gamemods.load_catalogue(
        _read(ASSETS_DIR / "mods.json"), _read(DATA_DIR / "mods.json"), kind)} for kind in KINDS}
    found = []
    folder = gamemods.find_game(game_dir)
    manifest = langinstall.read_manifest(folder) if folder else None
    if manifest and manifest["mod"] in catalogue["lang"]:
        found.append(("lang", catalogue["lang"][manifest["mod"]], manifest))
    for kind in ("sound", "sights"):
        for mod_id, made in packs.read_all(DATA_DIR / "pack-installs" / kind).items():
            if mod_id in catalogue[kind]:
                found.append((kind, catalogue[kind][mod_id], made))
    return [(kind, mod, made) for kind, mod, made in found if modsource.available(mod)]


def updates(mods: list) -> list:
    """Parmi `installed`, ceux qui ont une version plus récente : [(type, mod, version trouvée)].
    Fait des requêtes réseau : à appeler hors du fil d'interface."""
    found = []
    for kind, mod, made in mods:
        try:
            release = modsource.latest(mod)
        except (net.Unavailable, ValueError):
            continue
        if release and langinstall.state_of(made, release) == "update":
            found.append((kind, mod, release))
    return found
