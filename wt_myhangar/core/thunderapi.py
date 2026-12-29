"""Source facultative : ThunderAPI (https://thunderapi.mahoyoshino.hu), service non officiel d'un seul auteur.

On n'utilise que ses points d'accès publics, sans compte : jamais de jeton, donc jamais d'identifiants Gaijin.
Toute panne ou réponse inattendue donne `None` : l'appli fonctionne pareil sans cette source.
"""
import json
import re

from .. import net

BASE = "https://thunderapi.mahoyoshino.hu/v1"
MODES = ("arcade", "realistic", "simulator")          # même ordre que [AB, RB, SB] dans les données du jeu
UNIT_ID = re.compile(r"^[A-Za-z0-9_.\-]{1,80}$")
VERSION = re.compile(r"^\d+\.\d+(\.\d+){0,2}$")


def number(value):
    """Nombre positif, sinon None (null, texte, booléen…)."""
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0 else None


def economy(unit: str, mode: int):
    """Économie d'un véhicule dans un mode (0 AB, 1 RB, 2 SB) : dict de valeurs présentes, ou None si indisponible."""
    if not UNIT_ID.match(unit or "") or mode not in (0, 1, 2):
        return None
    try:
        raw = json.loads(net.fetch(f"{BASE}/units/{unit}/economy", net.DAY, timeout=10))
    except (net.Unavailable, ValueError):
        return None
    if not isinstance(raw, dict):
        return None
    key = MODES[mode]

    def pick(field):
        part = raw.get(field)
        return number(part.get(key)) if isinstance(part, dict) else None

    found = {"price": number(raw.get("price")), "battle_minutes": pick("battle_time"),
             "repair_cost": pick("repair_cost"), "repair_cost_full": pick("repair_cost_full_upgraded"),
             "repair_hours": pick("repair_time_hrs"), "repair_hours_no_crew": pick("repair_time_hrs_no_crew"),
             "award": pick("avg_award")}
    found = {k: v for k, v in found.items() if v is not None}
    return found or None


def dev_version(branch: str = "dev"):
    """Dernière version du serveur de développement (« 2.63.0.47 »), ou None."""
    try:
        text = net.fetch(f"{BASE}/latestGameVersion?branch={branch}", net.HOUR, timeout=6).decode("utf-8", "replace")
    except net.Unavailable:
        return None
    text = text.strip().strip('"')
    return text if VERSION.match(text) else None


def minor(version):
    """(majeur, mineur) d'un numéro de version, ou None."""
    try:
        major, low = (int(x) for x in version.split(".")[:2])
    except (AttributeError, ValueError):
        return None
    return major, low


def preparing(current, dev):
    """Version annoncée par le serveur de développement quand elle dépasse la version actuelle, sinon None."""
    now, ahead = minor(current), minor(dev)
    if now and ahead and ahead > now:
        return f"{ahead[0]}.{ahead[1]}"
    return None


def break_even(price, net_per_battle):
    """Combats nécessaires pour rembourser le prix d'achat ; None si le véhicule ne rapporte rien."""
    if not price or not net_per_battle or net_per_battle <= 0:
        return None
    return price / net_per_battle
