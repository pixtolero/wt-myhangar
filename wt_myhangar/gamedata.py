"""Construit la base des véhicules à partir du datamine du jeu."""
import csv
import io
import json
import re
from dataclasses import asdict, dataclass, field, replace

from . import i18n, net
from .config import CACHE_DIR, DATAMINE
from .i18n import N_, tr

SCHEMA = 3

NATIONS = {"usa": N_("USA"), "germany": N_("Germany"), "ussr": N_("USSR"), "britain": N_("Great Britain"),
           "japan": N_("Japan"), "china": N_("China"), "italy": N_("Italy"), "france": N_("France"),
           "sweden": N_("Sweden"), "israel": N_("Israel")}
BRANCHES = {"army": N_("Ground"), "aviation": N_("Aviation"), "helicopters": N_("Helicopters"),
            "ships": N_("Bluewater fleet"), "boats": N_("Coastal fleet")}
# Nom de la branche dans les prérequis de rang de rank.blkx
RANK_KEY = {"army": "Tank", "aviation": "Aircraft", "helicopters": "Helicopter",
            "ships": "Ship", "boats": "Boat"}
MODES = (N_("Arcade"), N_("Realistic"), N_("Simulator"))
ROMAN = ("", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX")
KINDS = {"tree": N_("Tech tree"), "premium": N_("Premium"), "squadron": N_("Squadron"), "special": N_("Event / gift")}


@dataclass
class Vehicle:
    id: str
    name: str
    nation: str
    branch: str
    rank: int
    br: list          # [AB, RB, SB]
    kind: str         # clé de KINDS
    cls: str          # unitClass sans le préfixe "exp_"
    rp: int
    sl: int
    ge: int
    parent: str       # véhicule à rechercher avant ("" si aucun)
    column: int
    order: int
    rp_mul: float
    sl_mul: list      # [AB, RB, SB]
    repair: list      # [AB, RB, SB]
    ground_br: list = field(default_factory=list)   # avions : BR en bataille terrestre [AB, RB, SB], vide sinon
    naval_br: list = field(default_factory=list)    # avions : BR en bataille navale [AB, RB, SB], vide sinon

    def fight_br(self, mode: int, group: str = "air") -> float:
        """BR dans le type de bataille d'un alignement : un avion a un BR propre en combat terrestre ou naval."""
        if self.branch in ("aviation", "helicopters"):
            special = {"ground": self.ground_br, "naval": self.naval_br}.get(group)
            if special:
                return special[mode]
        return self.br[mode]

    @property
    def reserve(self) -> bool:
        return self.kind == "tree" and self.rp == 0 and self.sl == 0


def br_from_economic(rank: int) -> float:
    return round(1 + rank // 3 + (0.0, 0.3, 0.7)[rank % 3], 1)


def clean_name(text: str) -> str:
    """Retire les pictogrammes de nation que seule la police du jeu sait dessiner."""
    return re.sub(r"^[^\w(\"'«]+", "", text.replace(" ", " ")).strip()


def parse_names(units_csv: str) -> dict:
    reader = csv.reader(io.StringIO(units_csv), delimiter=";")
    header = next(reader, [])
    columns = {code: header.index(column) for code, (_label, column) in i18n.LANGUAGES.items()
               if column in header}
    names = {code: {} for code in i18n.LANGUAGES}
    for row in reader:
        if row and row[0].endswith("_shop"):
            unit = row[0][:-5]
            english = clean_name(row[1])
            names["en"][unit] = english
            for code, index in columns.items():
                local = clean_name(row[index])
                if local and local != english:       # seuls les écarts sont gardés
                    names[code][unit] = local
    return names


def _shop_entries(column: dict):
    """Aplati une colonne de l'arbre ; les dossiers contiennent leurs véhicules."""
    for key, value in column.items():
        if not isinstance(value, dict):
            continue
        if "rank" in value:
            yield key, value
        else:
            yield from _shop_entries(value)


def _combined(cost: dict, kind: str, economic: list) -> list:
    """BR d'un avion dans les batailles terrestres (« Tank ») ou navales (« Ship ») ; vide s'il n'y en a pas.

    Le jeu ne donne pas toujours les trois modes : ceux qui manquent reprennent le BR aérien."""
    keys = [f"economicRank{kind}{m}" for m in ("Arcade", "Historical", "Simulation")]
    if not any(key in cost for key in keys):
        return []
    return [br_from_economic(cost.get(key, fallback)) for key, fallback in zip(keys, economic)]


def build(wpcost: dict, shop: dict, names: dict) -> list:
    vehicles = []
    for country, branches in shop.items():
        nation = country.removeprefix("country_")
        for branch, tree in branches.items():
            if branch not in BRANCHES:
                continue
            order = 0
            for column_index, column in enumerate(tree.get("range", [])):
                for unit, entry in _shop_entries(column):
                    cost = wpcost.get(unit)
                    if not cost:
                        continue
                    if cost.get("researchType") == "clanVehicle" or entry.get("isClanVehicle"):
                        kind = "squadron"
                    elif cost.get("costGold"):
                        kind = "premium"
                    elif any(k in entry or k in cost for k in ("gift", "event", "showOnlyWhenBought")):
                        kind = "special"
                    else:
                        kind = "tree"
                    economic = [cost.get(f"economicRank{m}", cost.get("economicRank", 0))
                                for m in ("Arcade", "Historical", "Simulation")]
                    vehicles.append(Vehicle(
                        id=unit,
                        name=names.get(unit, unit),
                        nation=nation,
                        branch=branch,
                        rank=cost.get("rank", entry.get("rank", 1)),
                        br=[br_from_economic(e) for e in economic],
                        kind=kind,
                        cls=cost.get("unitClass", "").removeprefix("exp_"),
                        rp=int(cost.get("reqExp", 0)),
                        sl=int(cost.get("value", 0)),
                        ge=int(cost.get("costGold", 0)),
                        parent=cost.get("reqAir", "") if kind == "tree" else "",
                        column=column_index,
                        order=order,
                        rp_mul=cost.get("expMul", 1.0),
                        sl_mul=[cost.get(f"rewardMul{m}", 0) for m in ("Arcade", "Historical", "Simulation")],
                        repair=[cost.get(f"repairCost{m}", 0) for m in ("Arcade", "Historical", "Simulation")],
                        ground_br=_combined(cost, "Tank", economic),
                        naval_br=_combined(cost, "Ship", economic),
                    ))
                    order += 1
    return vehicles


class GameData:
    def __init__(self, version: str, vehicles: list, rank_needs: dict, rank_rules: dict, names: dict | None = None):
        self.names = names or {}        # {langue: {identifiant: nom différent de l'anglais}}
        self.version = version
        self.vehicles = {v.id: v for v in vehicles}
        self.rank_needs = rank_needs    # {nation: {clé: valeur}}
        self.rank_rules = rank_rules    # pénalités de recherche entre rangs

    def rename(self, language: str) -> None:
        """Noms des véhicules dans la langue voulue, l'anglais à défaut."""
        local, english = self.names.get(language, {}), self.names.get("en", {})
        for unit, v in self.vehicles.items():
            v.name = local.get(unit) or english.get(unit) or v.name

    def tree(self, nation: str, branch: str) -> list:
        found = [v for v in self.vehicles.values() if v.nation == nation and v.branch == branch]
        return sorted(found, key=lambda v: v.order)

    def needed(self, nation: str, branch: str, rank: int) -> int:
        """Nombre de véhicules de rang `rank` à posséder pour ouvrir le rang suivant."""
        key = f"needBuyToOpenNextInEra{RANK_KEY[branch]}{rank}"
        return self.rank_needs.get(f"country_{nation}", {}).get(key, 0)

    def research_factor(self, researched_rank: int, used_rank: int) -> float:
        diff = researched_rank - used_rank
        if not diff:
            return 1.0
        side = "Higher" if diff > 0 else "Lower"
        penalty = self.rank_rules.get(f"expPenaltyPercentFor{side}Rank{min(abs(diff), 8)}", 0)
        return max(0.05, 1 - penalty / 100)


def load(max_age: float = net.DAY, progress=lambda _msg: None) -> GameData:
    compact = CACHE_DIR / "gamedata.json"
    saved = None
    if compact.exists():
        try:
            candidate = json.loads(compact.read_text(encoding="utf-8"))
            if (not isinstance(candidate, dict) or candidate.get("schema") != SCHEMA
                    or not isinstance(candidate.get("version"), str)
                    or not isinstance(candidate.get("vehicles"), list)
                    or not isinstance(candidate.get("names"), dict)
                    or not isinstance(candidate.get("rank_needs"), dict)
                    or not isinstance(candidate.get("rank_rules"), dict)):
                candidate = None
            if candidate is not None:
                GameData(candidate["version"], [Vehicle(**v) for v in candidate["vehicles"]],
                         candidate["rank_needs"], candidate["rank_rules"], candidate["names"])
            saved = candidate
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            saved = None
    try:
        version = net.fetch(f"{DATAMINE}/version", max_age).decode().strip()
    except net.Unavailable:
        if not saved:
            raise
        version = saved["version"]
    if not saved or saved["version"] != version:
        progress(tr("Downloading game data (about 40 MB)…"))
        config = f"{DATAMINE}/char.vromfs.bin_u/config"
        # max_age=0 : le cache HTTP ne doit pas servir les fichiers de la version précédente.
        wpcost = net.fetch_json(f"{config}/wpcost.blkx", 0)
        shop = net.fetch_json(f"{config}/shop.blkx", 0)
        rank = net.fetch_json(f"{config}/rank.blkx", 0)
        units = net.fetch(f"{DATAMINE}/lang.vromfs.bin_u/lang/units.csv", 0).decode("utf-8-sig")
        progress(tr("Reading the tech tree…"))
        names = parse_names(units)
        saved = {
            "schema": SCHEMA,
            "version": version,
            "vehicles": [asdict(v) for v in build(wpcost, shop, names["en"])],
            "names": names,
            "rank_needs": rank.get("needBuyToOpenNextInEra", {}),
            "rank_rules": {k: v for k, v in rank.items() if k.startswith("expPenaltyPercent")},
        }
        net.atomic_write(compact, json.dumps(saved, ensure_ascii=False).encode())
    data = GameData(saved["version"], [Vehicle(**v) for v in saved["vehicles"]],
                    saved["rank_needs"], saved["rank_rules"], saved["names"])
    data.rename(i18n.language())
    return data
