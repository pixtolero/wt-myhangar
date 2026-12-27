"""Téléchargements avec cache disque : l'application reste utilisable hors ligne."""
import hashlib
import json
import os
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

from .config import CACHE_DIR

HOUR = 3600
DAY = 24 * HOUR
USER_AGENT = "wt-myhangar/0.1"
MAX_DOWNLOAD_BYTES = 128 * 1024 * 1024


class Unavailable(RuntimeError):
    """La ressource n'est ni en ligne ni dans le cache."""


def atomic_write(path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent)
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)
    os.replace(tmp, path)


def read_response(response, max_bytes: int = MAX_DOWNLOAD_BYTES) -> bytes:
    """Lit au maximum `max_bytes` et refuse un corps plus volumineux."""
    data = response.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise OSError(f"response exceeds {max_bytes} bytes")
    return data


def fetch(url: str, max_age: float = DAY, timeout: float = 60) -> bytes:
    path = CACHE_DIR / "http" / hashlib.sha1(url.encode()).hexdigest()
    if path.exists() and time.time() - path.stat().st_mtime < max_age:
        return path.read_bytes()
    try:
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = read_response(response, MAX_DOWNLOAD_BYTES)
    except (urllib.error.URLError, OSError) as error:
        if path.exists():
            return path.read_bytes()
        raise Unavailable(f"{url} : {error}") from error
    atomic_write(path, data)
    return data


_HEADS = {}


def head(url: str, max_age: float = HOUR, timeout: float = 12) -> dict:
    """En-têtes d'une requête HEAD, clés en minuscules (mémorisés en mémoire pour `max_age`) ; Unavailable en cas
    d'échec. Permet de savoir si un fichier a changé sans le télécharger."""
    saved = _HEADS.get(url)
    if saved and time.time() - saved[0] < max_age:
        return saved[1]
    try:
        request = urllib.request.Request(url, method="HEAD", headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            headers = {k.lower(): v for k, v in response.headers.items()}
    except (urllib.error.URLError, OSError) as error:
        raise Unavailable(f"{url} : {error}") from error
    _HEADS[url] = (time.time(), headers)
    return headers


def post_json(url: str, fields: dict, max_age: float = HOUR, timeout: float = 12):
    """Réponse JSON d'un POST « formulaire » (cache d'une heure par défaut). Unavailable si le service ne répond pas
    ou ne renvoie pas du JSON."""
    path = CACHE_DIR / "http" / hashlib.sha1((url + json.dumps(fields, sort_keys=True)).encode()).hexdigest()
    if path.exists() and time.time() - path.stat().st_mtime < max_age:
        try:
            return json.loads(path.read_bytes())
        except ValueError:
            pass
    body = urllib.parse.urlencode(fields).encode()
    try:
        request = urllib.request.Request(url, data=body, headers={
            "User-Agent": USER_AGENT, "Content-Type": "application/x-www-form-urlencoded"})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = read_response(response, 8 * 1024 * 1024)
        result = json.loads(data)
    except (urllib.error.URLError, OSError, ValueError) as error:
        if path.exists():
            try:
                return json.loads(path.read_bytes())
            except ValueError:
                pass
        raise Unavailable(f"{url} : {error}") from error
    atomic_write(path, data)
    return result


def fetch_json(url: str, max_age: float = DAY):
    return json.loads(fetch(url, max_age))
