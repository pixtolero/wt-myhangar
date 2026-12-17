"""Actualités officielles de warthunder.com, gardées dans notre propre fichier JSON.

`parse_listing` lit la page de liste des actualités ; `merge` ajoute les nouvelles
entrées (par identifiant) à celles que l'on connaît déjà.
"""
import datetime as dt
import html
import re

LISTING = "https://warthunder.com/en/news/"
SITE = "https://warthunder.com"
MONTHS = {m: i for i, m in enumerate(("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"), 1)}
LINK = re.compile(r'<a\b[^>]*?href="(?P<path>/en/news/(?P<id>\d+)-(?P<tag>[a-z0-9]+)-[^"#?]*)(?:[#?][^"]*)?"[^>]*>(?P<body>.*?)</a>', re.S | re.I)
DATE = re.compile(r"(\d{1,2})\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+(\d{4})")
TAGS = re.compile(r"<[^>]+>")


def clean(text: str) -> str:
    return " ".join(html.unescape(TAGS.sub(" ", text)).split())


def humanize(path: str) -> str:
    """Titre de secours tiré de l'adresse : « 10383-development-j-35-blue-shark-en »."""
    slug = re.sub(r"^/en/news/\d+-[a-z0-9]+-", "", path).removesuffix("-en")
    return slug.replace("-", " ").capitalize()


def parse_listing(page: str, today: dt.date | None = None) -> list:
    """[{id, tag, title, date, url}] ; la date est celle affichée près du lien, sinon celle du jour."""
    today = today or dt.date.today()
    found = {}
    for match in LINK.finditer(page):
        number = int(match["id"])
        text = clean(match["body"])
        # La date est affichée juste après le lien, dans le même bloc.
        around = clean(page[match.end():match.end() + 600])
        shown = DATE.search(text) or DATE.search(around)
        entry = found.setdefault(number, {
            "id": number, "tag": match["tag"], "title": "", "url": SITE + match["path"],
            "date": dt.date(int(shown[3]), MONTHS[shown[2]], int(shown[1])).isoformat() if shown else today.isoformat()})
        title = DATE.sub("", text).strip()
        if title and not re.fullmatch(r"[\d\s]*(comments?)?", title, re.I) and len(title) > len(entry["title"]):
            entry["title"] = title[:200]
    for entry in found.values():
        entry["title"] = entry["title"] or humanize(entry["url"].removeprefix(SITE))
    return sorted(found.values(), key=lambda e: -e["id"])


def merge(known: list, fresh: list, keep: int = 400) -> list:
    """Les entrées connues gardent leur contenu ; les nouvelles s'ajoutent. Plus récentes d'abord."""
    by_id = {e["id"]: e for e in fresh}
    by_id.update({e["id"]: e for e in known})
    return sorted(by_id.values(), key=lambda e: -e["id"])[:keep]
