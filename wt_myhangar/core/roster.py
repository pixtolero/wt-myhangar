"""Propositions de lineups : on pioche dans les véhicules possédés d'une plage de BR."""

GROUPS = {"ground": ("army",), "air": ("aviation", "helicopters"), "naval": ("ships", "boats")}
# Ordre dans lequel on distribue les classes : chaque tour prend le meilleur véhicule restant de la classe.
PATTERNS = {
    "ground": ("tank", "tank_destroyer", "heavy_tank", "SPAA", "tank", "tank_destroyer", "tank", "heavy_tank",
               "SPAA", "tank", "tank_destroyer"),
    "air": ("fighter", "fighter", "assault", "bomber", "fighter", "assault", "helicopter", "fighter", "bomber",
            "assault", "fighter"),
    "naval": ("destroyer", "cruiser", "gun_boat", "torpedo_boat", "destroyer", "cruiser", "torpedo_gun_boat",
              "submarine_chaser", "destroyer", "cruiser", "gun_boat"),
}
MAX_SPREAD = 1.0
MAX_SLOTS = 11


def candidates(data, owned, nation, group, mode, top, include_unowned=False) -> list:
    """Véhicules utilisables : de la nation et du groupe, dans [top − 1.0 ; top]."""
    low = round(top - MAX_SPREAD, 1)
    found = []
    for v in data.vehicles.values():
        if v.nation != nation or v.branch not in GROUPS[group] or not low <= v.br[mode] <= top:
            continue
        # Les véhicules premium, d'événement ou d'escadron ne sont jamais proposés s'ils ne sont pas possédés.
        if v.id in owned or (include_unowned and v.kind == "tree" and not v.reserve):
            found.append(v)
        elif v.reserve:
            found.append(v)
    return found


def suggest(data, owned, nation, group, mode, top, slots=8, include_unowned=False) -> list:
    pool = candidates(data, owned, nation, group, mode, top, include_unowned)
    by_class = {}
    for v in sorted(pool, key=lambda v: (-v.br[mode], -v.rank, v.order)):
        by_class.setdefault(v.cls, []).append(v)
    chosen = []
    for cls in PATTERNS[group] * 3:
        if len(chosen) >= min(slots, MAX_SLOTS):
            break
        if by_class.get(cls):
            chosen.append(by_class[cls].pop(0))
    # Classes absentes du schéma : on complète avec ce qui reste de mieux.
    rest = sorted((v for items in by_class.values() for v in items), key=lambda v: (-v.br[mode], -v.rank))
    chosen += rest[:max(0, min(slots, MAX_SLOTS) - len(chosen))]
    return sorted(chosen, key=lambda v: (-v.br[mode], v.cls))


def spread(vehicles: list, mode: int) -> float:
    brs = [v.br[mode] for v in vehicles]
    return round(max(brs) - min(brs), 1) if brs else 0.0
