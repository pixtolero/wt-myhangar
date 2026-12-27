"""Dernière version d'un mod du catalogue : release GitHub (champ `github`) ou post WT Live (adresse du post)."""
from .. import net
from . import langinstall, wtlive


def live_ref(mod: dict) -> str:
    """Numéro du post WT Live du mod (d'après son adresse), \"\" s'il n'est pas hébergé là."""
    return wtlive.post_id(mod.get("url", "")) or ""


def available(mod: dict) -> bool:
    return bool(mod.get("github") or live_ref(mod))


def latest(mod: dict, fetch_json=net.fetch_json, post_json=net.post_json):
    """{version, date, url, name, key} de la dernière version, ou None. net.Unavailable si le service ne répond pas.

    `key` identifie le fichier (empreinte du lien WT Live) : il change quand l'auteur remplace le fichier sans
    changer de version."""
    if mod.get("github"):
        found = langinstall.pick_release(fetch_json(langinstall.releases_url(mod["github"]), net.HOUR),
                                         mod.get("asset", ""), bool(mod.get("prerelease")))
        return dict(found, key="") if found else None
    ref = live_ref(mod)
    if not ref:
        return None
    found = wtlive.latest(ref, post_json)
    if not found:
        return None
    return {k: found[k] for k in ("version", "date", "url", "name", "key")}
