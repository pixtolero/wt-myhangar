"""Annonce « recherche d'escouade » à coller dans Discord ou le chat du jeu."""
from ..gamedata import MODES, NATIONS
from ..i18n import N_, tr_in

BRANCHES = {"ground": N_("Ground"), "air": N_("Aviation"), "naval": N_("Naval")}
GOALS = {"mates": N_("Teammates"), "squadron": N_("Squadron to join"), "members": N_("Members for my squadron")}


def message(code: str, goal: str, nation: str, branch: str, br: float, mode: int,
            places: int = 1, when: str = "", voice: bool = False, note: str = "") -> str:
    values = {"nation": tr_in(code, NATIONS[nation]), "branch": tr_in(code, BRANCHES[branch]),
              "br": f"{br:.1f}", "mode": tr_in(code, MODES[mode]), "n": places}
    opening = {"mates": N_("Looking for teammates ({n})"),
               "squadron": N_("Looking for a squadron"),
               "members": N_("Our squadron is recruiting ({n})")}[goal]
    parts = [tr_in(code, opening, **values), tr_in(code, "{nation} · {branch} · BR {br} · {mode}", **values)]
    if when.strip():
        parts.append(tr_in(code, "When: {when}", when=when.strip()))
    parts.append(tr_in(code, "Voice chat required") if voice else tr_in(code, "Voice chat optional"))
    if note.strip():
        parts.append(note.strip())
    return " | ".join(parts)
