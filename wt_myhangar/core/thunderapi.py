"""Source facultative : ThunderAPI (https://thunderapi.mahoyoshino.hu), service non officiel d'un seul auteur.

On ne lui demande que le numéro de version du serveur de dev, sans compte et sans rien envoyer sur l'utilisateur.
Toute panne ou réponse inattendue donne `None` : l'appli fonctionne pareil sans cette source.
"""
import re

from .. import net

BASE = "https://thunderapi.mahoyoshino.hu/v1"
VERSION = re.compile(r"^\d+\.\d+(\.\d+){0,2}$")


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
