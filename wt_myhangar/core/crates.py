"""Simulation d'ouverture de crates Silver Lions.

Les probabilités sont configurables par l'utilisateur car les taux exacts
ne sont pas publics. Le module fournit la logique de simulation et de
statistiques, indépendante de l'UI.
"""
import random
from dataclasses import dataclass, field


@dataclass
class CrateReward:
    """Une récompense possible dans une crate."""
    id: str
    name: str
    chance: float          # probabilité en pourcentage (0-100)
    kind: str = "vehicle"  # vehicle, skin, camo, etc.


@dataclass
class Crate:
    """Une crate avec ses récompenses."""
    id: str
    name: str
    price: int             # prix en Silver Lions
    rewards: list = field(default_factory=list)

    def roll(self, rng: random.Random) -> CrateReward | None:
        """Tire une récompense selon les probabilités. Retourne None si rien."""
        roll = rng.uniform(0, 100)
        cumulative = 0.0
        for reward in self.rewards:
            cumulative += reward.chance
            if roll <= cumulative:
                return reward
        return None


# Crates communes avec probabilités approximatives (à ajuster par l'utilisateur).
DEFAULT_CRATES = [
    Crate(
        id="silver_lion_basic",
        name="Basic Silver Lion Crate",
        price=100,
        rewards=[
            CrateReward("sl_50", "50 Silver Lions", 40.0, "currency"),
            CrateReward("sl_100", "100 Silver Lions", 25.0, "currency"),
            CrateReward("sl_200", "200 Silver Lions", 15.0, "currency"),
            CrateReward("sl_500", "500 Silver Lions", 10.0, "currency"),
            CrateReward("vehicle_common", "Common Vehicle", 8.0),
            CrateReward("vehicle_rare", "Rare Vehicle", 2.0),
        ],
    ),
    Crate(
        id="silver_lion_premium",
        name="Premium Silver Lion Crate",
        price=500,
        rewards=[
            CrateReward("sl_200", "200 Silver Lions", 30.0, "currency"),
            CrateReward("sl_500", "500 Silver Lions", 25.0, "currency"),
            CrateReward("sl_1000", "1000 Silver Lions", 15.0, "currency"),
            CrateReward("vehicle_common", "Common Vehicle", 15.0),
            CrateReward("vehicle_rare", "Rare Vehicle", 10.0),
            CrateReward("vehicle_epic", "Epic Vehicle", 5.0),
        ],
    ),
]


@dataclass
class OpeningRecord:
    """Un enregistrement d'ouverture de crate."""
    crate_id: str
    reward_id: str | None
    reward_name: str
    timestamp: float


class CrateSimulator:
    """Simule l'ouverture de crates et maintient les statistiques."""

    def __init__(self, crates: list[Crate] | None = None, seed: int | None = None):
        self.crates = {c.id: c for c in (crates or DEFAULT_CRATES)}
        self.rng = random.Random(seed)
        self.history: list[OpeningRecord] = []

    def open(self, crate_id: str) -> OpeningRecord:
        """Ouvre une crate et enregistre le résultat."""
        crate = self.crates.get(crate_id)
        if not crate:
            raise ValueError(f"Unknown crate: {crate_id}")
        reward = crate.roll(self.rng)
        record = OpeningRecord(
            crate_id=crate_id,
            reward_id=reward.id if reward else None,
            reward_name=reward.name if reward else "Nothing",
            timestamp=0.0,  # sera rempli par l'UI
        )
        self.history.append(record)
        return record

    def open_many(self, crate_id: str, count: int) -> list[OpeningRecord]:
        """Ouvre plusieurs crates d'affilée."""
        return [self.open(crate_id) for _ in range(count)]

    def stats(self, crate_id: str | None = None) -> dict:
        """Statistiques sur les ouvertures. Si crate_id est None, toutes les crates."""
        records = [r for r in self.history if crate_id is None or r.crate_id == crate_id]
        if not records:
            return {"total": 0}
        reward_counts = {}
        for r in records:
            reward_counts[r.reward_name] = reward_counts.get(r.reward_name, 0) + 1
        return {
            "total": len(records),
            "rewards": reward_counts,
            "unique_rewards": len(reward_counts),
        }

    def expected_value(self, crate_id: str) -> dict:
        """Calcule la valeur attendue d'une crate en Silver Lions."""
        crate = self.crates.get(crate_id)
        if not crate:
            return {}
        ev_sl = 0.0
        vehicle_chance = 0.0
        for reward in crate.rewards:
            if reward.kind == "currency":
                # Extrait le montant des Silver Lions du nom (ex: "500 Silver Lions")
                import re
                match = re.search(r"(\d+)", reward.name)
                if match:
                    ev_sl += int(match.group(1)) * reward.chance / 100
            elif reward.kind == "vehicle":
                vehicle_chance += reward.chance
        return {
            "expected_sl": round(ev_sl, 1),
            "vehicle_chance": round(vehicle_chance, 1),
            "price": crate.price,
            "profit": round(ev_sl - crate.price, 1),
        }
