"""Traductions. L'anglais est la langue source ; les catalogues sont dans assets/i18n/."""
import json

from .config import ASSETS_DIR

# code -> (nom affiché dans les préférences, colonne de units.csv)
LANGUAGES = {"en": ("English", "<English>"), "fr": ("Français", "<French>"),
             "it": ("Italiano", "<Italian>"), "de": ("Deutsch", "<German>"),
             "es": ("Español", "<Spanish>"), "ru": ("Русский", "<Russian>")}
DEFAULT = "en"

_current, _catalog = DEFAULT, {}


def set_language(code: str) -> None:
    global _current, _catalog
    _current = code if code in LANGUAGES else DEFAULT
    _catalog = {}
    if _current != DEFAULT:
        path = ASSETS_DIR / "i18n" / f"{_current}.json"
        _catalog = json.loads(path.read_text(encoding="utf-8"))


def language() -> str:
    return _current


def tr(text: str, **values) -> str:
    text = _catalog.get(text, text)
    return text.format(**values) if values else text


def N_(text: str) -> str:
    """Marque un texte à traduire plus tard, au moment de l'affichage."""
    return text


def tr_in(code: str, text: str, **values) -> str:
    """Comme `tr`, mais dans la langue demandée (message destiné à d'autres joueurs)."""
    global _language
    previous = language()
    set_language(code)
    try:
        return tr(text, **values)
    finally:
        set_language(previous)


def options(mapping: dict) -> list:
    """Paires (clé, libellé traduit) pour les listes de choix."""
    return [(key, tr(label)) for key, label in mapping.items()]
