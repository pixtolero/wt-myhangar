"""Sessions de jeu : des combats consécutifs dont les débuts sont espacés d'au plus 90 minutes.

Le replay ne donne que l'heure de début d'un combat. Les sessions sont calculées sur tous les combats du compte,
pour qu'un filtre (nation, carte…) ne coupe pas une session en deux ; les filtres ne servent qu'ensuite à choisir
quels combats d'une session on étudie.
"""
from . import matchmaking

GAP = 90 * 60            # secondes entre deux débuts de combat au-delà desquelles une nouvelle session commence
STAGES = ((1, 3), (4, 6), (7, 9), (10, 10 ** 6))      # rangs de combat dans la session (de 1) regroupés pour la fatigue
MIN_STAGE = 3            # combats minimum pour qu'un palier soit affiché


def tag(battles: list, gap: int = GAP) -> dict:
    """{identifiant de combat : (numéro de session, rang dans la session à partir de 1)}."""
    result, session, rank, last = {}, 0, 0, None
    for battle in sorted(battles, key=lambda b: b["time"]):
        if last is None or battle["time"] - last > gap:
            session, rank = session + 1, 0
        rank += 1
        last = battle["time"]
        result[battle["session"]] = (session, rank)
    return result


def groups(shown: list, tags: dict) -> list:
    """[(numéro, combats)] des sessions qui ont au moins un combat parmi `shown`, de la plus récente à la plus ancienne."""
    found = {}
    for battle in shown:
        if battle["session"] in tags:
            found.setdefault(tags[battle["session"]][0], []).append(battle)
    return [(n, sorted(found[n], key=lambda b: b["time"])) for n in sorted(found, reverse=True)]


def overview(shown: list, tags: dict) -> dict:
    parts = [battles for _n, battles in groups(shown, tags)]
    if not parts:
        return {"count": 0}
    spans = [part[-1]["time"] - part[0]["time"] for part in parts]
    longest = max(parts, key=len)
    return {"count": len(parts), "average": sum(map(len, parts)) / len(parts), "most": len(longest),
            "longest": max(spans), "typical": sum(spans) / len(spans)}


def by_stage(shown: list, tags: dict) -> list:
    """[((de, à), résumé)] selon le rang du combat dans sa session ; les paliers trop maigres sont omis."""
    rows = []
    for low, high in STAGES:
        part = [b for b in shown if b["session"] in tags and low <= tags[b["session"]][1] <= high]
        if len(part) >= MIN_STAGE:
            rows.append(((low, high), matchmaking.summary(part)))
    return rows
