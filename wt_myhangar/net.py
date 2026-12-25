"""Téléchargements avec cache disque : l'application reste utilisable hors ligne."""
import hashlib
import json
import os
import tempfile
import time
import urllib.error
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


def fetch_json(url: str, max_age: float = DAY):
    return json.loads(fetch(url, max_age))
