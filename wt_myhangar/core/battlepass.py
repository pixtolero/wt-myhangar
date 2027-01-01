"""Calculs du battle pass.

Les règles du jeu (points des tâches et des connexions, prix des niveaux) sont celles que recense
WT Battle Pass Helper (PablitoEssasito, d'après Gardnem6) ; le code est écrit ici à partir de ces règles.
Convention : les tâches d'aujourd'hui sont faites, le décompte part de demain."""
import datetime as dt
import math
from dataclasses import dataclass

POINTS_PER_LEVEL = 10
MAX_LEVEL = 150
SEASON_DAYS = 91
EASY, MEDIUM, SPECIAL = 2, 3, 5
DAILY = EASY + MEDIUM                                    # tâches quotidiennes
LOGIN_BRACKETS = ((21, 1), (42, 2), (63, 3), (77, 4), (91, 5))     # (dernier jour, points par jour)
PASS_PRICE = {"battle": 2000, "improved": 2500}
IMPROVED_LEVELS = 15
PRICE_TIERS = ((15, 75), (25, 125), (35, 175), (MAX_LEVEL, 250))   # (jusqu'au n-ième niveau acheté, GE)
SALE_DAY = 28                                            # les niveaux s'achètent après ce jour de la saison


def login_points(days: int) -> int:
    """Points gagnés par `days` connexions depuis le début de la saison."""
    days, total, start = max(0, min(days, SEASON_DAYS)), 0, 0
    for end, points in LOGIN_BRACKETS:
        total += max(0, min(days, end) - start) * points
        start = end
    return total


def eagles(levels: int, bought: int = 0) -> int:
    """Prix de `levels` niveaux quand `bought` ont déjà été achetés."""
    return sum(next((price for below, price in PRICE_TIERS if n < below), PRICE_TIERS[-1][1])
               for n in range(bought, bought + max(0, levels)))


@dataclass
class Plan:
    days_left: int
    current: float                 # niveau actuel, avec décimale
    final: float                   # niveau en fin de saison en faisant tout
    goal_day: int | None           # jours avant d'atteindre l'objectif ; 0 = déjà atteint
    per_day: float                 # points de tâches à faire par jour
    per_day_max: float
    spare: int                     # jours qu'on peut sauter
    missing: int                   # niveaux qui resteront à acheter
    costs: dict                    # {"levels" | "battle" | "improved": GE}


def _points(total: int, logins: int, special: int, days: int) -> int:
    future = login_points(min(logins + days, SEASON_DAYS)) - login_points(logins)
    return total + future + DAILY * days + (SPECIAL * special if days else 0)


def plan(level: int, points: int, logins: int, special: int, owned: str, target: int, days_left: int) -> Plan:
    days = max(0, days_left)
    total = level * POINTS_PER_LEVEL + points
    goal = target * POINTS_PER_LEVEL
    end_points = _points(total, logins, special, days)
    final = min(end_points / POINTS_PER_LEVEL, MAX_LEVEL)

    goal_day = None
    if total >= goal:
        goal_day = 0
    else:
        for day in range(1, days + 1):           # les tâches spéciales sont réparties sur la durée
            share = SPECIAL * special * day / days
            if _points(total, logins, 0, day) + share >= goal:
                goal_day = day
                break

    future_logins = login_points(min(logins + days, SEASON_DAYS)) - login_points(logins)
    needed = max(0, goal - total - future_logins)
    per_day = needed / days if days else 0.0
    per_day_max = DAILY + (SPECIAL * special / days if days else 0)

    spare = 0
    while goal_day and spare < days and _points(total, logins, special, days - spare - 1) >= goal:
        spare += 1

    missing = max(0, math.ceil((goal - end_points) / POINTS_PER_LEVEL))
    costs = {}
    if missing:
        if owned == "none":
            costs["battle"] = PASS_PRICE["battle"] + eagles(missing)
            costs["improved"] = PASS_PRICE["improved"] + eagles(missing - IMPROVED_LEVELS, IMPROVED_LEVELS)
        else:
            costs["levels"] = eagles(missing, IMPROVED_LEVELS if owned == "improved" else 0)
    return Plan(days, total / POINTS_PER_LEVEL, final, goal_day, per_day, per_day_max, spare, missing, costs)


def days_until(end: str, today: dt.date) -> int:
    return max(0, (dt.date.fromisoformat(end) - today).days)


def sale_date(end: str) -> dt.date:
    return dt.date.fromisoformat(end) - dt.timedelta(days=SEASON_DAYS - SALE_DAY)
