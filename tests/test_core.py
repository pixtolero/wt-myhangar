import datetime as dt
import itertools
import random
import unittest

from wt_myhangar import gamedata, stats
from wt_myhangar.core import bombing, grind, planner, predict
from wt_myhangar.gamedata import GameData, Vehicle


def veh(i, rank, rp, parent="", kind="tree", order=0):
    return Vehicle(i, i, "germany", "army", rank, [1.0] * 3, kind, "tank", rp, rp * 2, 0, parent,
                   0, order, 1.0, [1] * 3, [0] * 3)


def make(vehicles, need):
    needs = {"country_germany": {f"needBuyToOpenNextInEraTank{r}": n for r, n in need.items()}}
    return GameData("t", vehicles, needs, {"expPenaltyPercentForHigherRank2": 60})


def brute_force(data, target, need):
    others = [v for v in data.vehicles.values() if v.id != target.id]
    best = None
    for size in range(len(others) + 1):
        for combo in itertools.combinations(others, size):
            have = {v.id for v in combo} | {target.id}
            if any(data.vehicles[i].parent and data.vehicles[i].parent not in have for i in have):
                continue
            if any(sum(data.vehicles[i].rank == r for i in have) < need.get(r, 0)
                   for r in range(1, target.rank)):
                continue
            cost = sum(data.vehicles[i].rp for i in have)
            best = cost if best is None else min(best, cost)
    return best


class GrindTest(unittest.TestCase):
    def test_matches_brute_force_on_random_trees(self):
        rng = random.Random(7)
        checked = 0
        for _ in range(250):
            vehicles = []
            for i in range(9):
                rank = 1 + i // 3
                lower = [v.id for v in vehicles if v.rank <= rank]
                parent = rng.choice(lower) if lower and rng.random() < 0.6 else ""
                vehicles.append(veh(f"v{i}", rank, rng.randrange(100, 1000), parent, order=i))
            need = {1: rng.randrange(0, 4), 2: rng.randrange(0, 4)}
            data = make(vehicles, need)
            target = vehicles[-1]
            expected = brute_force(data, target, need)
            chosen, missing = grind.select(data, target, set())
            if expected is None:
                self.assertTrue(missing)
                continue
            checked += 1
            self.assertFalse(missing)
            self.assertEqual(sum(v.rp for v in chosen), expected)
        self.assertGreater(checked, 150)

    def test_owned_vehicles_reduce_the_path(self):
        data = make([veh("a", 1, 100), veh("b", 1, 500), veh("c", 2, 900, "a")], {1: 2})
        self.assertEqual({v.id for v in grind.select(data, data.vehicles["c"], set())[0]}, {"a", "b", "c"})
        self.assertEqual([v.id for v in grind.select(data, data.vehicles["c"], {"a", "b"})[0]], ["c"])
        self.assertEqual(grind.select(data, data.vehicles["c"], {"c"}), ([], {}))

    def test_penalty_and_order(self):
        data = make([veh("a", 1, 100), veh("c", 3, 1000, "a")], {1: 1})
        plan = grind.plan(data, "c", set(), lambda rank: 100, minutes=6)
        self.assertEqual([s.vehicle.id for s in plan.steps], ["a", "c"])
        self.assertAlmostEqual(plan.steps[1].factor, 0.4)
        self.assertAlmostEqual(plan.battles, 1 + 25)
        self.assertAlmostEqual(plan.hours, 2.6)

    def test_rp_already_earned_shortens_the_plan(self):
        data = make([veh("a", 1, 100), veh("c", 3, 1000, "a")], {1: 1})
        plan = grind.plan(data, "c", set(), lambda rank: 100, minutes=6, progress={"c": 600, "zz": 5})
        self.assertEqual([s.remaining for s in plan.steps], [100, 400])
        self.assertEqual(plan.rp, 500)
        self.assertAlmostEqual(plan.battles, 1 + 10)
        done = grind.plan(data, "c", set(), lambda rank: 100, minutes=6, progress={"c": 5000})
        self.assertEqual(done.steps[1].remaining, 0)


class DataTest(unittest.TestCase):
    def test_br(self):
        self.assertEqual([gamedata.br_from_economic(e) for e in (0, 1, 2, 3, 30)], [1.0, 1.3, 1.7, 2.0, 11.0])
        for e in range(45):
            self.assertEqual(bombing.level_of(gamedata.br_from_economic(e)), e)

    def test_names_and_stats(self):
        self.assertEqual(gamedata.clean_name("▄M4 Sherman"), "M4 Sherman")
        row = stats.parse([{"id": "x", "Сыграно игр": "1,343", "Процент побед": "47.9%",
                            "Морские убийства": "N/A"}])["x"]
        self.assertEqual((row["battles"], row["winrate"], row["naval"]), (1343, 47.9, 0))

    def test_months(self):
        self.assertEqual(list(stats.months_back(dt.date(2026, 2, 1), 3)), ["02-2026", "01-2026", "12-2025"])


class ToolsTest(unittest.TestCase):
    def test_planner(self):
        tracker = {"target": 1000, "current": 100, "per_battle": 50, "minutes": 10,
                   "start": "2026-12-01", "end": "2026-12-10"}
        result = planner.forecast(tracker, dt.date(2026, 12, 6))
        self.assertEqual((result.remaining, result.battles, result.days_left, result.status),
                         (900, 18, 5, "behind"))
        self.assertEqual(planner.forecast(tracker | {"current": 1000}, dt.date(2026, 12, 6)).status, "done")
        self.assertEqual(planner.forecast(tracker, dt.date(2026, 12, 11)).status, "late")
        self.assertEqual(planner.forecast(tracker | {"daily_cap": 100}, dt.date(2026, 12, 6)).status, "late")

    def test_bombing(self):
        self.assertEqual(bombing.per_base(100, 1000), 10)
        self.assertEqual(bombing.bases_destroyed([{"bombId": "a", "count": 25}], {"a": 100}, 1000), 2)
        self.assertEqual(bombing.bases_destroyed([{"bombId": "a", "count": 25}], {}, 1000), 0)

    def test_bombing_schedule_selection(self):
        option = {"schedules": [{"baseHp": 4000, "id": "low"}, {"baseHp": 6000, "id": "mid"},
                                {"baseHp": 10000, "id": "high"}]}
        self.assertEqual(bombing.schedule_for(option, 4000)["id"], "low")
        self.assertEqual(bombing.schedule_for(option, 5000)["id"], "low")
        self.assertEqual(bombing.schedule_for(option, 6000)["id"], "mid")
        self.assertEqual(bombing.schedule_for(option, 12000)["id"], "high")
        self.assertEqual(bombing.schedule_for(option, 3000)["id"], "low")
        self.assertIsNone(bombing.schedule_for({"schedules": []}, 4000))

    def test_bombing_plan_redistribution_and_fixed_setups(self):
        schedule = {"baseHp": 4000, "basesDestroyed": 2,
                    "bases": [{"items": [{"bombId": "a", "count": 4}]},
                              {"items": [{"bombId": "a", "count": 4}]}]}
        damage = {"a": 1000}
        source = bombing.build_plan(schedule, damage, 4000, 4000, realistic=True)
        self.assertEqual((source["source"], source["destroyed"], len(source["bases"])), ("sheet", 2, 2))
        arcade = bombing.build_plan(schedule, damage, 4000, 8000, realistic=False)
        self.assertEqual((arcade["source"], arcade["destroyed"], len(arcade["bases"])), ("recomputed", 1, 1))
        self.assertEqual(arcade["bases"][0]["items"], [{"bombId": "a", "count": 8}])
        fixed = bombing.build_plan(schedule, damage, 4000, 8000, realistic=False, splittable=False)
        self.assertEqual((fixed["source"], fixed["destroyed"], len(fixed["bases"])), ("fixed", 0, 2))

    def test_bombing_plan_leftover_and_unlisted_bases(self):
        plan = bombing.plan_payload([{"bombId": "a", "count": 25}], {"a": 100}, 1000, 2)
        self.assertEqual(plan["destroyed"], 2)
        self.assertEqual(plan["leftover"], [{"bombId": "a", "count": 5}])
        schedule = {"baseHp": 4000, "basesDestroyed": 3, "bases": [{"items": [{"bombId": "a", "count": 4}]}]}
        source = bombing.build_plan(schedule, {"a": 1000}, 4000, 4000, realistic=True)
        self.assertEqual((source["destroyed"], source["unlisted"]), (3, 2))

    def test_bombing_load_allows_missing_optional_metadata(self):
        from unittest.mock import patch

        def fetch(url, max_age):
            if url.endswith(("/meta.json", "/mounts.json")):
                raise bombing.net.Unavailable("offline")
            return {}

        with patch.object(bombing.net, "fetch_json", side_effect=fetch):
            data = bombing.load()
        self.assertEqual(data["meta"], {})
        self.assertEqual(data["mounts"], {})


    def test_predict(self):
        releases = [{"version": f"2.{m}", "release": d, "devblog": None, "name": ""} for m, d in
                    ((51, "2025-11-11"), (53, "2025-12-16"), (55, "2026-03-18"), (57, "2026-06-24"), (59, "2026-09-16"),
                     (61, "2026-11-11"))]
        releases.append({"version": "2.63", "release": None, "devblog": "2026-11-27", "name": ""})
        upcoming = predict.next_updates(releases, dt.date(2026, 12, 1))
        self.assertEqual([u["version"] for u in upcoming], ["2.63", "2.65", "2.67", "2.69", "2.71"])
        self.assertEqual([u["slot"] for u in upcoming], [12, 3, 6, 9, 11])
        for u in upcoming:
            self.assertLessEqual(u["earliest"], u["expected"])
            self.assertLessEqual(u["expected"], u["latest"])
            self.assertIn(u["expected"].weekday(), (1, 2))
        self.assertEqual(upcoming[1]["expected"].year, 2027)
        self.assertEqual(upcoming[0]["devblog"], dt.date(2026, 11, 27))

    def test_predict_next_devblog(self):
        blogs = {"2.55": ("2026-03-18", "2026-02-18"), "2.57": ("2026-06-24", "2026-05-15"),
                 "2.53": ("2025-12-16", "2025-11-27"), "2.51": ("2025-11-11", "2025-10-15"),
                 "2.49": ("2025-09-17", "2025-08-20"), "2.47": ("2025-06-25", "2025-05-19"),
                 "2.45": ("2025-03-19", "2025-02-20"), "2.43": ("2024-12-17", "2024-12-05"), "2.39": ("2024-03-20", "2024-02-22")}
        releases = [{"version": v, "release": r, "devblog": b, "name": ""} for v, (r, b) in blogs.items()]
        today = dt.date(2026, 12, 18)
        releases.append({"version": "2.59", "release": "2026-09-16", "devblog": "2026-08-20", "name": ""})
        releases.append({"version": "2.61", "release": "2026-11-11", "devblog": "2026-10-19", "name": ""})
        releases.append({"version": "2.63", "release": "2026-12-16", "devblog": "2026-11-27", "name": ""})
        upcoming = predict.next_updates(releases, today)
        spring = upcoming[0]
        self.assertEqual(spring["version"], "2.65")
        self.assertIsNone(spring["devblog"])
        self.assertLessEqual(spring["devblog_earliest"], spring["devblog_expected"])
        self.assertLessEqual(spring["devblog_expected"], spring["devblog_latest"])
        self.assertLess(spring["devblog_expected"], spring["expected"])
        self.assertGreaterEqual(spring["devblog_earliest"], today)

    def test_autoupdate_from_news(self):
        from wt_myhangar.core import autoupdate as au
        base = [{"version": "2.61", "name": "Eagle's Shadow", "release": "2026-11-11", "devblog": "2026-10-19", "announcement": None},
                {"version": "2.63", "name": "Spectre 35", "release": "2026-12-16", "devblog": "2026-11-27", "announcement": None}]
        today = dt.date(2027, 2, 20)
        news = [
            {"id": 1, "tag": "development", "date": "2026-12-20", "title": "Something too early after the release"},
            {"id": 2, "tag": "shop", "date": "2027-01-10", "title": "A discount"},
            {"id": 3, "tag": "development", "date": "2027-02-18", "title": "Naval changes in the Wind Rider Update!"}]
        rows, events = au.apply(base, news, today)
        self.assertEqual(events, [{"version": "2.65", "kind": "devblog", "date": "2027-02-18", "name": "Wind Rider"}])
        self.assertEqual(rows[-1]["name"], "Wind Rider")
        self.assertEqual(rows[-1]["devblog"], "2027-02-18")
        self.assertIsNone(rows[-1]["release"])
        # Sortie : le nom + « is out », puis le devblog de la suivante est cherché après cette sortie.
        news += [{"id": 4, "tag": "update", "date": "2027-03-17", "title": "The Wind Rider Update is Out!"},
                 {"id": 5, "tag": "development", "date": "2027-04-30", "title": "Planes of the \"Iron Tide\" update"}]
        rows, events = au.apply(base, news, dt.date(2027, 5, 1))
        self.assertEqual([(e["version"], e["kind"]) for e in events],
                         [("2.65", "devblog"), ("2.65", "release"), ("2.67", "devblog")])
        self.assertEqual(next(r for r in rows if r["version"] == "2.65")["release"], "2027-03-17")
        self.assertEqual(rows[-1]["name"], "Iron Tide")
        # Rien de neuf : l'historique est rendu tel quel.
        self.assertEqual(au.apply(base, news[:2], today), (base, []))
        self.assertEqual(au.update_name("Fair Play: December 2026"), "")
        self.assertEqual(au.update_name("The New Update is coming"), "")

    def test_grind_progress_log(self):
        from wt_myhangar.core import grind as g
        day = dt.date(2027, 1, 10)
        log = g.log_progress([], "v1", 10000, day)
        log = g.log_progress(log, "v1", 12000, day)                       # même jour : remplacé
        log = g.log_progress(log, "v1", 30000, day + dt.timedelta(days=4))
        log = g.log_progress(log, "v2", 500, day)
        self.assertEqual(g.history(log, "v1"), [(day, 12000), (day + dt.timedelta(days=4), 30000)])
        self.assertEqual(g.log_progress(log, "v2", 0, day), [e for e in log if e["vehicle"] != "v2"])
        series = g.progress_series(g.history(log, "v1"), 70000, 10000, day + dt.timedelta(days=6))
        self.assertEqual(series[0][0], day)
        self.assertEqual(series[2][1], 21000)                             # milieu du segment réel
        self.assertIsNone(series[0][2])                                   # pas de prévision avant le dernier relevé
        self.assertIsNone(series[5][1])                                   # pas de réel après
        self.assertEqual(series[4][1], 30000)
        self.assertEqual(series[4][2], 30000)
        self.assertEqual(series[-1][2], 70000)                            # la prévision s'arrête à l'objectif
        self.assertEqual(g.progress_series([], 100, 10, day), [])

    def test_matchmaking_evolution(self):
        from wt_myhangar.core import matchmaking as mm
        battles = [{"time": 300, "mine": 12, "top": 12}, {"time": 100, "mine": 12, "top": 15},
                   {"time": 200, "mine": 15, "top": 15}]
        points = mm.evolution(battles, window=2)
        self.assertEqual([p[0] for p in points], [100, 200, 300])
        self.assertEqual(points[0][1], 5.0)                   # rang 12 = BR 5.0
        self.assertAlmostEqual(points[1][1], 5.5)             # moyenne de BR 5.0 et 6.0
        self.assertAlmostEqual(points[1][2], 0.5)             # écart moyen : +1.0 puis 0
        self.assertAlmostEqual(points[2][1], 5.5)             # fenêtre glissante : BR 6.0 puis 5.0
        self.assertEqual(mm.evolution([]), [])

    def test_predict_needs_history(self):
        self.assertEqual(predict.next_updates([], dt.date(2026, 12, 1)), [])


if __name__ == "__main__":
    unittest.main()
