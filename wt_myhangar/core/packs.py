"""Installation de plusieurs packs de fichiers à la fois dans un même dossier du jeu (sound/mod : les fichiers y sont à
plat). Contrairement aux mods de langue, chaque pack a son manifeste, rangé dans `store` (dossier de données de
l'application, pas dans le jeu), ce qui permet de refuser une installation qui écraserait les fichiers d'un autre
pack et de désinstaller chaque pack séparément.

Les contrôles de chemins, la sauvegarde des fichiers remplacés et l'annulation en cas d'échec sont ceux de
`langinstall`."""
import hashlib
import io
import json
import re
import shutil
import time
import zipfile
from pathlib import Path

from . import gamemods, langinstall
from .langinstall import _inside, _undo, _write, members


class Conflict(ValueError):
    """L'archive écraserait des fichiers d'un autre pack installé : `files` = {fichier: identifiant du pack}."""

    def __init__(self, files: dict):
        super().__init__(", ".join(sorted(set(files.values()))))
        self.files = files


def _store_path(store: Path, mod: str) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", mod):
        raise ValueError("invalid mod id")
    return store / f"{mod}.json"


def read(store: Path, mod: str):
    """Manifeste du pack `mod` (dict), ou None."""
    try:
        data = json.loads(_store_path(store, mod).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("files"), dict) or data.get("mod") != mod:
        return None
    return data


def read_all(store: Path) -> dict:
    """{identifiant: manifeste} de tous les packs installés."""
    found = {}
    for path in sorted(Path(store).glob("*.json")):
        manifest = read(store, path.stem)
        if manifest:
            found[path.stem] = manifest
    return found


def sights_plan(files) -> list:
    """Chemins de viseurs (.blk) dans UserSights : [(info, « dossier/fichier.blk »)].

    Un dossier `UserSights` de l'archive est pris comme racine. Sinon, les fichiers de l'archive gardent leur arbre
    (dossiers de véhicules, `all_tanks`) ; des .blk en vrac (tous dans un même dossier) vont dans `all_tanks`, sauf
    si ce dossier porte déjà un nom de véhicule ou `all_tanks`."""
    low = [[s.lower() for s in p] for _i, p in files]
    deep = [k for parts in low for k, s in enumerate(parts[:-1]) if s == "usersights"]
    if deep:
        cut = min(deep) + 1
        picked = [(i, p[cut:]) for (i, p), parts in zip(files, low) if len(parts) > cut and parts[cut - 1] == "usersights"]
    else:
        folders = {tuple(p[:-1]) for _i, p in files}
        if len(folders) == 1:
            only = next(iter(folders))
            keep = bool(only) and (only[-1].lower() == "all_tanks" or re.fullmatch(r"[a-z0-9]+(?:_[a-z0-9]+)+", only[-1]))
            picked = [(i, p[len(only) - 1:] if keep else p[len(only):]) for i, p in files]
        else:
            picked = list(files)
    result = [(i, "/".join(["all_tanks", *rel]) if len(rel) == 1 else "/".join(rel)) for i, rel in picked]
    if not result:
        raise FileNotFoundError("no sights in the archive")
    return sorted(result, key=lambda item: item[1])


def plan(archive: zipfile.ZipFile, exts, folder: str = "", layout: str = "") -> list:
    """[(info, nom du fichier)] : les fichiers `exts` du dossier du pack.

    Le dossier est `folder` (donné par le catalogue) ou le seul dossier le moins profond qui contient de tels
    fichiers ; s'il y en a plusieurs au même niveau, l'archive est ambiguë (ValueError) plutôt que de deviner."""
    files = [(i, p) for i, p in members(archive)
             if p[-1].lower().endswith(tuple(exts)) and not any(s.startswith(".") for s in p)]
    if not files:
        raise FileNotFoundError("no files for this mod in the archive")
    if layout == "sights" and not folder:
        return sights_plan(files)
    if folder:
        base = langinstall._clean(folder)
        chosen = [(i, p[len(base):]) for i, p in files
                  if [s.lower() for s in p[:len(base)]] == [s.lower() for s in base]]
    else:
        shallow = min(len(p) for _i, p in files)
        folders = {tuple(p[:-1]) for _i, p in files if len(p) == shallow}
        if len(folders) > 1:
            raise ValueError("ambiguous archive: " + ", ".join("/".join(f) or "." for f in sorted(folders)))
        base = next(iter(folders))
        chosen = [(i, p[len(base):]) for i, p in files if tuple(p[:len(base)]) == base]
    if not chosen:
        raise FileNotFoundError("no files for this mod in the archive")
    return [(i, "/".join(rel)) for i, rel in sorted(chosen, key=lambda item: item[1])]


def uninstall(target: Path, mod: str, backups: Path, store: Path) -> dict:
    """Retire le pack `mod` de `target` et remet les fichiers qu'il avait remplacés ; {removed, kept, restored}.

    RuntimeError si le jeu tourne, FileNotFoundError si le pack n'est pas installé."""
    if gamemods.game_running():
        raise RuntimeError("game running")
    manifest = read(store, mod)
    if not manifest:
        raise FileNotFoundError("not installed")
    result = _undo("", manifest, langinstall.backup_of(manifest, backups), Path(target))
    _store_path(store, mod).unlink(missing_ok=True)
    return result


def install(target: Path, data: bytes, mod: str, version: str, backups: Path, store: Path, exts,
            folder: str = "", key: str = "", layout: str = "") -> dict:
    """Installe l'archive `data` (zip) dans `target` ; remplace d'abord une version du même pack déjà installée.

    RuntimeError si le jeu tourne ; Conflict si un autre pack installé fournit déjà un des fichiers ;
    FileNotFoundError / ValueError / zipfile.BadZipFile si l'archive n'a pas la forme attendue. Si l'écriture échoue,
    tout est annulé. Renvoie le manifeste."""
    if gamemods.game_running():
        raise RuntimeError("game running")
    target = Path(target)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        files = plan(archive, exts, folder, layout)
        for _info, relative in files:
            _inside(target, relative)                           # tout est refusé avant d'écrire quoi que ce soit
        others = {m: x for m, x in read_all(store).items() if m != mod}
        owners = {name: m for m, x in others.items() for name in x["files"]}
        clash = {relative: owners[relative] for _i, relative in files if relative in owners}
        if clash:
            raise Conflict(clash)
        if read(store, mod):
            uninstall(target, mod, backups, store)
        target.mkdir(parents=True, exist_ok=True)
        name = f"{re.sub(r'[^A-Za-z0-9_.-]', '_', mod)}-{time.strftime('%Y%m%d-%H%M%S')}"
        backup = backups / name
        manifest = {"mod": mod, "version": version, "key": key, "installed": time.strftime("%Y-%m-%dT%H:%M:%S"),
                    "backup": name, "files": {}, "replaced": []}
        try:
            for info, relative in files:
                path = _inside(target, relative)
                if path.is_file():
                    saved = backup / "original" / relative
                    saved.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(path, saved)
                    manifest["replaced"].append(relative)
                content = archive.read(info)
                _write(path, content)
                manifest["files"][relative] = hashlib.sha1(content).hexdigest()
            _write(_store_path(store, mod), json.dumps(manifest, indent=1, sort_keys=True).encode("utf-8"))
        except BaseException:
            _undo("", manifest, backup, target)
            _store_path(store, mod).unlink(missing_ok=True)
            raise
    return manifest
