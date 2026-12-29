import unittest
from types import SimpleNamespace

try:
    from wt_myhangar.ui import vehicle_search
except (ImportError, ValueError):       # pas de GTK
    vehicle_search = None


@unittest.skipIf(vehicle_search is None, "GTK indisponible")
class SearchTest(unittest.TestCase):
    def test_ignores_case_accents_and_punctuation_and_ranks_prefixes(self):
        names = ["Leopard 2A6", "Strv 122 (Leopard)", "Leopard I", "T-34"]
        vehicles = [SimpleNamespace(name=n) for n in names]
        found = [v.name for v in vehicle_search.matches(vehicles, "léopard")]
        self.assertEqual(found, ["Leopard I", "Leopard 2A6", "Strv 122 (Leopard)"])
        self.assertEqual([v.name for v in vehicle_search.matches(vehicles, "t34")], ["T-34"])
        self.assertEqual(vehicle_search.matches(vehicles, " - "), [])
