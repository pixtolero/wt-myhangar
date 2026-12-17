"""Fiche technique d'un véhicule, lue à la demande dans le datamine."""
import functools
import math

from .. import net
from ..config import DATAMINE

ACES = f"{DATAMINE}/aces.vromfs.bin_u"
ARMOR = {"hull_front": ("body_front_dm", "superstructure_front_dm"),
         "hull_side": ("body_side_dm", "superstructure_side_dm"),
         "hull_rear": ("body_back_dm", "superstructure_back_dm"),
         "turret_front": ("turret_front_dm", "turret_01_front_dm"),
         "turret_side": ("turret_side_dm", "turret_01_side_dm"),
         "turret_rear": ("turret_back_dm", "turret_01_back_dm")}


def _get(path: str) -> dict:
    return net.fetch_json(f"{ACES}/{path}", 7 * net.DAY)


def game_file(blk: str) -> dict:
    """« gameData/Weapons/x.blk » -> fichier correspondant du datamine."""
    return _get(blk.lower().removesuffix(".blk") + ".blkx")


@functools.lru_cache(maxsize=1)
def _wpcost() -> dict:
    return net.fetch_json(f"{DATAMINE}/char.vromfs.bin_u/config/wpcost.blkx", 7 * net.DAY)


@functools.lru_cache(maxsize=1)
def slope_tables() -> dict:
    return _get("gamedata/damage_model/slope_effect.blkx")


@functools.lru_cache(maxsize=1)
def explosives() -> dict:
    return _get("gamedata/damage_model/explosive.blkx").get("explosiveTypes", {})


def as_list(value) -> list:
    return value if isinstance(value, list) else [value] if value else []


def armor_plates(model: dict) -> dict:
    """Épaisseur nominale maximale des plaques principales (acier ; le composite n'est pas compté)."""
    found = {}

    def walk(node):
        for key, value in node.items():
            if isinstance(value, dict):
                thickness = value.get("armorThickness")
                if isinstance(thickness, (int, float)):
                    found[key] = max(found.get(key, 0), thickness)
                walk(value)

    walk(model.get("DamageParts") or {})
    return {name: max((found[k] for k in keys if k in found), default=None) for name, keys in ARMOR.items()}


def top_speeds(model: dict):
    """(avant, arrière) en km/h d'après le régime maximal et les rapports de boîte."""
    try:
        physics = model["VehiclePhys"]
        mechanics, rpm = physics["mechanics"], physics["engine"]["maxRPM"]
        ratios = mechanics["gearRatios"]
        ratios = ratios["ratio"] if isinstance(ratios, dict) else ratios
        final = mechanics["mainGearRatio"] * mechanics["sideGearRatio"]
        wheel = 2 * math.pi * mechanics["driveGearRadius"]

        def speed(gear):
            return rpm / (gear * final) * wheel * 60 / 1000

        forward = [r for r in ratios if r > 0]
        backward = [-r for r in ratios if r < 0]
        return (speed(min(forward)) if forward else None), (speed(min(backward)) if backward else None)
    except (KeyError, TypeError, ZeroDivisionError):
        return None, None


def shells(weapon: dict, modifications: set) -> list:
    """Obus du canon disponibles sur ce véhicule : [{id, type, caliber, speed, bullet}]."""
    groups = [("default", weapon)]
    groups += [(name, value) for name, value in weapon.items()
               if isinstance(value, dict) and "bullet" in value and name in modifications]
    found, seen = [], set()
    for name, group in groups:
        for bullet in as_list(group.get("bullet")):
            if not isinstance(bullet, dict):
                continue
            label = bullet.get("bulletName") or (name if name != "default" else bullet.get("bulletType", name))
            key = (bullet.get("bulletType"), bullet.get("mass"), bullet.get("speed"))
            if key in seen:
                continue
            seen.add(key)
            found.append({"id": str(label), "type": str(bullet.get("bulletType", "")),
                          "caliber": 1000 * (bullet.get("caliber") or 0), "speed": bullet.get("speed"),
                          "bullet": bullet})
    return found


def _ground(unit: str, cost: dict) -> dict:
    model = _get(f"gamedata/units/tankmodels/{unit.lower()}.blkx")
    physics = model.get("VehiclePhys", {})
    mass = (physics.get("Mass") or {}).get("TakeOff")
    power = (physics.get("engine") or {}).get("horsePowers")
    forward, backward = top_speeds(model)
    turret = cost.get("turretSpeed") or [None]
    values = {"mass": mass / 1000 if mass else None, "power": power,
              "power_ratio": power / (mass / 1000) if power and mass else None,
              "speed": forward, "reverse": backward, "traverse": turret[0],
              "crew": cost.get("crewTotalCount")}
    ammunition, plates = [], armor_plates(model)
    weapons = as_list((model.get("commonWeapons") or {}).get("Weapon"))
    main = next((w for w in weapons if w.get("trigger") == "gunner0" and "dummy" not in w.get("blk", "")), None)
    if main:
        gun = game_file(main["blk"])
        ammunition = shells(gun, set(model.get("modifications") or {}))
        reload = cost.get("reloadTime_cannon")
        if not reload and main.get("shotFreq"):
            reload = 1 / main["shotFreq"]
        values.update(caliber=ammunition[0]["caliber"] if ammunition else None, reload=reload,
                      rate=60 / reload if reload else None)
    return {"values": {**values, **plates}, "shells": ammunition, "guns": []}


def _air(unit: str) -> dict:
    model = _get(f"gamedata/flightmodels/{unit.lower()}.blkx")
    flight = game_file("gamedata/flightmodels/" + (model.get("fmFile") or f"fm/{unit}.blk"))
    mass = flight.get("Mass") or {}
    values = {"vne": flight.get("Vne"), "mach": flight.get("VneMach"),
              "mass": mass["EmptyMass"] / 1000 if mass.get("EmptyMass") else None,
              "fuel": mass.get("MaxFuelMass0"), "crew": flight.get("Crew")}
    common = model.get("commonWeapons") or {}
    slots = as_list((model.get("WeaponSlots") or {}).get("WeaponSlot"))
    named = {(slot.get("index"), preset.get("name")): as_list(preset.get("Weapon"))
             for slot in slots for preset in as_list(slot.get("WeaponPreset"))}
    entries = []
    for entry in as_list(common.get("Weapon")):    # arme directe ou renvoi vers un emplacement
        entries += [entry] if "blk" in entry else named.get((entry.get("slot"), entry.get("preset")), [])
    if not entries:                                # armement décrit dans un préréglage à part
        presets = as_list((model.get("weapon_presets") or {}).get("preset"))
        entries = as_list(game_file(presets[0]["blk"]).get("Weapon")) if presets else []
    counted = {}
    for entry in entries:
        blk = entry.get("blk", "")
        if blk and "dummy" not in blk and entry.get("trigger") in (
                "machine gun", "cannon", "additional gun", "gunner0", "mgun"):
            counted[blk] = counted.get(blk, 0) + 1
    guns = []
    for blk, count in counted.items():
        gun = game_file(blk)
        bullet = (as_list(gun.get("bullet")) or [{}])[0]
        name = blk.rsplit("/", 1)[-1].removesuffix(".blk").removeprefix("cannon").removeprefix("gun")
        guns.append({"name": name, "count": count, "caliber": 1000 * (bullet.get("caliber") or 0),
                     "rate": 60 * gun["shotFreq"] if gun.get("shotFreq") else None})
    return {"values": values, "shells": [], "guns": guns}


def _ship(unit: str, cost: dict) -> dict:
    model = _get(f"gamedata/units/ships/{unit.lower()}.blkx")
    physics = model.get("ShipPhys") or {}
    engines, mass = physics.get("engines") or {}, (physics.get("mass") or {}).get("Empty")
    shop = cost.get("Shop") or {}
    values = {"mass": mass / 1000 if mass else None, "power": engines.get("horsePowers"),
              "speed": 3.6 * engines["maxSpeed"] if engines.get("maxSpeed") else None,
              "reverse": 3.6 * engines["maxReverseSpeed"] if engines.get("maxReverseSpeed") else None,
              "crew": cost.get("crewTotalCount"), "hull_plate": shop.get("hullThickness"),
              "superstructure": shop.get("superstructureThickness")}
    ammunition = []
    weapons = as_list((model.get("commonWeapons") or {}).get("Weapon"))
    main = next((w for w in weapons if w.get("trigger") == "gunner0"), None)
    if main:
        ammunition = shells(game_file(main["blk"]), set(model.get("modifications") or {}))
        name = main["blk"].rsplit("/", 1)[-1].lower().removesuffix(".blk")
        reload = next((v for k, v in cost.items() if k.lower() == f"shipmaincaliberreloadtime_{name}"), None)
        values.update(caliber=ammunition[0]["caliber"] if ammunition else None, reload=reload,
                      rate=60 / reload if reload else None)
    return {"values": values, "shells": ammunition, "guns": []}


def load(unit: str, branch: str) -> dict:
    """{"values": {clé: nombre ou None}, "shells": [...], "guns": [...]} (accès réseau)."""
    if branch in ("aviation", "helicopters"):
        return _air(unit)
    cost = _wpcost().get(unit, {})
    return _ground(unit, cost) if branch == "army" else _ship(unit, cost)


def delta_text(first, second, digits: int, unit: str = "") -> str:
    """Écart B − A avec son signe (« +4.5 km/h ») ; « = » s'il n'y en a pas, « — » si une valeur manque."""
    if first is None or second is None:
        return "—"
    diff = round(second, digits) - round(first, digits)     # écart entre valeurs telles qu'affichées
    if round(diff, digits) == 0:
        return "="
    text = f"{diff:+.{digits}f}" if digits else f"{diff:+,.0f}".replace(",", " ")
    return f"{text} {unit}".strip()
