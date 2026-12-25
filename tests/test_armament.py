import unittest

from wt_myhangar.core import armament


def store(name, mass, bomb=None, missile=None):
    result = {"name": name, "short": name, "massKg": mass, "kind": "bomb" if bomb else "missile",
              "bomb": None, "missile": None}
    if bomb:
        result["bomb"] = {"id": bomb[0], "count": bomb[1]}
    if missile:
        result["missile"] = {"id": missile[0], "count": missile[1], "ir": missile[2], "rangeM": missile[3]}
    return result


def option(name, *entries):
    return {"name": name, "stores": [{"store": item[0], "count": item[1]} for item in entries]}


def hardpoints(*stations):
    return [{"index": index, "options": options} for index, options in enumerate(stations, 1)]


def bombr(id, name, kind="GP", damage=100):
    return {"id": id, "kind": kind, "damageValue": damage, "fullName": name, "chartName": name}


class ArmamentTest(unittest.TestCase):
    def setUp(self):
        self.bombs = {"gbu-31": bombr("gbu-31", "GBU-31")}
        self.bomb = store("GBU-31", 900, bomb=("gbu-31", 1))
        self.aim9 = store("AIM-9", 100, missile=("aim-9", 1, True, 1000))
        self.aim120 = store("AIM-120", 150, missile=("aim-120", 1, False, 5000))
        self.stations = hardpoints(
            [option("aim9_1", (self.aim9, 1))],
            [option("gbu31_a", (self.bomb, 1)), option("aim120_2", (self.aim120, 1))],
            [option("gbu31_b", (self.bomb, 1)), option("aim120_3", (self.aim120, 1))],
            [option("aim9_4", (self.aim9, 1))],
        )
        self.wanted = [{"bombId": "gbu-31", "count": 1}]

    def armament(self, stations=None, maximum=None, exclusions=None, dependencies=None):
        return {"maxLoadKg": maximum, "hardpoints": stations or self.stations,
                "exclusions": exclusions or [], "dependencies": dependencies or []}

    def test_decodes_compact_armament(self):
        source = {
            "files": ["bomb", "missile"],
            "stores": [
                {"n": "Bomb", "kg": 100, "k": "bomb", "b": ["bomb-id", 2]},
                {"n": "AIM", "kg": 50, "k": "missile", "a": ["aim-id", 1, 1, 1234]},
            ],
            "units": {"jet": {"max": 500, "slots": [{"i": 1, "o": [
                {"n": "bomb rack", "w": [[0, 2]]}, {"n": "aim", "w": 1},
            ]}], "bans": [[1, "bomb rack", 1, "aim"]], "reqs": [[1, "aim", 1, "bomb rack"]]}},
        }
        decoded = armament.decode(source, "jet")
        self.assertEqual(decoded["maxLoadKg"], 500)
        self.assertEqual(decoded["hardpoints"][0]["index"], 1)
        rack = decoded["hardpoints"][0]["options"][0]
        self.assertEqual(rack["stores"][0]["count"], 2)
        self.assertEqual(rack["stores"][0]["store"]["bomb"], {"id": "bomb-id", "count": 2})
        aim = decoded["hardpoints"][0]["options"][1]
        self.assertEqual(aim["stores"][0]["store"]["missile"]["rangeM"], 1234)
        self.assertEqual(decoded["exclusions"], [(1, "bomb rack", 1, "aim")])

    def test_fills_free_pylons_with_missiles(self):
        plan = armament.plan_loadout(self.armament(), self.wanted, self.bombs)
        self.assertIsNotNone(plan)
        self.assertEqual(plan["score"]["total"], 3)
        self.assertEqual(plan["score"]["ir"], 2)
        self.assertIn(plan["build"].get(2), ("gbu31_a", None))
        self.assertEqual(sum(item["count"] for item in plan["missiles"]), 3)

    def test_enforces_maximum_load(self):
        plan = armament.plan_loadout(self.armament(maximum=1100), self.wanted, self.bombs)
        self.assertIsNotNone(plan)
        self.assertEqual(plan["score"]["total"], 2)
        self.assertLessEqual(armament.mass_of(plan["build"], self.armament(maximum=1100)), 1100)

    def test_exclusion_moves_the_bomb(self):
        armament_data = self.armament(exclusions=[[2, "gbu31_a", 1, "aim9_1"]])
        plan = armament.plan_loadout(armament_data, self.wanted, self.bombs)
        self.assertIsNotNone(plan)
        self.assertEqual(plan["build"].get(3), "gbu31_b")
        self.assertEqual(plan["score"]["total"], 3)

    def test_reports_unmet_dependencies_without_blocking(self):
        armament_data = self.armament(dependencies=[[1, "aim9_1", 2, "aim120_2"]])
        plan = armament.plan_loadout(armament_data, self.wanted, self.bombs)
        self.assertIsNotNone(plan)
        self.assertTrue(plan["unmet"])

    def test_aircraft_without_missiles_still_fits_bombs(self):
        stations = hardpoints([option("bomb", (self.bomb, 1))])
        plan = armament.plan_loadout(self.armament(stations=stations), self.wanted, self.bombs)
        self.assertIsNotNone(plan)
        self.assertEqual(plan["missiles"], [])

    def test_impossible_payload_returns_none(self):
        stations = hardpoints([option("bomb", (self.bomb, 1))])
        wanted = [{"bombId": "gbu-31", "count": 2}]
        self.assertIsNone(armament.plan_loadout(self.armament(stations=stations), wanted, self.bombs))

    def test_variant_substitution(self):
        actual = bombr("actual", "GBU-31(V)1/B")
        sheet = bombr("sheet", "GBU-31")
        self.assertTrue(armament.variant_of(actual, sheet))
        bombs = {"actual": actual, "sheet": sheet}
        stations = hardpoints([option("bomb", (store("actual", 100, bomb=("actual", 1)), 1))])
        plan = armament.plan_loadout(self.armament(stations=stations),
                                     [{"bombId": "sheet", "count": 1}], bombs)
        self.assertIsNotNone(plan)


if __name__ == "__main__":
    unittest.main()
