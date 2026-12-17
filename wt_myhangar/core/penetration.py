"""Pénétration d'un obus : tableaux du jeu, charge creuse, ou formule de De Marre.

Ce sont des estimations : ricochet, blindage composite et blindage espacé ne sont
pas simulés.
"""
import math

AIR_DENSITY = 1.225
DEFAULT_CX = 0.38
# Lanz-Odermatt, barreau contre acier à blindage : (a, c0, c1) par matériau.
LANZ = {"tungsten": (0.994, 134.5, -0.148), "depletedUranium": (0.825, 90.0, -0.0849)}
STEEL_DENSITY, STEEL_HARDNESS = 7850, 260
# (part de charge explosive en %, coefficient) : une grosse charge réduit la pénétration.
FILLER = [(0.65, 1.0), (1.6, 0.93), (2.0, 0.90), (3.0, 0.85), (4.0, 0.75)]


def interpolate(points: list, x: float) -> float:
    points = sorted(points)
    if x <= points[0][0]:
        return points[0][1]
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0) if x1 > x0 else y1
    return points[-1][1]


def _first(value):
    return value[0] if isinstance(value, list) and value and isinstance(value[0], list) else value


def table(bullet: dict) -> list:
    """[(distance, mm)] du tableau « armorpower », ou liste vide s'il est factice."""
    points = []
    for key, value in (bullet.get("armorpower") or {}).items():
        if key.startswith("ArmorPower"):
            pen, distance = _first(value)[:2]
            points.append((distance, pen))
    return points if points and max(p for _d, p in points) > 15 else []


def lanz_odermatt(kinetic: dict, diameter: float, speed: float):
    """Pénétration (mm) d'un obus-flèche d'après la longueur et la densité du barreau."""
    length = kinetic.get("lanzOdermattWorkingLength")
    density = kinetic.get("lanzOdermattDensity")
    material = LANZ.get(kinetic.get("lanzOdermattMaterial"))
    if not (length and density and material and diameter and speed):
        return None
    a, c0, c1 = material
    strength = (c0 + c1 * STEEL_HARDNESS) * STEEL_HARDNESS
    shape = 1 / math.tanh(0.283 + 0.0656 * length / (1000 * diameter))
    return (length * a * shape * math.sqrt(density / STEEL_DENSITY)
            * math.exp(-strength / (density * (speed / 1000) ** 2)))


def filler_factor(mass: float, tnt: float) -> float:
    share = 100 * tnt / mass if mass else 0
    return interpolate(FILLER, share)


def penetration(bullet: dict, distance: float, tnt_equivalent: float = 1.0):
    """Pénétration en mm à incidence nulle, ou None si on ne sait pas l'estimer."""
    kind = str(bullet.get("bulletType", "")).lower()
    if any(word in kind for word in ("smoke", "shrapnel", "practice")):
        return None
    shaped = (bullet.get("cumulativeDamage") or {}).get("armorPower")
    if shaped and ("heat" in kind or "atgm" in kind or "cumulative" in kind or "he_" not in kind):
        return shaped                                    # indépendant de la distance
    points = table(bullet)
    if points:
        return interpolate(points, distance)
    kinetic = (bullet.get("damage") or {}).get("kinetic") or {}
    k = kinetic.get("demarrePenetrationK")
    long_rod = "lanzOdermattWorkingLength" in kinetic
    if not long_rod and (not k or kind.startswith(("he", "apcr", "apds"))):
        return None
    mass, speed, caliber = bullet.get("mass"), bullet.get("speed"), bullet.get("caliber")
    if not (mass and speed and caliber):
        return None
    cx = bullet.get("Cx", DEFAULT_CX)
    cx = sum(cx) / len(cx) if isinstance(cx, list) else cx
    front = bullet.get("ballisticCaliber") or caliber
    drag = AIR_DENSITY * cx * math.pi * (front / 2) ** 2 / (2 * mass)
    speed *= math.exp(-drag * distance)
    if long_rod:
        return lanz_odermatt(kinetic, bullet.get("damageCaliber") or front, speed)
    pen = 100 * k * (speed / 1900) ** 1.43 * mass ** 0.71 / (caliber * 10) ** 1.07
    return pen * filler_factor(mass, bullet.get("explosiveMass", 0) * tnt_equivalent)


def _pairs(entry: dict) -> list:
    """Points (angle par rapport à la plaque, multiplicateur) d'une table de pente."""
    points = []
    for key, value in entry.items():
        if key.startswith("slopeEffect"):
            for pair in value if isinstance(value[0], list) else [value]:
                points.append(tuple(pair[:2]))
    return points


def slope_multiplier(tables: dict, preset: str, angle: float, caliber_mm: float, armor_mm: float) -> float:
    """Multiplicateur d'épaisseur. `angle` est mesuré depuis la perpendiculaire à la plaque."""
    line_of_sight = 1 / max(math.cos(math.radians(angle)), 0.05)
    group = tables.get(preset)
    if not group or armor_mm <= 0:
        return line_of_sight
    rows = sorted((e["caliberToArmor"], _pairs(e)) for e in group.values()
                  if isinstance(e, dict) and "caliberToArmor" in e)
    values = [(ratio, interpolate(points, 90 - angle)) for ratio, points in rows if points]
    return interpolate(values, caliber_mm / armor_mm) if values else line_of_sight
