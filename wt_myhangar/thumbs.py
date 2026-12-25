"""Vignettes des véhicules (War Thunder Vehicles API), mises en cache sur disque."""
import itertools
import queue
import threading
import time
import urllib.error
import urllib.request

from . import net
from .config import CACHE_DIR, THUMBS

INTERVAL = 0.22            # l'API ralentit au-delà de 300 images par minute
RETRY_OFFLINE = 60
MISSING_TTL = 7 * net.DAY
MAX_THUMB_BYTES = 10 * 1024 * 1024


class Loader:
    def __init__(self, workers: int = 3):
        # La dernière fournée demandée (l'écran affiché) passe devant, de haut en bas.
        self._queue = queue.PriorityQueue()
        self._order, self._batch, self._last_request = itertools.count(), 0, 0.0
        self._lock = threading.Lock()
        self._waiting = {}                  # identifiant -> fonctions à prévenir
        self._next_request, self._offline_until = 0.0, 0.0
        self._workers, self._started = workers, False

    def request(self, unit: str, done) -> None:
        """`done(octets ou None)` est appelée depuis un fil de travail."""
        with self._lock:
            if not self._started:
                self._started = True
                for _ in range(self._workers):
                    threading.Thread(target=self._run, daemon=True).start()
            if unit in self._waiting:
                self._waiting[unit].append(done)
                return
            self._waiting[unit] = [done]
            now = time.time()
            if now - self._last_request > 0.3:
                self._batch += 1
            self._last_request = now
            self._queue.put((-self._batch, next(self._order), unit))

    def _run(self):
        while True:
            unit = self._queue.get()[2]
            try:
                data = self.fetch(unit)
            except OSError:
                data = None
            with self._lock:
                callbacks = self._waiting.pop(unit, [])
            for done in callbacks:
                done(data)

    def fetch(self, unit: str):
        folder = CACHE_DIR / "thumbs"
        image, missing = folder / f"{unit}.png", folder / f"{unit}.none"
        if image.exists():
            return image.read_bytes()
        if missing.exists() and time.time() - missing.stat().st_mtime < MISSING_TTL:
            return None
        with self._lock:
            now = time.time()
            if now < self._offline_until:
                return None
            start = max(now, self._next_request)
            self._next_request = start + INTERVAL
        time.sleep(start - now)
        try:
            request = urllib.request.Request(f"{THUMBS}/{unit.lower()}.png",
                                             headers={"User-Agent": net.USER_AGENT})
            with urllib.request.urlopen(request, timeout=15) as response:
                data = net.read_response(response, MAX_THUMB_BYTES)
        except urllib.error.HTTPError as error:
            if error.code == 404:
                net.atomic_write(missing, b"")
            else:
                self._offline_until = time.time() + RETRY_OFFLINE
            return None
        except (urllib.error.URLError, OSError):
            self._offline_until = time.time() + RETRY_OFFLINE
            return None
        net.atomic_write(image, data)
        return data


loader = Loader()
