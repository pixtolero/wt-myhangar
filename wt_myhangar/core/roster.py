"""Propositions de lineups : on pioche dans les véhicules possédés d'une plage de BR."""
import random
from dataclasses import replace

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
PLANES_PER_SLOTS = 4        # batailles combinées : au plus un avion par tranche de 4 emplacements


def is_plane(v, group) -> bool:
    """Un avion dans un alignement terrestre ou naval (bataille combinée)."""
    return group != "air" and v.branch in GROUPS["air"]


def plane_cap(slots) -> int:
    return min(slots, MAX_SLOTS) // PLANES_PER_SLOTS


def candidates(data, owned, nation, group, mode, top, include_unowned=False, sources=SOURCES,
               planes=False) -> list:
    """Véhicules utilisables : de la nation et du groupe, dans [top − 1.0 ; top].

    `sources` limite les types de véhicules proposés (arbre, premium, événement/pack, escadron).
    `planes` ajoute, aux alignements terrestres et navals, les avions qui ont un BR de bataille combinée ;
    ils sont renvoyés avec ce BR à la place du BR aérien."""
    low = round(top - MAX_SPREAD, 1)
    found = []
    combined = {"ground": "ground_br", "naval": "naval_br"}.get(group)
    for v in data.vehicles.values():
        if v.nation != nation:
            continue
        if planes and combined and v.branch in GROUPS["air"]:
            special = getattr(v, combined)
            if special and low <= special[mode] <= top:
                v = replace(v, br=list(special))
            else:
                continue
        elif v.branch not in GROUPS[group] or not low <= v.br[mode] <= top:
            continue
        if v.kind not in sources:
            continue
        # Les véhicules premium, d'événement ou d'escadron ne sont jamais proposés s'ils ne sont pas possédés.
        if v.id in owned or (include_unowned and v.kind == "tree" and not v.reserve):
            found.append(v)
        elif v.reserve:
            found.append(v)
    return found


def suggest(data, owned, nation, group, mode, top, slots=8, include_unowned=False, sources=SOURCES,
            planes=False) -> list:
    pool = candidates(data, owned, nation, group, mode, top, include_unowned, sources, planes)
    flying = sorted((v for v in pool if is_plane(v, group)), key=lambda v: (-v.br[mode], -v.rank, v.order))
    flying = flying[:plane_cap(slots)]
    pool = [v for v in pool if not is_plane(v, group)]
    slots = min(slots, MAX_SLOTS) - len(flying)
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
    chosen += rest[:max(0, slots - len(chosen))]
    return sorted(chosen + flying, key=lambda v: (-v.br[mode], v.cls))


def classes(data, group, planes=False) -> list:
    """Types de véhicules existant dans une branche, dans l'ordre du schéma de distribution."""
    present = {v.cls for v in data.vehicles.values() if v.branch in GROUPS[group]}
    if planes and group != "air":
        present |= {v.cls for v in data.vehicles.values() if v.branch in GROUPS["air"]
                    and getattr(v, "ground_br" if group == "ground" else "naval_br")}
    order = {cls: i for i, cls in enumerate(dict.fromkeys(PATTERNS[group] + PATTERNS["air"]))}
    return sorted(present, key=lambda cls: (order.get(cls, len(order)), cls))


def roll(data, owned, nation, group, mode, top, slots=8, include_unowned=False, cls="", rng=random,
         sources=SOURCES, planes=False) -> list:
    """Tirage au sort d'un lineup valide : même plage de BR (écart ≤ 1.0) que `suggest`, mais au hasard.

    Sans `cls`, on suit le schéma de classes pour garder un lineup varié ; avec `cls`, on ne tire que ce type."""
    pool = [v for v in candidates(data, owned, nation, group, mode, top, include_unowned, sources, planes)
            if not cls or v.cls == cls]
    size = min(slots, MAX_SLOTS)
    if not pool or size < 1:
        return []
    flying = [v for v in pool if is_plane(v, group)]
    pool = [v for v in pool if not is_plane(v, group)]
    if not pool:                              # seulement des avions (filtre de type « avion »)
        return sorted(rng.sample(flying, min(len(flying), size)), key=lambda v: (-v.br[mode], v.cls))
    cap = min(plane_cap(size), len(flying))
    flying = rng.sample(flying, rng.randint(1, cap)) if cap else []
    size -= len(flying)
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
    return sorted(chosen + flying, key=lambda v: (-v.br[mode], v.cls))


def roll_one(data, owned, nation, group, mode, top, include_unowned=False, cls="", rng=random,
             sources=SOURCES, planes=False) -> list:
    """Un seul véhicule tiré au hasard dans la plage (liste vide si rien n'est disponible)."""
    pool = [v for v in candidates(data, owned, nation, group, mode, top, include_unowned, sources, planes)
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
