"""WT Live (live.warthunder.com) : version et fichier d'un post de mod.

L'API n'est pas publiée : les points d'accès et les champs ci-dessous viennent de l'usage qu'en font d'autres outils
(POST « formulaire » sans compte). Tout ce qui ne ressemble pas à ce qu'on attend est traité comme « introuvable »."""
import html
import re
from datetime import date

from .. import net

LIVE = "https://live.warthunder.com"
POST = re.compile(r"live\.warthunder\.com/post/(\d+)")
VERSION = (re.compile(r"(?<![A-Za-z])v(?:ersion)?\s*[:.]?\s*(\d+(?:\.\d+){0,3}[a-z]?)", re.I),
           re.compile(r"\brelease\s*(\d+(?:\.\d+){1,3})", re.I),
           re.compile(r"\b(\d+\.\d+(?:\.\d+){0,2})\b"))
MONTHS = {m: i for i, m in enumerate(("january", "february", "march", "april", "may", "june", "july", "august",
                                       "september", "october", "november", "december"), 1)}
DATE_TEXT = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{3,9}),?\s+(20\d\d)\b")
DATE_ISO = re.compile(r"\b(20\d\d)-(\d\d)-(\d\d)\b")
ARCHIVE = re.compile(r"\.(zip|7z|rar|csv|bank)$", re.I)


def post_id(url: str):
    """Numéro du post d'une adresse WT Live, ou None."""
    found = POST.search(url or "")
    return found.group(1) if found else None


def clean(text: str) -> str:
    """Texte brut d'une description HTML."""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", " ", text or ""))).strip()


def find_version(name: str, text: str) -> str:
    """Version écrite dans le nom du fichier, à défaut dans la description ; \"\" si on n'en trouve pas."""
    for source in (ARCHIVE.sub("", name or ""), text or ""):
        for pattern in VERSION:
            found = pattern.search(source)
            if found:
                return found.group(1)
    return ""


def find_date(text: str):
    """Première date écrite au début de la description (« 17 September, 2026 » ou 2026-09-17), ou None."""
    head = (text or "")[:400]
    for found in DATE_TEXT.finditer(head):
        month = MONTHS.get(found.group(2).lower())
        if month:
            try:
                return date(int(found.group(3)), month, int(found.group(1)))
            except ValueError:
                pass
    found = DATE_ISO.search(head)
    if found:
        try:
            return date(*(int(g) for g in found.groups()))
        except ValueError:
            pass
    return None


def release(post) -> dict | None:
    """{key, version, date, name, size, url, author, text} d'un post qui joint un fichier ; None sinon.

    `key` (empreinte du lien de téléchargement) change quand l'auteur remplace le fichier, même sans nouvelle version ;
    `date` est la plus récente entre la création du post et la date écrite dans sa description."""
    if not isinstance(post, dict):
        return None
    attached = post.get("file")
    if not isinstance(attached, dict) or not isinstance(attached.get("link"), str) or not attached["link"]:
        return None
    link = attached["link"]
    url = LIVE + link if link.startswith("/") else link
    if not url.startswith(LIVE + "/"):
        return None
    key = link.rstrip("/").rsplit("/", 1)[-1]
    if not re.fullmatch(r"[A-Za-z0-9_-]{4,128}", key):
        return None
    text = clean(str(post.get("description", "")))
    name = str(attached.get("name", ""))
    stamp = None
    created = post.get("created")
    if isinstance(created, str) and re.match(r"\d{4}-\d\d-\d\d", created):
        stamp = find_date(created[:10])
    elif isinstance(created, (int, float)) and created > 0:
        stamp = date.fromtimestamp(created)
    written = find_date(text)
    stamp = max(d for d in (stamp, written) if d) if (stamp or written) else None
    author = post.get("author")
    return {"key": key, "version": find_version(name, text), "date": stamp.isoformat() if stamp else "",
            "name": name, "size": int(attached.get("size") or 0) if str(attached.get("size", "0")).isdigit() else 0,
            "url": url, "author": str(author.get("nickname", "")) if isinstance(author, dict) else "",
            "text": text[:160]}


def latest(ref: str, post_json=net.post_json):
    """Dernier fichier du post numéro `ref` (voir `release`) ; None si le post n'existe pas ou n'a pas de fichier."""
    if not re.fullmatch(r"\d{1,12}", ref or ""):
        raise ValueError("invalid post")
    answer = post_json(f"{LIVE}/api/posts/get/", {"lang_group": ref, "language": "en"})
    if not isinstance(answer, dict):
        return None
    data = answer.get("data")
    return release(data if isinstance(data, dict) else answer)
