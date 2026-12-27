"""Dernière version d'un mod du catalogue : fichier à adresse fixe (champ `download`), release GitHub (champ `github`)
ou post WT Live (adresse du post)."""
import re
from email.utils import parsedate_to_datetime

from .. import net
from . import langinstall, wtlive


def live_ref(mod: dict) -> str:
    """Numéro du post WT Live du mod (d'après son adresse), \"\" s'il n'est pas hébergé là."""
    return wtlive.post_id(mod.get("url", "")) or ""


def available(mod: dict) -> bool:
    return bool(mod.get("download") or mod.get("github") or live_ref(mod))


def direct(mod: dict, head=net.head):
    """Version d'un fichier à adresse fixe d'après ses en-têtes HTTP : `key` = ETag (ou date de modification et
    taille), `date` = Last-Modified, `version` = celle écrite dans le nom du fichier (« Mod-2-1-5.zip » → 2.1.5)."""
    url = mod["download"]
    headers = head(url)
    stamp = ""
    if headers.get("last-modified"):
        try:
            stamp = parsedate_to_datetime(headers["last-modified"]).date().isoformat()
        except (TypeError, ValueError):
            pass
    key = headers.get("etag") or "|".join(x for x in (headers.get("last-modified"), headers.get("content-length")) if x)
    if not key:
        return None
    name = url.rsplit("/", 1)[-1]
    found = re.search(r"(?<!\d)(\d+(?:[-.]\d+){1,3})(?!\d)", re.sub(r"\.\w+$", "", name))
    return {"version": found.group(1).replace("-", ".") if found else "", "date": stamp, "url": url, "name": name,
            "key": re.sub(r"[^A-Za-z0-9._|:+/=, -]", "", key.strip('"'))[:128]}


def latest(mod: dict, fetch_json=net.fetch_json, post_json=net.post_json):
    """{version, date, url, name, key} de la dernière version, ou None. net.Unavailable si le service ne répond pas.

    `key` identifie le fichier (empreinte du lien WT Live) : il change quand l'auteur remplace le fichier sans
    changer de version."""
    if mod.get("download"):
        return direct(mod)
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
