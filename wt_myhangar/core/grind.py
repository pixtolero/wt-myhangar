"""Chemin de recherche le moins coûteux vers un véhicule.

Il faut (1) toute la chaîne de prérequis de la cible et (2), pour chaque rang
inférieur, assez de véhicules possédés pour ouvrir le rang suivant. Les
prérequis forment une forêt : un programme dynamique sur cette forêt trouve la
solution exacte au minimum de RP (puis de Silver Lions).
"""
import datetime as dt
import math
from dataclasses import dataclass, field


@dataclass
class Step:
    vehicle: object
    battles: float
    rp_per_battle: float
    factor: float        # multiplicateur dû à l'écart de rang
    remaining: int = 0   # RP restant à gagner (le coût moins ce qui est déjà acquis)


@dataclass
class Plan:
    steps: list = field(default_factory=list)
    rp: int = 0
    sl: int = 0
    battles: float = 0
    hours: float = 0
    missing_ranks: dict = field(default_factory=dict)   # rang -> véhicules introuvables


def _chain(data, vehicle, owned):
    chain, seen = [], set()
    while vehicle and vehicle.id not in owned and vehicle.id not in seen:
        seen.add(vehicle.id)
        chain.append(vehicle)
        vehicle = data.vehicles.get(vehicle.parent)
    return chain[::-1]


def select(data, target, owned) -> tuple[list, dict]:
    """Véhicules à acquérir, et les prérequis de rang impossibles à satisfaire."""
    tree = data.tree(target.nation, target.branch)
    owned = set(owned) | {v.id for v in tree if v.reserve}
    if target.id in owned:
        return [], {}
    forced = _chain(data, target, owned)
    have = owned | {v.id for v in forced}

    deficit = []
    for rank in range(1, target.rank):
        count = sum(1 for v in tree if v.rank == rank and v.id in have)
        deficit.append(max(0, data.needed(target.nation, target.branch, rank) - count))

    # Candidats : véhicules de l'arbre non encore prévus, rang inférieur ou égal à la cible.
    candidates = {v.id: v for v in tree
                  if v.kind == "tree" and v.id not in have and v.rank <= target.rank and v.id != target.id}
    children, roots = {}, []
    for v in candidates.values():
        if v.parent in candidates:
            children.setdefault(v.parent, []).append(v)
        elif not v.parent or v.parent in have or v.parent not in data.vehicles:
            roots.append(v)
        # sinon le prérequis n'est pas recherchable : le véhicule est ignoré

    order, after = [], []      # parcours préfixe et index qui suit chaque sous-arbre

    def visit(v):
        index = len(order)
        order.append(v)
        after.append(0)
        for child in children.get(v.id, []):
            visit(child)
        after[index] = len(order)

    for root in roots:
        visit(root)

    # table[i] : {contribution plafonnée par rang: (rp, sl, liste chaînée des choix)}
    zero = (0,) * len(deficit)
    table = [None] * (len(order) + 1)
    table[len(order)] = {zero: (0, 0, None)}
    for i in range(len(order) - 1, -1, -1):
        v = order[i]
        best = dict(table[after[i]])                     # ignorer v et ses descendants
        slot = v.rank - 1 if v.rank < target.rank else None
        for counts, (rp, sl, chosen) in table[i + 1].items():
            if slot is not None and counts[slot] < deficit[slot]:
                counts = counts[:slot] + (counts[slot] + 1,) + counts[slot + 1:]
            option = (rp + v.rp, sl + v.sl, (v, chosen))
            if counts not in best or option[:2] < best[counts][:2]:
                best[counts] = option
        table[i] = best

    reached = table[0]
    goal = tuple(deficit)
    if goal not in reached:            # arbre incomplet : on s'en approche au maximum
        goal = max(reached, key=lambda c: (sum(c), -reached[c][0]))
    chosen, node = [], reached[goal][2]
    while node:
        chosen.append(node[0])
        node = node[1]
    missing = {rank + 1: need - got for rank, (need, got) in enumerate(zip(deficit, goal)) if need > got}
    return forced + chosen, missing


def schedule(vehicles: list, done: set) -> list:
    """Ordre de recherche : prérequis d'abord, puis rang croissant et coût croissant."""
    pending = {v.id: v for v in vehicles}
    ordered = []
    while pending:
        ready = [v for v in pending.values() if v.parent not in pending]
        if not ready:
            ready = list(pending.values())
        pick = min(ready, key=lambda v: (v.rank, v.rp, v.order))
        ordered.append(pick)
        del pending[pick.id]
    return ordered


def plan(data, target_id: str, owned, rp_for_rank, minutes: float, progress=None) -> Plan:
    """`rp_for_rank(rang)` : RP moyens d'une partie jouée avec un véhicule de ce rang.

    `progress` : {véhicule: RP déjà gagnés}."""
    progress = progress or {}
    target = data.vehicles[target_id]
    owned = set(owned)
    chosen, missing = select(data, target, owned)
    result = Plan(missing_ranks=missing)
    tree = data.tree(target.nation, target.branch)
    # Sans aucun véhicule dans la branche (hélicoptères : on débute au rang V),
    # on part du rang le plus bas de l'arbre.
    best_rank = max([v.rank for v in tree if v.id in owned or v.reserve]
                    or [min(v.rank for v in tree)])
    for v in schedule(chosen, owned):
        # On suppose que le joueur utilise toujours son véhicule de plus haut rang.
        factor = data.research_factor(v.rank, best_rank)
        rp_per_battle = max(1.0, rp_for_rank(best_rank) * factor)
        remaining = max(0, v.rp - int(progress.get(v.id, 0)))
        battles = remaining / rp_per_battle
        result.steps.append(Step(v, battles, rp_per_battle, factor, remaining))
        result.rp += remaining
        result.sl += v.sl
        result.battles += battles
        best_rank = max(best_rank, v.rank)
    result.hours = result.battles * minutes / 60
    return result


def with_prerequisites(data, ids) -> set:
    """Posséder un véhicule de l'arbre implique d'avoir ceux qui le précèdent."""
    result = set()
    for unit in ids:
        result.update(v.id for v in _chain(data, data.vehicles.get(unit), result))
    return result


def finish_date(plan, hours_per_day: float, today: dt.date) -> dt.date | None:
    """Date de fin estimée, ou None quand il n'y a rien à rechercher."""
    if not plan.steps or hours_per_day <= 0:
        return None
    days = math.ceil(plan.hours / hours_per_day)
    return today + dt.timedelta(days=min(days, 36500))


def log_progress(log: list, vehicle: str, rp: int, day: dt.date, keep: int = 3000) -> list:
    """Journal des RP gagnés : un relevé par véhicule et par jour (le dernier remplace le précédent)."""
    day_text = day.isoformat()
    result = [e for e in log if not (e.get("vehicle") == vehicle and e.get("date") == day_text)]
    if rp > 0:
        result.append({"vehicle": vehicle, "date": day_text, "rp": int(rp)})
    return sorted(result, key=lambda e: (e["date"], e["vehicle"]))[-keep:]


def history(log: list, vehicle: str) -> list:
    """[(date, RP)] d'un véhicule, du plus ancien au plus récent."""
    found = []
    for entry in log:
        try:
            if entry["vehicle"] == vehicle:
                found.append((dt.date.fromisoformat(entry["date"]), int(entry["rp"])))
        except (KeyError, ValueError, TypeError):
            continue
    return sorted(found)


def progress_series(points: list, total: int, per_day: float, today: dt.date, horizon: int = 365) -> list:
    """[(jour, réel, prévu)] : le réel relie les relevés, le prévu prolonge le dernier au rythme `per_day`.

    Une valeur absente est None (pas de réel après le dernier relevé, pas de prévu avant)."""
    if not points or total <= 0:
        return []
    start, (last_day, last_rp) = points[0][0], points[-1]
    remaining = max(0, total - last_rp)
    ahead = math.ceil(remaining / per_day) if per_day > 0 and remaining else 0
    end = max(today, last_day + dt.timedelta(days=min(ahead, horizon)))
    series, index = [], 0
    for offset in range((end - start).days + 1):
        day = start + dt.timedelta(days=offset)
        actual = projected = None
        if day <= last_day:
            while index + 1 < len(points) and points[index + 1][0] <= day:
                index += 1
            (d0, v0), (d1, v1) = points[index], points[min(index + 1, len(points) - 1)]
            span = (d1 - d0).days
            actual = v0 if span <= 0 or day <= d0 else v0 + (v1 - v0) * (day - d0).days / span
        if day >= last_day:
            projected = min(total, last_rp + per_day * (day - last_day).days)
        series.append((day, actual, projected))
    return series
