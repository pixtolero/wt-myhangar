import datetime as dt
import json

from .. import net
from ..config import ANALYZER_URL, ASSETS_DIR, DATA_DIR, DATAMINE
from ..core import autoupdate, news, predict, sales, thunderapi
from ..i18n import N_, tr
from .gi_setup import Gtk
from .widgets import Combo, Page, Rows, Tiles, action_row, run_async

TAGS = {"development": N_("Development"), "event": N_("Event"), "shop": N_("Shop"), "decals": N_("Decals"),
        "fair": N_("Fair play"), "planned": N_("Technical works"), "update": N_("Update"),
        "changelog": N_("Changelog")}


def read(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


CONFIDENCE = {"known": N_("announced"), "high": N_("high confidence"), "medium": N_("medium confidence"),
              "low": N_("low confidence")}
KIND_LABEL = {"game": N_("In-game"), "store": N_("Store")}


def sales_catalogue() -> list:
    """Soldes passées : fichier fourni, complété par `sales.json` de l'utilisateur."""
    return sales.load_catalogue(read(ASSETS_DIR / "sales.json"), read(DATA_DIR / "sales.json"))


def releases() -> list:
    """Historique des mises à jour : fichier fourni, complété par celui de l'utilisateur (par version)."""
    merged = {}
    for path in (ASSETS_DIR / "updates.json", DATA_DIR / "updates.json"):
        for item in (read(path) or {}).get("releases", []):
            merged[item["version"]] = item
    return sorted(merged.values(), key=lambda r: [int(x) for x in r["version"].split(".")])


def load():
    """Chaque source est indépendante : une panne n'efface pas les autres."""
    result = {"releases": releases(), "online": False}
    try:
        result["version"] = net.fetch(f"{DATAMINE}/version", net.HOUR).decode().strip()
    except net.Unavailable:
        result["version"] = None
    result["dev"] = thunderapi.dev_version("dev")          # source facultative : None si indisponible
    stored = (read(ASSETS_DIR / "news.json") or {}).get("items", [])
    stored = news.merge(stored, (read(DATA_DIR / "news.json") or {}).get("items", []))
    try:
        page = net.fetch(news.LISTING, net.HOUR, timeout=20).decode("utf-8", "replace")
        fresh = news.parse_listing(page)
        if fresh:
            stored, result["online"] = news.merge(stored, fresh), True
            net.atomic_write(DATA_DIR / "news.json",
                             json.dumps({"source": news.LISTING, "items": stored}, ensure_ascii=False).encode())
    except net.Unavailable:
        pass
    result["news"] = stored
    result["releases"], result["detected"] = autoupdate.apply(result["releases"], stored, dt.date.today())
    return result


class PredictPage(Page):
    title = N_("Predictions")
    icon = "weather-overcast-symbolic"
    uses_mode = False           # n'utilise pas le mode de jeu de l'en-tête
    needs_game_data = False

    def __init__(self, ctx):
        super().__init__(ctx)
        self.loading, self.loaded, self.result = False, False, None
        self.tiles, self.updates, self.news = Tiles(), Rows(), Rows()
        self.add(tr("Next update"), self.tiles)
        self.updates_group = self.add(tr("Next major updates"), self.updates)
        self.sales = Rows()
        self.add(tr("Next sales"), self.sales,
                 description=tr("Estimated from the dates of past years (community calendar of sales), not an "
                                "official announcement: sales are usually announced only a few days ahead."))
        self.tag = Combo(tr("Type"), [("", tr("All"))], "", lambda _k: self.redraw())
        self.news_group = self.add(tr("Latest news and devblogs"), self.tag, self.news)
        self.add(tr("Want more details?"), action_row(
            "WT Datamines Auto Analyzer",
            tr("Another project by the author of My Hangar, for those who want more information from the datamine."),
            Gtk.LinkButton(uri=ANALYZER_URL, label=tr("Open"))))

    def draw_sales(self):
        today, fmt = dt.date.today(), tr("%d/%m/%Y")
        rows = []
        for sale in sales.upcoming(sales_catalogue(), today):
            lines = []
            for part in sale["parts"]:
                label, level = tr(KIND_LABEL[part["kind"]]), tr(CONFIDENCE[part["confidence"]])
                if part["confidence"] == "known":
                    lines.append(tr("{label}: {date}", label=label, date=part["expected"].strftime(fmt)) + f" · {level}")
                elif part["earliest"] == part["latest"]:
                    lines.append(tr("{label}: around {date}", label=label, date=part["expected"].strftime(fmt))
                                 + f" · {level}")
                else:
                    lines.append(tr("{label}: around {date}, likely {start} – {end}", label=label,
                                    date=part["expected"].strftime(fmt), start=part["earliest"].strftime(fmt),
                                    end=part["latest"].strftime(fmt)) + f" · {level}")
            if sale["offer"]:
                lines.append(tr("Last offer ({year}): {offer}", year=sale["offer_year"], offer=sale["offer"]))
            days = (sale["date"] - today).days
            suffix = Gtk.Label(label=tr("in {n} days", n=days) if days > 1 else tr("tomorrow") if days == 1
                               else tr("today"), css_classes=["dim-label"])
            rows.append(action_row(sale["name"], "\n".join(lines), suffix))
        self.sales.fill(rows, tr("Not enough history to estimate."))

    def refresh(self):
        self.draw_sales()
        if not self.loading and not self.loaded:
            self.loading = True
            for rows in (self.updates, self.news):
                rows.fill([], tr("Loading…"))
            run_async(load, self.show, self.failed)

    def failed(self, error):
        self.loading = False
        self.updates.fill([action_row(tr("Loading error"), str(error))])

    def show(self, result):
        self.loading, self.loaded, self.result = False, True, result
        tags = sorted({item["tag"] for item in result["news"]})
        self.tag.set_items([("", tr("All")), *((t, tr(TAGS[t]) if t in TAGS else t.capitalize()) for t in tags)],
                           self.tag.key)
        self.redraw()

    def redraw(self):
        result = self.result
        if not result:
            return
        today = dt.date.today()
        fmt = tr("%d/%m/%Y")
        estimates = predict.next_updates(result["releases"], today)
        last = max((r["release"] for r in result["releases"] if r.get("release")), default=None)
        self.updates_group.set_description(
            tr("Five major updates a year (March, June, September, November, December). Estimated from the dates "
               "of past years, not an official announcement.")
            + (" · " + tr("current version {version}", version=result["version"]) if result.get("version") else ""))
        tiles = []
        if estimates:
            tiles += [(tr("days left (estimate)"), str((estimates[0]["expected"] - today).days)),
                      (tr("expected around"), estimates[0]["expected"].strftime(fmt))]
        coming = next((e for e in estimates if e["devblog_expected"]), None)
        if coming:
            tiles.append((tr("next devblog (estimate)"), coming["devblog_expected"].strftime(fmt)))
        ahead = thunderapi.preparing(result.get("version"), result.get("dev"))
        if ahead:
            tiles.append((tr("on the dev server (ThunderAPI)"), ahead))
        if last:
            tiles.append((tr("last major update"), dt.date.fromisoformat(last).strftime(fmt)))
        self.tiles.fill(tiles)

        rows = []
        for update in estimates:
            title = tr("Update {version}: around {date}", version=update["version"],
                       date=update["expected"].strftime(fmt))
            if update["name"]:
                title += f" — {update['name']}"
            text = tr("Likely range: {start} – {end}", start=update["earliest"].strftime(fmt),
                      end=update["latest"].strftime(fmt))
            text += "\n" + (tr("Based on the first devblog and the usual delay before release")
                            if update["basis"] == "devblog" else tr("Based on past releases in the same period"))
            if update["devblog"]:
                text += "\n" + tr("First devblog out on {date}", date=update["devblog"].strftime(fmt))
            elif update["devblog_expected"]:
                text += "\n" + tr("First devblog around {date} (likely range {start} – {end})",
                                    date=update["devblog_expected"].strftime(fmt),
                                    start=update["devblog_earliest"].strftime(fmt),
                                    end=update["devblog_latest"].strftime(fmt))
            if update["overdue"]:
                text += " · " + tr("Imminent or already out: check the news")
            rows.append(action_row(title, text))
        self.updates.fill(rows, tr("Not enough history to estimate."))

        wanted = self.tag.key
        shown = [i for i in result["news"] if not wanted or i["tag"] == wanted]
        self.news_group.set_description(tr("From warthunder.com, kept in our own file") + " · " + (
            tr("up to date") if result["online"] else tr("offline: showing the saved list")))
        self.news.fill_paged(
            shown,
            lambda _index, i: action_row(i["title"], " · ".join((dt.date.fromisoformat(i["date"]).strftime(fmt),
                                                tr(TAGS[i["tag"]]) if i["tag"] in TAGS else i["tag"].capitalize())),
                        Gtk.LinkButton(uri=i["url"], label=tr("Read"))),
            40, wanted, tr("News unavailable."))
