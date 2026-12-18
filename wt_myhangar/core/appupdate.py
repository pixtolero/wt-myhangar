"""Vérification des nouvelles versions de l'application (dernière release publiée sur GitHub)."""
import re


def parse_version(text) -> tuple:
    """« v0.8.7 » -> (0, 8, 7) ; () si le texte n'est pas un numéro de version."""
    found = re.fullmatch(r"v?(\d+(?:\.\d+)*)", str(text or "").strip())
    return tuple(int(part) for part in found.group(1).split(".")) if found else ()


def is_newer(latest, current) -> bool:
    a, b = parse_version(latest), parse_version(current)
    if not a or not b:
        return False
    size = max(len(a), len(b))
    return a + (0,) * (size - len(a)) > b + (0,) * (size - len(b))


def from_release(data):
    """(version, page) d'après la réponse de l'API GitHub « latest release », ou None si inutilisable."""
    if not isinstance(data, dict) or data.get("draft") or data.get("prerelease"):
        return None
    version = str(data.get("tag_name", "")).lstrip("v")
    url = data.get("html_url")
    if not parse_version(version) or not isinstance(url, str) or not url.startswith("https://github.com/"):
        return None
    return version, url
