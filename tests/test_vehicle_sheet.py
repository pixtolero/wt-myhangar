import unittest
from types import SimpleNamespace

try:
    from wt_myhangar.ui import vehicle_sheet
except (ImportError, ValueError):       # pas de GTK
    vehicle_sheet = None


def vehicle(**changes):
    values = dict(id="x", br=[5.0, 5.3, 5.7], ground_br=[], naval_br=[], rp=1000, sl=21000, ge=0,
                  rp_mul=1.0, repair=[100, 200, 300])
    values.update(changes)
    return SimpleNamespace(**values)


@unittest.skipIf(vehicle_sheet is None, "GTK indisponible")
class FactsTest(unittest.TestCase):
    def test_community_block_has_break_even(self):
        stats = {"x": {"battles": 500, "deaths": 500, "sl": 900, "rp": 300, "winrate": 51}}
        groups = dict(vehicle_sheet.facts(vehicle(), stats, 1))
        self.assertEqual(dict(groups["Community averages"])["Battles to earn back the purchase price"], "30")

    def test_without_stats_or_price(self):
        groups = dict(vehicle_sheet.facts(vehicle(sl=0, ge=500), {}, 0))
        self.assertNotIn("Community averages", groups)
        self.assertNotIn("Purchase price (Silver Lions)", dict(groups["Costs and rewards"]))
