"""Propositions de lineups : on pioche dans les véhicules possédés d'une plage de BR."""
import random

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
SOURCES = ("tree", "premium", "special", "squadron")     # clés de `gamedata.KINDS`
MAX_SPREAD = 1.0
MAX_SLOTS = 11


def candidates(data, owned, nation, group, mode, top, include_unowned=False, sources=SOURCES) -> list:
    """Véhicules utilisables : de la nation et du groupe, dans [top − 1.0 ; top].

    `sources` limite les types de véhicules proposés (arbre, premium, événement/pack, escadron)."""
    low = round(top - MAX_SPREAD, 1)
    found = []
    for v in data.vehicles.values():
        if v.nation != nation or v.branch not in GROUPS[group] or not low <= v.br[mode] <= top:
            continue
        if v.kind not in sources:
            continue
        # Les véhicules premium, d'événement ou d'escadron ne sont jamais proposés s'ils ne sont pas possédés.
        if v.id in owned or (include_unowned and v.kind == "tree" and not v.reserve):
            found.append(v)
        elif v.reserve:
            found.append(v)
    return found


def suggest(data, owned, nation, group, mode, top, slots=8, include_unowned=False, sources=SOURCES) -> list:
    pool = candidates(data, owned, nation, group, mode, top, include_unowned, sources)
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


def classes(data, group) -> list:
    """Types de véhicules existant dans une branche, dans l'ordre du schéma de distribution."""
    present = {v.cls for v in data.vehicles.values() if v.branch in GROUPS[group]}
    order = {cls: i for i, cls in enumerate(dict.fromkeys(PATTERNS[group]))}
    return sorted(present, key=lambda cls: (order.get(cls, len(order)), cls))


def roll(data, owned, nation, group, mode, top, slots=8, include_unowned=False, cls="", rng=random,
         sources=SOURCES) -> list:
    """Tirage au sort d'un lineup valide : même plage de BR (écart ≤ 1.0) que `suggest`, mais au hasard.

    Sans `cls`, on suit le schéma de classes pour garder un lineup varié ; avec `cls`, on ne tire que ce type."""
    pool = [v for v in candidates(data, owned, nation, group, mode, top, include_unowned, sources)
            if not cls or v.cls == cls]
    size = min(slots, MAX_SLOTS)
    if not pool or size < 1:
        return []
    if cls:
        chosen = rng.sample(pool, min(size, len(pool)))
    else:
        by_class = {}
        for v in pool:
            by_class.setdefault(v.cls, []).append(v)
        for items in by_class.values():
            rng.shuffle(items)
        chosen = []
        for wanted in PATTERNS[group] * 3:
            if len(chosen) >= size:
                break
            if by_class.get(wanted):
                chosen.append(by_class[wanted].pop())
        rest = [v for items in by_class.values() for v in items]
        rng.shuffle(rest)
        chosen += rest[:max(0, size - len(chosen))]
    return sorted(chosen, key=lambda v: (-v.br[mode], v.cls))


def roll_one(data, owned, nation, group, mode, top, include_unowned=False, cls="", rng=random,
             sources=SOURCES) -> list:
    """Un seul véhicule tiré au hasard dans la plage (liste vide si rien n'est disponible)."""
    pool = [v for v in candidates(data, owned, nation, group, mode, top, include_unowned, sources)
            if not cls or v.cls == cls]
    return [rng.choice(pool)] if pool else []


def unused(data, owned, lineups, seen, mode, nation="", group="") -> list:
    """Véhicules possédés qui ne sont dans aucun alignement enregistré : [(véhicule, jamais vu en replay)].

    `seen` : identifiants vus dans les alignements des replays ; ceux qui n'y sont jamais viennent en premier."""
    used = {unit for lineup in lineups for unit in lineup.get("vehicles", [])}
    found = [v for unit in owned if (v := data.vehicles.get(unit)) and unit not in used
             and (not nation or v.nation == nation) and (not group or v.branch in GROUPS[group])]
    found.sort(key=lambda v: (v.id in seen, -v.br[mode], v.name))
    return [(v, v.id not in seen) for v in found]


def spread(vehicles: list, mode: int) -> float:
    brs = [v.br[mode] for v in vehicles]
    return round(max(brs) - min(brs), 1) if brs else 0.0
