import datetime as dt
import json
import unittest
from pathlib import Path

from wt_myhangar.core import battlepass as bp


class BattlePassTest(unittest.TestCase):
    def test_login_points(self):
        self.assertEqual([bp.login_points(n) for n in (0, 1, 21, 22, 63, 77, 91, 200)],
                         [0, 1, 21, 23, 126, 182, 252, 252])

    def test_level_prices_rise_with_purchases(self):
        self.assertEqual(bp.eagles(0), 0)
        self.assertEqual(bp.eagles(16), 15 * 75 + 125)
        self.assertEqual(bp.eagles(2, 15), 250)
        self.assertEqual(bp.eagles(1, 35), 250)

    def test_plan_reaches_goal(self):
        plan = bp.plan(level=10, points=0, logins=0, special=0, owned="none", target=20, days_left=20)
        self.assertEqual(plan.goal_day, 17)        # 100 + 6 par jour
        self.assertEqual(plan.spare, 3)
        self.assertEqual((plan.missing, plan.costs), (0, {}))
        self.assertAlmostEqual(plan.per_day, 4.0)  # (200 - 100 - 20) / 20

    def test_plan_out_of_reach_has_a_price(self):
        plan = bp.plan(level=0, points=0, logins=0, special=0, owned="none", target=75, days_left=10)
        self.assertIsNone(plan.goal_day)
        self.assertEqual(plan.missing, 69)         # 10 connexions + 50 points de tâches
        self.assertEqual(plan.costs["battle"], 2000 + bp.eagles(69))
        self.assertEqual(plan.costs["improved"], 2500 + bp.eagles(54, 15))
        owned = bp.plan(0, 0, 0, 0, "improved", 75, 10)
        self.assertEqual(owned.costs, {"levels": bp.eagles(69, 15)})

    def test_goal_already_reached_and_season_over(self):
        self.assertEqual(bp.plan(80, 0, 50, 0, "battle", 75, 5).goal_day, 0)
        over = bp.plan(10, 0, 50, 3, "none", 75, 0)
        self.assertEqual((over.final, over.per_day, over.goal_day), (10.0, 0.0, None))

    def test_dates_and_season_file(self):
        season = json.loads((Path(bp.__file__).parents[1] / "assets" / "battlepass.json").read_text())
        self.assertEqual(bp.days_until(season["end"], dt.date(2027, 1, 1)), 19)
        self.assertEqual(bp.sale_date("2027-01-20"), dt.date(2026, 11, 18))
        self.assertTrue(all(0 < r["level"] <= bp.MAX_LEVEL for r in season["rewards"]))


if __name__ == "__main__":
    unittest.main()
