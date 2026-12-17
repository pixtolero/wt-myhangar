"""Statistiques communautaires mensuelles (jeu de données de WT META Center)."""
import csv
import datetime as dt
import io
from concurrent.futures import ThreadPoolExecutor

from . import net
from .config import DAILY, META_STATS
from .gamedata import NATIONS

MODE_FILE = ("ab", "rb", "sim")
FOLDER = {"army": "Ground", "aviation": "Aviation", "helicopters": "Helicopters",
          "ships": "Fleet", "boats": "Fleet"}
# Les fichiers ont des clés en russe.
FIELDS = {"battles": "Сыграно игр", "winrate": "Процент побед", "spawns": "Возрождения",
          "ground": "Наземные убийства", "air": "Воздушные убийства", "naval": "Морские убийства",
          "deaths": "Смерти", "sl": "SL за игру", "rp": "RP за игру"}


def number(text) -> float:
    try:
        return float(str(text).replace(",", "").replace("%", ""))
    except ValueError:
        return 0.0


def parse(rows: list) -> dict:
    return {row["id"]: {key: number(row.get(source)) for key, source in FIELDS.items()}
            for row in rows if "id" in row}


def months_back(today: dt.date, count: int = 14):
    year, month = today.year, today.month
    for _ in range(count):
        yield f"{month:02d}-{year}"
        month -= 1
        if not month:
            year, month = year - 1, 12


def latest_month(today: dt.date | None = None) -> str:
    for month in months_back(today or dt.date.today()):
        try:
            net.fetch(f"{META_STATS}/{month}/Ground/ussr_rb.json", 7 * net.DAY)
            return month
        except net.Unavailable:
            continue
    raise net.Unavailable("No monthly statistics available")


def load(mode: int, month: str | None = None) -> tuple[str, dict]:
    month = month or latest_month()
    urls = [f"{META_STATS}/{month}/{folder}/{nation}_{MODE_FILE[mode]}.json"
            for folder in sorted(set(FOLDER.values())) for nation in NATIONS]

    def one(url):
        try:
            return parse(net.fetch_json(url, 7 * net.DAY))
        except (net.Unavailable, ValueError):
            return {}       # toutes les combinaisons n'existent pas (ex. flotte chinoise)

    merged = {}
    with ThreadPoolExecutor(8) as pool:
        for part in pool.map(one, urls):
            merged.update(part)
    return month, merged


def parse_daily(text: str, mode: int) -> dict:
    """Statistiques Thunderskill du projet wt-data-project, au même format que `parse`.

    Le fichier donne des frags par partie, sans compte d'apparitions : on prend 1 apparition par partie."""
    prefix = MODE_FILE[mode] + "_"
    rows = {}
    for row in csv.DictReader(io.StringIO(text)):
        battles = number(row.get(prefix + "battles"))
        if row.get("name") and battles and row.get(prefix + "win_rate"):
            rows[row["name"]] = {
                "battles": battles, "spawns": battles, "winrate": number(row[prefix + "win_rate"]),
                "ground": number(row.get(prefix + "ground_frags_per_battle")) * battles,
                "air": number(row.get(prefix + "air_frags_per_battle")) * battles,
                "naval": 0.0, "deaths": 0.0, "sl": 0.0, "rp": 0.0}
    return rows


def load_daily(mode: int, today: dt.date | None = None) -> tuple[str, dict]:
    """(date du fichier, statistiques) : le plus récent des fichiers, publiés tous les deux ou trois jours."""
    today = today or dt.date.today()
    for back in range(21):
        day = (today - dt.timedelta(days=back)).isoformat()
        try:
            text = net.fetch(f"{DAILY}/ts{day}.csv", 12 * net.HOUR).decode("utf-8")
        except net.Unavailable:
            continue
        return day, parse_daily(text, mode)
    raise net.Unavailable("No daily statistics available")
