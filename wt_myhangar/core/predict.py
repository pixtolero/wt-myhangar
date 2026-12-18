"""Fourchettes de sortie des mises à jour majeures.

Il y en a cinq par an (mars, juin, septembre, novembre et décembre) ; leur numéro
mineur est impair (2.61, 2.63…). Pour chaque créneau, la fourchette vient des
dates des dernières années ; quand le premier devblog de la mise à jour est
paru, on s'appuie plutôt sur le délai observé entre devblog et sortie.
La date du prochain premier devblog est estimée de la même façon, d'après les années précédentes.
C'est une extrapolation statistique, pas une annonce de Gaijin.
"""
import datetime as dt
from statistics import median, quantiles

SLOTS = (3, 6, 9, 11, 12)
YEARS = 5                  # nombre d'années d'historique prises en compte
USUAL_DAYS = (1, 2)        # mardi, mercredi


def slot_of(day: dt.date) -> int:
    """Créneau (mois) d'une sortie : janvier à avril -> mars, octobre -> novembre…"""
    month = day.month
    return 3 if month <= 4 else 6 if month <= 7 else 9 if month <= 9 else 11 if month <= 11 else 12


def parse(text):
    return dt.date.fromisoformat(text) if text else None


def spread(values: list):
    """(bas, milieu, haut) : quartiles quand l'échantillon le permet, sinon extrêmes."""
    if len(values) >= 4:
        low, _, high = quantiles(values, n=4, method="inclusive")
        return low, median(values), high
    return min(values), median(values), max(values)


def usual_day(day: dt.date) -> dt.date:
    """Le mardi ou mercredi le plus proche : les sorties tombent presque toujours ces jours-là."""
    options = [day + dt.timedelta(days=d) for d in range(-3, 4) if (day + dt.timedelta(days=d)).weekday() in USUAL_DAYS]
    return min(options, key=lambda d: (abs((d - day).days), d))


def next_version(version: str, step: int) -> str:
    major, minor = (int(x) for x in version.split("."))
    return f"{major}.{minor + 2 * step}"


def next_updates(releases: list, today: dt.date, count: int = 5) -> list:
    """Prochaines mises à jour majeures : [{version, name, expected, earliest, latest, basis, overdue}]."""
    known = [r for r in releases if int(r["version"].split(".")[1]) % 2 == 1]
    done = sorted((parse(r["release"]), r) for r in known if r.get("release"))
    if len(done) < 5:
        return []
    last_date, last = done[-1]
    since = today - dt.timedelta(days=365 * YEARS)
    recent = [(d, r) for d, r in done if d >= since] or done[-5:]
    by_slot = {slot: [] for slot in SLOTS}
    gaps = {slot: [] for slot in SLOTS}
    blog_offsets = {slot: [] for slot in SLOTS}     # jours entre le 1er du mois du créneau et le premier devblog
    for day, release in recent:
        slot = slot_of(day)
        by_slot[slot].append((day - dt.date(day.year, slot, 1)).days)
        if release.get("devblog"):
            gaps[slot].append((day - parse(release["devblog"])).days)
            blog_offsets[slot].append((parse(release["devblog"]) - dt.date(day.year, slot, 1)).days)
    devblogs = {r["version"]: parse(r["devblog"]) for r in known if r.get("devblog") and not r.get("release")}

    start = SLOTS.index(slot_of(last_date))
    result = []
    for step in range(1, count + 1):
        slot = SLOTS[(start + step) % len(SLOTS)]
        year = last_date.year + (start + step) // len(SLOTS)
        version = next_version(last["version"], step)
        first = dt.date(year, slot, 1)
        basis = "history"
        if version in devblogs and len(gaps[slot]) >= 3:
            basis, anchor = "devblog", devblogs[version]
            low, mid, high = (anchor + dt.timedelta(days=round(g)) for g in spread(gaps[slot]))
        else:
            low, mid, high = (first + dt.timedelta(days=round(o)) for o in spread(by_slot[slot]))
        expected = usual_day(mid)
        low, high = min(low, expected), max(high, expected)      # le jour retenu reste dans la fourchette
        overdue = expected < today
        blog = devblogs.get(version)
        blog_low = blog_mid = blog_high = None
        if blog is None and len(blog_offsets[slot]) >= 3:
            blog_low, blog_mid, blog_high = (first + dt.timedelta(days=round(o)) for o in spread(blog_offsets[slot]))
            blog_low, blog_high = min(blog_low, blog_mid), max(blog_high, blog_mid)
            if blog_high < today:                  # devblog attendu depuis longtemps : il peut sortir à tout moment
                blog_low = blog_mid = blog_high = None
        result.append({"version": version, "name": next((r["name"] for r in known if r["version"] == version), ""),
                       "expected": max(today, expected), "earliest": max(today, low), "latest": max(today, high),
                       "basis": basis, "overdue": overdue, "slot": slot,
                       "devblog": blog,                      # date du premier devblog s'il est déjà paru
                       "devblog_expected": blog_mid and max(today, blog_mid),
                       "devblog_earliest": blog_low and max(today, blog_low),
                       "devblog_latest": blog_high and max(today, blog_high)})
    return result
