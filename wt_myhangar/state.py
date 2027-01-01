"""Données de l'utilisateur (garage, réglages, suivis) dans un seul fichier JSON."""
import json

from .config import DATA_DIR
from .net import atomic_write

DEFAULTS = {
    "language": "en",
    "accent": "orange",
    "background": False,     # la fermeture de la fenêtre garde l'application active en arrière-plan
    "tray": False,           # icône dans la zone de notification (avec l'arrière-plan)
    "text_size": 100,        # taille du texte, en % de celle du système
    "scheme": "system",      # thème : system, light ou dark
    "notify": True,          # notifications du bureau (actualités, changement d'estimation)
    "news_seen": None,       # identifiants d'actualités déjà vues ; None = première utilisation
    "next_seen": "",         # dernière estimation de la prochaine mise à jour
    "check_updates": True,   # vérifier les nouvelles versions de l'application
    "update_seen": "",       # dernière version déjà signalée par une notification
    "detected_seen": [],     # sorties et devblogs détectés déjà signalés (« 2.65:release »)
    "auto_scan": True,       # relit le dossier de replays toutes les quelques minutes
    "save_squadmates": False,
    "sights_account": "",    # dossier `production` du compte dont on installe les viseurs (si plusieurs)
    "mod_alerts": True,      # notification si le mod de langue installé a une mise à jour
    "mods_seen": [],         # versions déjà signalées (« wthlm|1.21.00 »)
    "sale_alerts": True,     # notification quelques jours avant une solde attendue
    "sales_seen": [],        # soldes déjà signalées (« new-year|store|2027 »)
    "weekly_recap": True,    # récapitulatif de la semaine, le dimanche
    "recap_seen": "",        # semaine ISO déjà récapitulée (« 2026-W51 »)
    "mode": 1,               # 0 = arcade, 1 = réaliste, 2 = simulateur
    "owned": [],             # identifiants des véhicules possédés
    "grind": {"nation": "germany", "branch": "army", "target": "", "hours_per_day": 2.0,
              "premium": False, "rp_per_battle": 0, "minutes": 0,
              "progress": {},
              "compare": {"a": {"nation": "germany", "branch": "army", "target": ""},
                          "b": {"nation": "usa", "branch": "army", "target": ""}}},      # RP déjà gagnés par véhicule en cours de recherche
    "grind_log": [],         # relevés des RP gagnés par véhicule : {vehicle, date, rp}
    "battlepass": {},        # calculateur : saison, niveau, points, connexions, pass, objectif
    "trackers": [],          # événements et battle pass suivis
    "squadron": {"weekly": 0, "progress": {}},
    "roster": {},            # derniers choix de l'onglet Roster
    "filters": {},           # derniers filtres de chaque onglet : {onglet: {nom: choix}}
    "favorites": [],         # onglets épinglés en haut de la barre latérale
    "collapsed": [],         # catégories repliées de la barre latérale
    "history_filters": {},   # derniers filtres et tri de Battle History
    "lineup_names": {},      # noms donnés aux alignements des replays : {clé: nom}
    "changes_filters": {},   # derniers filtres de l'onglet Changements de BR
    "game_dir": "",          # dossier du jeu choisi à la main ("" = détection automatique)
    "br_watch": {},          # instantané des BR et changements vus d'une version à l'autre
    "lineups": [],           # lineups enregistrés
    "lfg": {},               # derniers choix de l'annonce « recherche d'escouade »
}


class State:
    def __init__(self, path=None):
        self.path = path or DATA_DIR / "state.json"
        self.data = json.loads(json.dumps(DEFAULTS))
        self.fresh = not self.path.exists()          # tout premier lancement : on propose l'assistant
        if self.path.exists():
            try:
                saved = json.loads(self.path.read_text(encoding="utf-8"))
            except (ValueError, OSError):
                # Fichier illisible : on le met de côté au lieu de l'écraser.
                self.path.replace(self.path.with_suffix(".json.bak"))
            else:
                for key, value in saved.items():
                    if isinstance(value, dict) and isinstance(self.data.get(key), dict):
                        self.data[key].update(value)
                    else:
                        self.data[key] = value

    def __getitem__(self, key):
        return self.data[key]

    def __setitem__(self, key, value):
        self.data[key] = value
        self.save()

    @property
    def owned(self) -> set:
        return set(self.data["owned"])

    def set_owned(self, vehicle_id: str, owned: bool) -> None:
        current = self.owned
        (current.add if owned else current.discard)(vehicle_id)
        self["owned"] = sorted(current)

    def save(self) -> None:
        atomic_write(self.path, json.dumps(self.data, ensure_ascii=False, indent=1).encode())
