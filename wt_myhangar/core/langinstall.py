"""Installation, mise à jour et désinstallation d'un mod de langue dans le dossier `lang` du jeu.

Principe : un seul mod à la fois. Chaque installation écrit un manifeste (`myhangar-langmod.json`) dans `lang` avec
les fichiers écrits et leur empreinte ; les fichiers du jeu qu'elle remplace sont copiés dans un dossier de
sauvegarde. La désinstallation supprime ce que le manifeste liste (en mettant à part ce que l'utilisateur a modifié)
puis remet les fichiers d'origine. Aucun chemin d'une archive n'est écrit hors de `lang`."""
import hashlib
import io
import json
import os
import re
import shutil
import tempfile
import time
import zipfile
from pathlib import Path, PurePosixPath

from . import appupdate, gamemods

MANIFEST = "myhangar-langmod.json"
EXTENSIONS = (".csv", ".blk", ".txt")          # fichiers de langue ; le reste de l'archive (README, scripts…) est ignoré
MAX_FILES = 3000
MAX_TOTAL = 400 * 1024 * 1024                  # octets décompressés, pour refuser une archive piégée
MAX_FILE = 200 * 1024 * 1024
HOSTS = ("https://github.com/", "https://api.github.com/", "https://codeload.github.com/")


# --- Mises à jour (API GitHub) ------------------------------------------------------------------------------------

def releases_url(repo: str) -> str:
    if not gamemods.REPO.match(repo):
        raise ValueError("invalid repository")
    return f"https://api.github.com/repos/{repo}/releases?per_page=10"


def pick_release(releases, asset: str = "", prerelease: bool = False):
    """Dernière release publiée (les pré-versions seulement si `prerelease`) : {version, tag, date, url, name, size} ; None si aucune n'est utilisable.

    Le fichier est le premier .zip joint (qui correspond à `asset`, expression régulière, s'il est donné), sinon
    l'archive du tag fournie par GitHub."""
    if not isinstance(releases, list):
        return None
    for release in releases:
        if not isinstance(release, dict) or release.get("draft") or (release.get("prerelease") and not prerelease):
            continue
        tag = str(release.get("tag_name", "")).strip()
        if not tag:
            continue
        found = None
        for item in release.get("assets") or []:
            name = str(item.get("name", "")) if isinstance(item, dict) else ""
            if name.lower().endswith(".zip") and (not asset or re.search(asset, name)):
                found = (str(item.get("browser_download_url", "")), name, int(item.get("size") or 0))
                break
        if not found:
            found = (str(release.get("zipball_url", "")), f"{tag}.zip", 0)
        if not found[0].startswith(HOSTS):
            continue
        return {"version": tag.lstrip("vV"), "tag": tag, "date": str(release.get("published_at", ""))[:10],
                "url": found[0], "name": found[1], "size": found[2]}
    return None


def state_of(manifest, release) -> str:
    """"none" (rien d'installé), "current", "update" ou "other" (un autre mod est installé) pour cette release."""
    if not manifest:
        return "none"
    if not release:
        return "current"
    if manifest.get("key") and release.get("key"):          # WT Live : le fichier a-t-il été remplacé ?
        return "current" if manifest["key"] == release["key"] else "update"
    old, new = str(manifest.get("version", "")), release["version"]
    if old == new:
        return "current"
    if appupdate.parse_version(old) and appupdate.parse_version(new):
        return "update" if appupdate.is_newer(new, old) else "current"
    return "update"


# --- Archive -------------------------------------------------------------------------------------------------------

def _clean(name: str):
    """Chemin relatif sûr (liste de segments) d'un membre d'archive ; ValueError s'il sortirait du dossier."""
    text = name.replace("\\", "/")
    if text.startswith("/") or re.match(r"^[A-Za-z]:", text):
        raise ValueError(f"unsafe path: {name}")
    parts = [p for p in PurePosixPath(text).parts if p not in ("", ".")]
    if ".." in parts:
        raise ValueError(f"unsafe path: {name}")
    return parts


def members(archive: zipfile.ZipFile) -> list:
    """[(info, segments)] des fichiers de l'archive, après contrôle du nombre et de la taille."""
    found, total = [], 0
    for info in archive.infolist():
        if info.is_dir():
            continue
        parts = _clean(info.filename)
        if not parts:
            continue
        if info.file_size > MAX_FILE:
            raise ValueError("file too large")
        total += info.file_size
        found.append((info, parts))
    if len(found) > MAX_FILES or total > MAX_TOTAL:
        raise ValueError("archive too large")
    if len(found) > 1 and len({parts[0] for _i, parts in found}) == 1 and all(len(p) > 1 for _i, p in found):
        found = [(i, p[1:]) for i, p in found]         # dossier racine unique (archive d'un dépôt GitHub)
    return found


def _wanted(parts) -> bool:
    return parts[-1].lower().endswith(EXTENSIONS) and not any(p.startswith(".") for p in parts)


PACKAGE = re.compile(r"^[A-Za-z0-9_+.-]+$")


def package_files(archive: zipfile.ZipFile) -> dict:
    """{nom du paquet: [(info, « Paquet/fichier »)]} : sous-dossiers du dossier `Packages` de l'archive.

    Un paquet est un dossier à copier tel quel dans `lang` ; le localization.blk du mod le référence déjà."""
    files = [(i, p) for i, p in members(archive) if _wanted(p)]
    depth = [k for _i, p in files for k, part in enumerate(p[:-2]) if part.lower() == "packages"]
    if not depth:
        return {}
    found = {}
    for info, parts in files:
        k = next((n for n, part in enumerate(parts[:-2]) if part.lower() == "packages"), None)
        if k is None or k != min(depth) or not PACKAGE.match(parts[k + 1]):
            continue
        found.setdefault(parts[k + 1], []).append((info, "/".join(parts[k + 1:])))
    return found


def label(name: str) -> str:
    """Nom lisible d'un paquet : « Package_Full_Ammo_Names_Mandarin » → « Full Ammo Names Mandarin »."""
    return re.sub(r"^Package_", "", name).replace("_", " ")


def packages(data: bytes) -> list:
    """Noms des paquets proposés par l'archive `data`, triés."""
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        return sorted(package_files(archive), key=str.lower)


def with_requirements(selected, requires: dict) -> set:
    """`selected` plus, de proche en proche, les paquets dont ils dépendent (`requires` : nom → [noms])."""
    result, todo = set(selected), list(selected)
    while todo:
        for need in requires.get(todo.pop(), []):
            if need not in result:
                result.add(need)
                todo.append(need)
    return result


def dependents(name: str, requires: dict) -> set:
    """Paquets qui ont besoin de `name`, directement ou non."""
    result, todo = set(), [name]
    while todo:
        current = todo.pop()
        for other, needs in requires.items():
            if current in needs and other not in result:
                result.add(other)
                todo.append(other)
    return result


def plan(archive: zipfile.ZipFile, folder: str = "", chosen=()) -> list:
    """[(info, chemin relatif dans lang)] : les fichiers de langue du dossier du mod.

    `folder` (sous-dossier de l'archive) est donné par le catalogue ; sinon on prend le dossier le moins profond qui
    contient localization.blk, à défaut le moins profond qui contient des .csv."""
    files = [(i, p) for i, p in members(archive) if _wanted(p)]
    base = _clean(folder) if folder else None
    if base is None:
        for matcher in (lambda n: n.lower() == "localization.blk", lambda n: n.lower().endswith(".csv")):
            hits = [p[:-1] for _i, p in files if matcher(p[-1])]
            if hits:
                base = min(hits, key=lambda d: (len(d), d))
                break
    if base is None:
        raise FileNotFoundError("no language files in the archive")
    wanted = [(i, p[len(base):]) for i, p in files
              if [s.lower() for s in p[:len(base)]] == [s.lower() for s in base]]
    if not wanted:
        raise FileNotFoundError("no language files in the archive")
    result = [(i, "/".join(rel)) for i, rel in sorted(wanted, key=lambda item: item[1])]
    if chosen:
        available = package_files(archive)
        for name in sorted(chosen):
            if name not in available:
                raise ValueError(f"unknown package: {name}")
            result += sorted(available[name], key=lambda item: item[1])
    return result


# --- Fichiers ------------------------------------------------------------------------------------------------------

def sha1(path: Path) -> str:
    digest = hashlib.sha1()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _inside(root: Path, relative: str) -> Path:
    """Chemin de `relative` sous `root`, ValueError s'il en sort (y compris par un lien symbolique)."""
    parts = _clean(relative)
    if not parts:
        raise ValueError("empty path")
    target = root.joinpath(*parts)
    if root.resolve() not in target.resolve().parents:
        raise ValueError(f"unsafe path: {relative}")
    return target


def _write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=".myhangar-", suffix=".tmp")
    try:
        with os.fdopen(handle, "wb") as out:
            out.write(data)
        os.replace(temporary, path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


def _write_manifest(lang: Path, manifest: dict) -> None:
    _write(lang / MANIFEST, json.dumps(manifest, indent=1, sort_keys=True).encode("utf-8"))


def read_manifest(folder: str):
    """Manifeste de l'installation en cours (dict), ou None."""
    try:
        data = json.loads((Path(folder) / "lang" / MANIFEST).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("files"), dict) or not isinstance(data.get("mod"), str):
        return None
    return data


def _prune(root: Path, start: Path) -> None:
    """Supprime les dossiers vides de `start` jusqu'à `root` (exclu)."""
    while start != root and root in start.parents:
        try:
            start.rmdir()
        except OSError:
            return
        start = start.parent


def _undo(folder: str, manifest: dict, backup: Path, root: Path = None) -> dict:
    """Retire les fichiers du manifeste (ceux modifiés depuis vont dans `backup/edited`) et remet les originaux.

    `root` : dossier où ils se trouvent (`<folder>/lang` par défaut)."""
    lang = root or Path(folder) / "lang"
    removed = kept = restored = 0
    for relative, digest in manifest["files"].items():
        try:
            target = _inside(lang, relative)
        except ValueError:
            continue
        if not target.is_file():
            continue
        if sha1(target) != digest:
            edited = backup / "edited" / relative
            edited.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(target), edited)
            kept += 1
        else:
            target.unlink()
            removed += 1
        _prune(lang, target.parent)
    for relative in manifest.get("replaced", []):
        saved = backup / "original" / relative
        try:
            target = _inside(lang, relative)
        except ValueError:
            continue
        if saved.is_file():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(saved, target)
            restored += 1
    return {"removed": removed, "kept": kept, "restored": restored}


def installed(folder: str):
    return read_manifest(folder)


def backup_of(manifest: dict, root: Path) -> Path:
    name = str(manifest.get("backup", ""))
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", name):
        raise ValueError("invalid backup name")
    return root / name


def uninstall(folder: str, backups: Path) -> dict:
    """Désinstalle le mod en place. RuntimeError si le jeu tourne ; FileNotFoundError s'il n'y a rien à retirer.

    Renvoie {removed, kept, restored} : fichiers supprimés, fichiers modifiés mis de côté, originaux remis."""
    if gamemods.game_running():
        raise RuntimeError("game running")
    manifest = read_manifest(folder)
    if not manifest:
        raise FileNotFoundError("nothing installed")
    result = _undo(folder, manifest, backup_of(manifest, backups))
    (Path(folder) / "lang" / MANIFEST).unlink(missing_ok=True)
    return result


def install(folder: str, data: bytes, mod: str, version: str, backups: Path, subfolder: str = "",
            chosen=(), key: str = "") -> dict:
    """Installe l'archive `data` (zip) dans `<folder>/lang` ; remplace d'abord le mod déjà installé.

    RuntimeError si le jeu tourne, FileNotFoundError si `lang` n'existe pas encore ou si l'archive ne contient pas de
    fichiers de langue, ValueError / zipfile.BadZipFile si l'archive est invalide. En cas d'échec en cours de route,
    ce qui a été écrit est retiré et les originaux sont remis. `chosen` : paquets à ajouter (dossiers de `Packages`).
    Renvoie le manifeste."""
    if gamemods.game_running():
        raise RuntimeError("game running")
    lang = Path(folder) / "lang"
    if not lang.is_dir():
        raise FileNotFoundError("lang folder missing")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        files = plan(archive, subfolder, chosen)
        for _info, relative in files:
            _inside(lang, relative)                         # refuse tout avant d'écrire quoi que ce soit
        if read_manifest(folder):
            uninstall(folder, backups)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        name = f"{re.sub(r'[^A-Za-z0-9_.-]', '_', mod)}-{stamp}"
        backup = backups / name
        manifest = {"mod": mod, "version": version, "installed": time.strftime("%Y-%m-%dT%H:%M:%S"),
                    "backup": name, "files": {}, "replaced": [], "packages": sorted(chosen), "key": key}
        try:
            for info, relative in files:
                target = _inside(lang, relative)
                if target.is_file():
                    saved = backup / "original" / relative
                    saved.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(target, saved)
                    manifest["replaced"].append(relative)
                content = archive.read(info)
                _write(target, content)
                manifest["files"][relative] = hashlib.sha1(content).hexdigest()
            _write_manifest(lang, manifest)
        except BaseException:
            _undo(folder, manifest, backup)
            (lang / MANIFEST).unlink(missing_ok=True)
            raise
    return manifest
