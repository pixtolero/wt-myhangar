"""Calculateur de battle pass de l'onglet Planner."""
import datetime as dt
import json

from ..config import ASSETS_DIR
from ..core import battlepass
from ..i18n import tr
from .gi_setup import Gtk
from .widgets import Combo, Rows, action_row, fmt, spin

HELPER_URL = "https://pablitoessasito.github.io/wt-battlepass-helper/"
DEFAULTS = {"level": 0, "points": 0, "logins": 0, "special": 0, "owned": "none", "target": 75}


def add_calculator(page):
    """Ajoute à la page les champs du calculateur, puis ses résultats."""
    season = json.loads((ASSETS_DIR / "battlepass.json").read_text(encoding="utf-8"))
    state = page.ctx.state
    saved = state["battlepass"]
    # Une nouvelle saison repart de zéro.
    values = {**DEFAULTS, **(saved if saved.get("season") == season["season"] else {}), "season": season["season"]}
    results, rewards = Rows(), Rows()

    def changed(key, value):
        values[key] = value
        state["battlepass"] = dict(values)
        draw()

    def number(key, title, low, high, subtitle=""):
        return spin(title, values[key], low, high, 1, 0, lambda v: changed(key, int(v)), subtitle)

    owned = Combo(tr("Pass you own"), [("none", tr("None")), ("battle", tr("Battle Pass")),
                                       ("improved", tr("Improved Battle Pass"))],
                  values["owned"], lambda key: changed("owned", key))
    inputs = (number("level", tr("Your level"), 0, battlepass.MAX_LEVEL),
              number("points", tr("Points into this level"), 0, battlepass.POINTS_PER_LEVEL - 1),
              number("logins", tr("Days logged in this season"), 0, battlepass.SEASON_DAYS),
              number("special", tr("Special tasks left to do"), 0, 100),
              owned,
              number("target", tr("Level you want"), 1, battlepass.MAX_LEVEL))

    def date(value) -> str:
        return value.strftime(tr("%d/%m/%Y"))

    def draw():
        today = dt.date.today()
        days = battlepass.days_until(season["end"], today)
        end = dt.date.fromisoformat(season["end"])
        if today > end:
            results.fill([action_row(tr("This season is over"), tr("The next one comes with an update of the app."))])
            rewards.set_visible(False)
            return

        def plan_for(target):
            return battlepass.plan(values["level"], values["points"], values["logins"], values["special"],
                                   values["owned"], target, days)

        plan = plan_for(values["target"])
        if plan.goal_day == 0:
            goal = tr("Already reached")
        elif plan.goal_day:
            goal = tr("Reached on {date} if you do every task", date=date(today + dt.timedelta(plan.goal_day)))
        else:
            goal = tr("Out of reach: {n} levels short", n=plan.missing)
        rows = [action_row(tr("Level {n}", n=values["target"]), goal),
                action_row(tr("Level at the end of the season: {n}", n=f"{plan.final:g}"),
                           tr("Ends on {date} · days left: {n}", date=date(end), n=days))]
        if plan.goal_day:
            rows.append(action_row(
                tr("Task points needed per day: {n}", n=f"{plan.per_day:.1f}"),
                tr("Easy and medium tasks give {n} a day; special tasks cover anything above.", n=battlepass.DAILY)))
            rows.append(action_row(tr("Days you can skip: {n}", n=plan.spare)))
        texts = {"levels": tr("Buying the missing levels: {cost} GE"), "battle": tr("Battle Pass and levels: {cost} GE"),
                 "improved": tr("Improved Battle Pass and levels: {cost} GE")}
        sale = battlepass.sale_date(season["end"])
        for key, cost in plan.costs.items():
            rows.append(action_row(texts[key].replace("{cost}", fmt(cost)),
                                   tr("Levels go on sale on {date}", date=date(sale)) if today < sale else ""))
        total = values["level"] * battlepass.POINTS_PER_LEVEL + values["points"]
        if values["owned"] == "improved" and total < battlepass.IMPROVED_LEVELS * battlepass.POINTS_PER_LEVEL:
            rows.append(action_row(tr("Check your level"), tr("The Improved Battle Pass already gives 15 levels.")))
        results.fill(rows)

        rewards.set_visible(True)
        lines = []
        for reward in season["rewards"]:
            part = plan_for(reward["level"])
            when = (tr("Already reached") if part.goal_day == 0 else date(today + dt.timedelta(part.goal_day))
                    if part.goal_day else tr("{n} levels short", n=part.missing))
            lines.append(action_row(f"{tr('Level {n}', n=reward['level'])} · {reward['name']}",
                                    tr("Needs a pass") if reward["pass"] else tr("Free"), Gtk.Label(label=when)))
        rewards.fill(lines)

    source = Gtk.LinkButton(uri=HELPER_URL, label=tr("Source"), halign=Gtk.Align.START)
    rows = Rows()
    for row in inputs:
        rows.append(row)
    page.add(tr("Battle pass calculator: {name}", name=season["name"]), rows,
             description=tr("Today's tasks count as done. The rules come from WT Battle Pass Helper and are not "
                            "checked with Gaijin."))
    page.add("", results)
    page.add(tr("Rewards"), rewards, source)
    draw()
