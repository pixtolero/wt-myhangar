import datetime as dt
import unittest

from wt_myhangar.core import career, lfg, penetration


def battle(time, mode, status, nation="germany", kills=2, deaths=1):
    return {"time": time, "mode": mode, "status": status, "nation": nation, "kills": kills,
            "deaths": deaths, "score": 100, "mine": 12, "top": 12}


class CareerTest(unittest.TestCase):
    def test_groups_by_mode_and_nation(self):
        battles = [battle(1, 1, "success"), battle(2, 1, "fail", "ussr"), battle(3, 0, "success")]
        self.assertEqual([part["battles"] for _m, part in career.by_mode(battles)], [1, 2, 0])
        self.assertEqual({n for n, _p in career.by_nation(battles)}, {"germany", "ussr"})

    def test_evolution_is_a_moving_average(self):
        points = career.evolution([battle(1, 1, "fail"), battle(2, 1, "success"), battle(3, 1, "success")], 2)
        self.assertEqual([round(w) for _t, w, _k in points], [0, 50, 100])


class PenetrationTest(unittest.TestCase):
    def test_demarre_matches_known_shell(self):
        bullet = {"bulletType": "apcbc_tank", "mass": 6.8, "speed": 740, "caliber": 0.075, "Cx": 0.38,
                  "explosiveMass": 0.0, "damage": {"kinetic": {"demarrePenetrationK": 1.0}}}
        self.assertIsNone(penetration.penetration({"bulletType": "smoke_tank"}, 100))
        self.assertGreater(penetration.penetration(bullet, 10), penetration.penetration(bullet, 1500))

    def test_table_interpolates(self):
        bullet = {"bulletType": "apds", "armorpower": {"ArmorPower10m": [100, 10], "ArmorPower1000m": [50, 1000]}}
        self.assertAlmostEqual(penetration.penetration(bullet, 505), 75, delta=1)

    def test_slope_gives_line_of_sight_without_table(self):
        self.assertAlmostEqual(penetration.slope_multiplier({}, "x", 60, 75, 80), 2.0, places=2)



class LfgTest(unittest.TestCase):
    def test_message_in_chosen_language(self):
        text = lfg.message("fr", "mates", "germany", "ground", 5.7, 1, 2, "ce soir", True)
        self.assertIn("5.7", text)
        self.assertIn("Allemagne", text)
        self.assertIn("Chat vocal obligatoire", text)



class AppUpdateTest(unittest.TestCase):
    def test_versions(self):
        from wt_myhangar.core import appupdate as au
        self.assertEqual(au.parse_version("v0.8.7"), (0, 8, 7))
        self.assertEqual(au.parse_version("nightly"), ())
        self.assertTrue(au.is_newer("0.8.8", "0.8.7"))
        self.assertTrue(au.is_newer("v0.10.0", "0.9.9"))
        self.assertTrue(au.is_newer("1.0", "0.9.9"))
        self.assertFalse(au.is_newer("0.8.7", "0.8.7"))
        self.assertFalse(au.is_newer("0.8.7.0", "0.8.7"))
        self.assertFalse(au.is_newer("0.8.6", "0.8.7"))
        self.assertFalse(au.is_newer("garbage", "0.8.7"))

    def test_release_answer(self):
        from wt_myhangar.core import appupdate as au
        page = "https://github.com/pixtolero/wt-myhangar/releases/tag/v0.9.0"
        self.assertEqual(au.from_release({"tag_name": "v0.9.0", "html_url": page}), ("0.9.0", page))
        self.assertIsNone(au.from_release({"tag_name": "v0.9.0", "html_url": page, "prerelease": True}))
        self.assertIsNone(au.from_release({"tag_name": "v0.9.0", "html_url": "https://evil.example/x"}))
        self.assertIsNone(au.from_release({"tag_name": "x", "html_url": page}))
        self.assertIsNone(au.from_release(None))


class AutostartTest(unittest.TestCase):
    def test_file_roundtrip(self):
        import os
        import tempfile
        from wt_myhangar import autostart
        with tempfile.TemporaryDirectory() as folder:
            old = os.environ.get("XDG_CONFIG_HOME")
            os.environ["XDG_CONFIG_HOME"] = folder
            try:
                self.assertFalse(autostart.enabled())
                autostart.set_enabled(True, "wt-myhangar")
                text = autostart.path().read_text()
                self.assertIn("Exec=wt-myhangar --background", text)
                self.assertTrue(autostart.enabled())
                autostart.set_enabled(False)
                self.assertFalse(autostart.path().exists())
                autostart.set_enabled(False)                      # sans erreur s'il n'existe plus
            finally:
                os.environ.pop("XDG_CONFIG_HOME") if old is None else os.environ.__setitem__("XDG_CONFIG_HOME", old)


class PlannerDataTest(unittest.TestCase):
    def test_bundled_file_and_user_override(self):
        import json
        from wt_myhangar.config import ASSETS_DIR
        from wt_myhangar.core import planner
        bundled = json.loads((ASSETS_DIR / "planner.json").read_text(encoding="utf-8"))
        entries = planner.load_entries(bundled, {"entries": [{"id": "bp-25", "name": "Mine"}, {"id": "x"}]})
        self.assertEqual([e["name"] for e in entries if e["id"] == "bp-25"], ["Mine"])
        self.assertNotIn("x", [e["id"] for e in entries])
        online = {"entries": [{"id": "new", "name": "Online event"}, {"id": "bp-25", "name": "Online"}, "junk"]}
        merged = planner.load_entries(bundled, online, None, {"entries": [{"id": "bp-25", "name": "Mine"}]}, "garbage")
        self.assertEqual({e["id"]: e["name"] for e in merged}["new"], "Online event")
        self.assertEqual({e["id"]: e["name"] for e in merged}["bp-25"], "Mine")
        season = next(e for e in planner.load_entries(bundled, None) if e["id"] == "bp-25")
        self.assertEqual(season["target"], 1500)
        self.assertLess(planner.parse_date(season["start"]), planner.parse_date(season["end"]))


class DailyStatsTest(unittest.TestCase):
    def test_parse_daily(self):
        from wt_myhangar import stats
        text = ("name,rb_battles,rb_win_rate,rb_air_frags_per_battle,rb_ground_frags_per_battle\n"
                "a,100,55.5,0.5,2.0\nb,,,,\n")
        rows = stats.parse_daily(text, 1)
        self.assertEqual(set(rows), {"a"})
        self.assertEqual((rows["a"]["winrate"], rows["a"]["ground"], rows["a"]["air"]), (55.5, 200, 50))


class DevblogCategoryTest(unittest.TestCase):
    def test_category_of(self):
        try:
            from wt_myhangar.ui.predict_page import category_of
        except (ImportError, ValueError):
            self.skipTest("GTK indisponible")
        self.assertEqual([category_of(k) for k in ("Light Tank", "Jet Fighter", "Light Cruiser", "Tank Destroyer",
                                                    "ATGM Carrier", "Attack Helicopter")],
                         ["ground", "air", "naval", "ground", "ground", "air"])


class NewsTest(unittest.TestCase):
    PAGE = ('<div class="news"><a href="/en/news/10383-development-j-35-blue-shark-en"><img src="x.jpg"></a>'
            '<a href="/en/news/10383-development-j-35-blue-shark-en"><h3>J-35: Blue Shark</h3><p>Summary</p></a>'
            '<span>14 Dec 2026</span></div>'
            '<a href="/en/news/10391-planned-technical-works-on-16122026-en#comments">3</a>')

    def test_parse_listing(self):
        from wt_myhangar.core import news
        import datetime
        items = news.parse_listing(self.PAGE, datetime.date(2026, 12, 16))
        self.assertEqual([i["id"] for i in items], [10391, 10383])
        self.assertEqual((items[1]["title"], items[1]["tag"], items[1]["date"]),
                         ("J-35: Blue Shark Summary", "development", "2026-12-14"))
        self.assertEqual(items[0]["title"], "Technical works on 16122026")

    def test_merge_keeps_known_entries(self):
        from wt_myhangar.core import news
        merged = news.merge([{"id": 1, "title": "old"}], [{"id": 1, "title": "new"}, {"id": 2, "title": "x"}])
        self.assertEqual([(e["id"], e["title"]) for e in merged], [(2, "x"), (1, "old")])


class RosterTest(unittest.TestCase):
    def data(self):
        from wt_myhangar.gamedata import GameData, Vehicle

        def veh(i, br, cls, kind="tree", branch="army"):
            return Vehicle(i, i, "germany", branch, 3, [br] * 3, kind, cls, 100, 100, 0, "", 0, 0, 1.0, [1] * 3, [0] * 3)
        vehicles = [veh("m1", 5.7, "tank"), veh("m2", 5.3, "tank"), veh("td", 5.0, "tank_destroyer"),
                    veh("hv", 4.7, "heavy_tank"), veh("aa", 4.7, "SPAA"), veh("low", 4.0, "tank"),
                    veh("prem", 5.7, "tank", "premium"), veh("fighter", 5.7, "fighter", branch="aviation")]
        return GameData("t", vehicles, {}, {})

    def test_only_owned_in_range_and_never_unowned_premium(self):
        from wt_myhangar.core import roster
        data = self.data()
        owned = {"m1", "m2", "td", "hv", "aa", "low", "fighter"}
        lineup = roster.suggest(data, owned, "germany", "ground", 1, 5.7, 8)
        ids = [v.id for v in lineup]
        self.assertEqual(set(ids), {"m1", "m2", "td", "hv", "aa"})      # ni « low » (hors plage), ni « prem », ni avion
        self.assertLessEqual(roster.spread(lineup, 1), 1.0)
        self.assertEqual(ids[0], "m1")
        self.assertNotIn("prem", [v.id for v in roster.suggest(data, owned, "germany", "ground", 1, 5.7, 8, True)])

    def test_unowned_tree_vehicles_on_request(self):
        from wt_myhangar.core import roster
        lineup = roster.suggest(self.data(), set(), "germany", "ground", 1, 5.7, 8, include_unowned=True)
        self.assertEqual({v.id for v in lineup}, {"m1", "m2", "td", "hv", "aa"})
        self.assertEqual(roster.suggest(self.data(), set(), "germany", "ground", 1, 5.7, 8), [])

    def test_roll_is_valid_and_reproducible(self):
        import random
        from wt_myhangar.core import roster
        data = self.data()
        owned = {"m1", "m2", "td", "hv", "aa", "low", "fighter", "prem"}
        for seed in range(20):
            lineup = roster.roll(data, owned, "germany", "ground", 1, 5.7, 4, rng=random.Random(seed))
            self.assertLessEqual(roster.spread(lineup, 1), 1.0)
            self.assertEqual(len({v.id for v in lineup}), len(lineup))
            self.assertTrue({v.id for v in lineup} <= {"m1", "m2", "td", "hv", "aa", "prem"})
        again = [v.id for v in roster.roll(data, owned, "germany", "ground", 1, 5.7, 4, rng=random.Random(3))]
        self.assertEqual(again, [v.id for v in roster.roll(data, owned, "germany", "ground", 1, 5.7, 4,
                                                           rng=random.Random(3))])

    def test_roll_filters_and_one(self):
        import random
        from wt_myhangar.core import roster
        data, owned = self.data(), {"m1", "m2", "td", "hv", "aa"}
        only = roster.roll(data, owned, "germany", "ground", 1, 5.7, 8, cls="tank", rng=random.Random(1))
        self.assertEqual({v.id for v in only}, {"m1", "m2"})
        one = roster.roll_one(data, owned, "germany", "ground", 1, 5.7, rng=random.Random(2))
        self.assertEqual(len(one), 1)
        self.assertEqual(roster.roll_one(data, set(), "germany", "ground", 1, 5.7), [])
        self.assertEqual(roster.roll(data, owned, "germany", "ground", 1, 5.7, 8, cls="SPAA", rng=random.Random(1))[0].id, "aa")
        self.assertEqual(roster.classes(data, "ground")[0], "tank")

    def test_sources_limit_the_kinds(self):
        from wt_myhangar.core import roster
        data = self.data()
        owned = {"m1", "m2", "td", "hv", "aa", "prem"}
        everything = {v.id for v in roster.suggest(data, owned, "germany", "ground", 1, 5.7, 8)}
        self.assertIn("prem", everything)
        tree_only = {v.id for v in roster.suggest(data, owned, "germany", "ground", 1, 5.7, 8, sources=("tree",))}
        self.assertEqual(tree_only, everything - {"prem"})
        only_premium = roster.suggest(data, owned, "germany", "ground", 1, 5.7, 8, sources=("premium",))
        self.assertEqual([v.id for v in only_premium], ["prem"])
        self.assertEqual(roster.roll(data, owned, "germany", "ground", 1, 5.7, 8, sources=()), [])

    def test_unused_vehicles(self):
        from wt_myhangar.core import roster
        data = self.data()
        owned = {"m1", "m2", "td", "fighter", "ghost"}
        lineups = [{"vehicles": ["m1"]}]
        found = roster.unused(data, owned, lineups, {"m2"}, 1)
        self.assertEqual([(v.id, never) for v, never in found], [("fighter", True), ("td", True), ("m2", False)])
        ground = roster.unused(data, owned, lineups, set(), 1, "germany", "ground")
        self.assertEqual({v.id for v, _ in ground}, {"m2", "td"})
        self.assertEqual(roster.unused(data, owned, [{"vehicles": ["m1", "m2", "td", "fighter"]}], set(), 1), [])

    def test_aircraft_in_ground_lineups_use_the_combined_battle_br(self):
        import random
        from dataclasses import replace
        from wt_myhangar.core import roster
        data = self.data()
        data.vehicles["fighter"] = replace(data.vehicles["fighter"], br=[8.0] * 3, ground_br=[5.0, 5.3, 5.7])
        data.vehicles["jet"] = replace(data.vehicles["fighter"], id="jet", br=[5.7] * 3, ground_br=[])
        owned = {"m1", "m2", "td", "hv", "aa", "fighter", "jet"}
        without = roster.suggest(data, owned, "germany", "ground", 1, 5.7, 8)
        self.assertNotIn("fighter", [v.id for v in without])
        lineup = roster.suggest(data, owned, "germany", "ground", 1, 5.7, 8, planes=True)
        plane = [v for v in lineup if v.branch == "aviation"]
        self.assertEqual([(v.id, v.br[1]) for v in plane], [("fighter", 5.3)])       # BR terrestre, pas 8.0 ; « jet » sans BR terrestre exclu
        self.assertLessEqual(roster.spread(lineup, 1), 1.0)
        self.assertEqual(len(roster.suggest(data, owned, "germany", "ground", 1, 5.7, 3, planes=True)), 3)
        self.assertEqual([v for v in roster.suggest(data, owned, "germany", "ground", 1, 5.7, 3, planes=True)
                          if v.branch == "aviation"], [])                            # trop peu d'emplacements pour un avion
        for seed in range(10):
            rolled = roster.roll(data, owned, "germany", "ground", 1, 5.7, 8, planes=True, rng=random.Random(seed))
            self.assertLessEqual(roster.spread(rolled, 1), 1.0)
            self.assertLessEqual(sum(v.branch == "aviation" for v in rolled), 2)
        only = roster.roll(data, owned, "germany", "ground", 1, 5.7, 8, cls="fighter", planes=True)
        self.assertEqual([v.id for v in only], ["fighter"])
        self.assertIn("fighter", roster.classes(data, "ground", True))
        self.assertNotIn("fighter", roster.classes(data, "ground"))
        self.assertEqual(data.vehicles["fighter"].fight_br(1, "ground"), 5.3)
        self.assertEqual(data.vehicles["fighter"].fight_br(1, "air"), 8.0)
        self.assertEqual(data.vehicles["fighter"].fight_br(1, "naval"), 8.0)       # pas de BR naval : BR aérien

    def test_combined_br_read_from_wpcost(self):
        from wt_myhangar.gamedata import _combined
        cost = {"economicRankTankHistorical": 40, "economicRankTankSimulation": 36}
        self.assertEqual(_combined(cost, "Tank", [43, 43, 43]), [15.3, 14.3, 13.0])
        self.assertEqual(_combined(cost, "Ship", [43, 43, 43]), [])


class BrChangesTest(unittest.TestCase):
    @staticmethod
    def game(version, brs):
        from wt_myhangar.gamedata import GameData, Vehicle
        return GameData(version, [Vehicle(i, i, "germany", "army", 3, [br, br + 0.3, br], "tree", "tank", 1, 1, 0, "",
                                          0, 0, 1.0, [1] * 3, [0] * 3) for i, br in brs.items()], {}, {})

    def test_first_run_only_takes_a_snapshot(self):
        from wt_myhangar.core import brchanges
        record = brchanges.sync({}, self.game("1", {"a": 5.0}))
        self.assertEqual((record["version"], record["changes"], record["since"]), ("1", {}, ""))
        self.assertIs(brchanges.sync(record, self.game("1", {"a": 6.0})), record)      # même version : rien

    def test_changes_accumulate_until_seen(self):
        from wt_myhangar.core import brchanges
        record = brchanges.sync({}, self.game("1", {"a": 5.0, "b": 5.3, "c": 4.0}))
        record = brchanges.sync(record, self.game("2", {"a": 5.7, "b": 5.3, "c": 4.0, "new": 3.0}))
        self.assertEqual(list(record["changes"]), ["a"])
        self.assertEqual(record["since"], "1")
        record = brchanges.mark(record, ["a"])
        record = brchanges.sync(record, self.game("3", {"a": 5.7, "b": 4.7, "c": 4.0}))
        self.assertEqual(set(record["changes"]), {"a", "b"})
        self.assertEqual(record["seen"], ["a"])                                      # « a » reste vu
        self.assertEqual(brchanges.pending(record, 1), 1)
        record = brchanges.sync(record, self.game("4", {"a": 5.0, "b": 4.7, "c": 4.0}))
        self.assertEqual(record["seen"], [])                                         # « a » a encore changé (retour à 5.0)
        self.assertNotIn("a", record["changes"])                                     # retour au BR d'origine : plus de changement
        self.assertEqual(brchanges.mark(record, ["b"], False)["seen"], [])

    def test_modes_and_ordering(self):
        from wt_myhangar.core import brchanges
        record = {"changes": {"x": {"old": [5.0, 5.0, 5.0], "new": [5.0, 6.0, 5.0]},
                              "y": {"old": [4.0, 4.0, 4.0], "new": [4.3, 4.3, 4.3]}}}
        self.assertEqual(brchanges.affected(record, 0), [("y", 4.0, 4.3)])
        self.assertEqual([u for u, _o, _n in brchanges.affected(record, 1)], ["x", "y"])

    def test_lineups_over_the_limit(self):
        from wt_myhangar.core import brchanges
        data = self.game("2", {"a": 6.7, "b": 5.3, "c": 5.0, "d": 4.0})
        record = {"changes": {"a": {"old": [5.7, 6.0, 5.7], "new": [6.7, 7.0, 6.7]}}}
        lineups = [{"name": "ok", "mode": 1, "vehicles": ["b", "c"]},
                   {"name": "broken", "mode": 1, "vehicles": ["a", "b", "d"]}]
        flagged = brchanges.lineups_to_check(data, record, lineups)
        self.assertEqual([(l["name"], gap, over) for l, gap, _m, over in flagged], [("broken", 2.7, True)])


class GameModsTest(unittest.TestCase):
    CONFIG = 'version:i=1\nsound{\n  speakerMode:t="auto"\n  fmod_sound_enable:b=yes\n}\ngraphics{\n  x:i=3\n}\n'

    def test_read_and_set_only_touch_the_sound_block(self):
        from wt_myhangar.core import gamemods
        self.assertIsNone(gamemods.enabled(self.CONFIG))
        added = gamemods.set_value(self.CONFIG, "sound", "enable_mod", True)
        self.assertTrue(gamemods.enabled(added))
        self.assertEqual(added.replace("  enable_mod:b=yes\n", ""), self.CONFIG)         # rien d'autre n'a bougé
        flipped = gamemods.set_value(added, "sound", "enable_mod", False)
        self.assertIs(gamemods.enabled(flipped), False)
        self.assertEqual(flipped.count("enable_mod"), 1)
        self.assertEqual(gamemods.read_value(self.CONFIG, "sound", "speakerMode"), "auto")
        self.assertIsNone(gamemods.read_value(self.CONFIG, "sound", "x"))               # « x » est dans graphics

    def test_missing_block_nesting_and_line_endings(self):
        from wt_myhangar.core import gamemods
        self.assertEqual(gamemods.set_value("a:i=1\n", "sound", "enable_mod", True),
                         "a:i=1\nsound{\n  enable_mod:b=yes\n}\n")
        nested = 'sound{\n  inner{\n    q:t="}{"\n  }\n  enable_mod:b=no\n}\n'
        self.assertIs(gamemods.enabled(nested), False)
        self.assertTrue(gamemods.enabled(gamemods.set_value(nested, "sound", "enable_mod", True)))
        crlf = gamemods.set_value(self.CONFIG.replace("\n", "\r\n"), "sound", "useLoopsForGunSound", True)
        self.assertNotIn("\n\n", crlf.replace("\r\n", ""))
        self.assertTrue(all(line.endswith("\r") for line in crlf.split("\n")[:-1]))
        self.assertEqual(gamemods.set_value("", "sound", "n", 3), "sound{\n  n:i=3\n}\n")
        self.assertEqual(gamemods.missing(added := gamemods.set_value(self.CONFIG, "sound", "enable_mod", True),
                                          {"enable_mod": True, "useLoops": True}), {"useLoops": True})
        self.assertEqual(gamemods.missing(added, {"speakerMode": "auto"}), {})

    def test_apply_keeps_a_backup_and_refuses_while_the_game_runs(self):
        import tempfile
        from pathlib import Path
        from unittest import mock
        from wt_myhangar.core import gamemods
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "config.blk"
            path.write_text(self.CONFIG, encoding="utf-8")
            self.assertEqual(gamemods.find_game(folder), folder)
            self.assertTrue(gamemods.writable(folder))
            self.assertIsNone(gamemods.mod_files(folder))
            with mock.patch.object(gamemods, "game_running", return_value=True):
                with self.assertRaises(RuntimeError):
                    gamemods.apply(folder, {"enable_mod": True})
            self.assertEqual(path.read_text(encoding="utf-8"), self.CONFIG)
            with mock.patch.object(gamemods, "game_running", return_value=False):
                gamemods.apply(folder, {"enable_mod": True})
            self.assertTrue(gamemods.enabled(path.read_text(encoding="utf-8")))
            self.assertEqual((Path(folder) / gamemods.BACKUP).read_text(encoding="utf-8"), self.CONFIG)
            (Path(folder) / "sound" / "mod").mkdir(parents=True)
            (Path(folder) / "sound" / "mod" / "a.bank").write_text("x")
            self.assertEqual(gamemods.mod_files(folder), 1)

    def test_other_blocks_such_as_debug(self):
        import tempfile
        from pathlib import Path
        from unittest import mock
        from wt_myhangar.core import gamemods
        text = 'sound{\n  a:b=yes\n}\ndebug{\n  x:i=1\n}\n'
        added = gamemods.set_value(text, "debug", "testLocalization", True)
        self.assertEqual(added, 'sound{\n  a:b=yes\n}\ndebug{\n  x:i=1\n  testLocalization:b=yes\n}\n')
        self.assertIsNone(gamemods.enabled(added, "sound", "testLocalization"))
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(gamemods, "game_running", return_value=False):
            (Path(folder) / "config.blk").write_text(text, encoding="utf-8")
            gamemods.apply(folder, {"testLocalization": True}, "debug")
            self.assertEqual((Path(folder) / "config.blk").read_text(encoding="utf-8"), added)
            self.assertEqual(gamemods.missing(added, {"testLocalization": True}, "debug"), {})
            (Path(folder) / "lang").mkdir()
            self.assertEqual(gamemods.mod_files(folder, ("lang",)), 0)

    def test_catalogue_merges_and_ignores_bad_entries(self):
        import json
        from wt_myhangar.config import ASSETS_DIR
        from wt_myhangar.core import gamemods
        bundled = json.loads((ASSETS_DIR / "mods.json").read_text(encoding="utf-8"))
        mods = gamemods.load_catalogue(bundled)
        self.assertEqual([m["id"] for m in mods],
                         ["opex", "rcsm", "phmm", "opex-ru", "opex-us", "opex-fr", "opex-de"])
        voices = [m["id"] for m in mods if "voice" in m["tags"]]
        self.assertEqual(voices, ["opex-ru", "opex-us", "opex-fr", "opex-de"])
        self.assertTrue(all(m["url"].startswith(("https://live.warthunder.com/", "https://opex-sound-mod.com/")) for m in mods))
        self.assertEqual([m["id"] for m in gamemods.load_catalogue(bundled, kind="lang")], ["wthlm", "thcd", "scam", "wthat", "ifn1", "designate", "gup-names"])
        self.assertEqual([m["id"] for m in gamemods.load_catalogue(bundled, kind="sights")], ["rastmust", "wojtek-universal", "potatochips-ussr"])
        self.assertEqual(gamemods.load_catalogue(bundled, kind="unknown"), [])
        warned = {m["id"] for kind in ("sound", "lang") for m in gamemods.load_catalogue(bundled, kind=kind)
                  if m["warning"]}
        self.assertEqual(warned, {"opex", "rcsm", "wthlm", "thcd", "scam", "wthat", "ifn1", "designate", "gup-names"})                    # mods qui s'excluent mutuellement
        mine = {"sound": [{"id": "rcsm", "name": "Mine", "config": {"useLoopsForGunSound": True, "bad": [1]}},
                          {"name": "no id"}, "junk"]}
        merged = {m["id"]: m for m in gamemods.load_catalogue(bundled, mine)}
        self.assertEqual(merged["rcsm"]["name"], "Mine")
        self.assertEqual(merged["rcsm"]["config"], {"useLoopsForGunSound": True})
        tagged = gamemods.load_catalogue({"sound": [{"id": "t", "name": "T", "tags": [" Voice ", 3, ""]}]})
        self.assertEqual(tagged[0]["tags"], ["voice"])
        self.assertEqual(gamemods.load_catalogue(None, "x"), [])


if __name__ == "__main__":
    unittest.main()


class AlertsTest(unittest.TestCase):
    def test_unseen_and_remember(self):
        from wt_myhangar.core import alerts
        items = [{"id": 5}, {"id": 4}, {"id": 3}]
        self.assertEqual([i["id"] for i in alerts.unseen(items, [4, 3])], [5])
        self.assertEqual(alerts.unseen(items, None), items)
        self.assertEqual(alerts.remember(items, [9, 3]), [9, 5, 4, 3])

    def test_estimate_change(self):
        import datetime as dt
        from wt_myhangar.core import alerts
        a = alerts.estimate_key([{"version": "2.63", "expected": dt.date(2026, 12, 16)}])
        b = alerts.estimate_key([{"version": "2.63", "expected": dt.date(2026, 12, 18)}])
        self.assertEqual(a, "2.63|2026-12-16")
        self.assertIsNone(alerts.estimate_change("", a))      # première fois : pas d'alerte
        self.assertIsNone(alerts.estimate_change(a, a))
        self.assertEqual(alerts.estimate_change(a, b), ("2.63", dt.date(2026, 12, 18)))
        self.assertEqual(alerts.estimate_key([]), "")


class CompareDeltaTest(unittest.TestCase):
    def test_delta_text(self):
        from wt_myhangar.core.specs import delta_text
        self.assertEqual(delta_text(45, 51.5, 1, "km/h"), "+6.5 km/h")
        self.assertEqual(delta_text(16.0, 11.6, 1, "t"), "-4.4 t")
        self.assertEqual(delta_text(3, 3, 0), "=")
        self.assertEqual(delta_text(None, 3, 0), "—")
        self.assertEqual(delta_text(155, 400, 0, "hp"), "+245 hp")


class BackupTest(unittest.TestCase):
    def test_round_trip_and_validation(self):
        from wt_myhangar.core import backup
        data = {"owned": ["a", "b"], "lineups": [{"id": "x"}], "trackers": [], "grind": {"target": "t"},
                "language": "fr", "accent": "orange"}
        raw = backup.export(data, "0.8.3")
        found = backup.parse(raw)
        self.assertEqual(found["owned"], ["a", "b"])
        self.assertEqual(found["lineups"][0]["vehicles"], [])
        self.assertEqual(found["grind"]["compare"]["b"]["nation"], "usa")
        self.assertNotIn("language", found)                  # réglages propres à l'ordinateur
        for bad in (b"not json", b"{}", b'{"app":"wt-myhangar","format":1,"data":{"owned":"x"}}',
                    b'{"app":"wt-myhangar","format":9,"data":{"owned":[]}}',
                    b'{"app":"wt-myhangar","format":1,"data":{"owned":[1]}}',
                    b'{"app":"wt-myhangar","format":1,"data":{}}'):
            with self.assertRaises(ValueError):
                backup.parse(bad)

    def test_nested_sections_are_validated(self):
        import json
        from wt_myhangar.core import backup
        invalid = (
            {"grind": {"progress": {"a": "bad"}}},
            {"grind": {"compare": {"a": {"nation": 3}}}},
            {"lineups": [{"id": "x", "vehicles": "a"}]},
            {"trackers": [{"target": "many"}]},
            {"squadron": {"weekly": "many"}},
            {"roster": {"slots": "eight"}},
            {"lfg": {"places": []}},
        )
        for data in invalid:
            raw = json.dumps({"app": "wt-myhangar", "format": 1, "data": data}).encode()
            with self.assertRaises(ValueError):
                backup.parse(raw)


class VehicleStatsTest(unittest.TestCase):
    def battle(self, time, status, vehicles, kills=1, deaths=1):
        return {"time": time, "status": status, "vehicles": vehicles, "kills": kills, "deaths": deaths,
                "score": 100, "mine": 10, "top": 10, "mode": 1}

    def test_by_vehicle_and_ranking(self):
        from wt_myhangar.core import career
        battles = [self.battle(1, "fail", ["a"]), self.battle(2, "fail", ["a", "b"]), self.battle(3, "success", ["a"]),
                   self.battle(4, "success", ["b"])]
        rows = {r["id"]: r for r in career.by_vehicle(battles)}
        self.assertEqual((rows["a"]["battles"], rows["a"]["losses"], rows["a"]["wins"]), (3, 2, 1))
        self.assertEqual([r["id"] for r in career.ranked(list(rows.values()), "losses")], ["a", "b"])
        self.assertEqual([r["id"] for r in career.ranked(list(rows.values()), "worst")], ["a"])  # b : 2 parties < 3
        self.assertEqual(career.by_vehicle(battles, {"b"})[0]["id"], "b")

    def test_period(self):
        from wt_myhangar.core import career
        battles = [{"time": 1000}, {"time": 1000 + 10 * 86400}]
        now = 1000 + 11 * 86400
        self.assertEqual(len(career.in_period(battles, 7, now)), 1)
        self.assertEqual(len(career.in_period(battles, None, now)), 2)


class PackagingTest(unittest.TestCase):
    def test_versions_agree(self):
        """pyproject, paquets et flake doivent annoncer la même version."""
        import re
        from pathlib import Path
        from wt_myhangar import __version__
        root = Path(__file__).resolve().parent.parent
        expected = {
            "pyproject.toml": r'^version = "(.*)"',
            "packaging/package.nix": r'version = "(.*)";',
            "packaging/PKGBUILD": r"^pkgver=(.*)",
            "packaging/wt-myhangar.spec": r"global ver ([0-9.]+)",
        }
        for name, pattern in expected.items():
            found = re.search(pattern, (root / name).read_text(), re.M).group(1)
            self.assertEqual(found, __version__, name)
        self.assertIn(f"## [{__version__}]", (root / "CHANGELOG.md").read_text())

    def test_metainfo(self):
        """Le fichier AppStream est du XML valide, à jour avec la version et installé par le Makefile."""
        import xml.etree.ElementTree as ET
        from pathlib import Path
        from wt_myhangar import APP_ID, __version__
        root = Path(__file__).resolve().parent.parent
        component = ET.parse(root / "data" / f"{APP_ID}.metainfo.xml").getroot()
        self.assertEqual(component.findtext("id"), APP_ID)
        self.assertEqual(component.find("launchable").text, f"{APP_ID}.desktop")
        self.assertEqual(component.findtext("project_license"), "MIT")
        releases = component.findall("releases/release")
        self.assertEqual(releases[0].get("version"), __version__)
        self.assertTrue(all(r.get("date") for r in releases))
        self.assertTrue(component.findall("screenshots/screenshot"))
        for shot in component.findall("screenshots/screenshot/image"):
            self.assertTrue((root / "docs" / "screenshots" / shot.text.rsplit("/", 1)[1]).exists(), shot.text)
        self.assertIn("metainfo", (root / "Makefile").read_text())
        self.assertIn("metainfo", (root / "packaging" / "wt-myhangar.spec").read_text())


class HistoryBalanceTest(unittest.TestCase):
    def data(self):
        from wt_myhangar.gamedata import GameData, Vehicle

        def v(i, nation, branch, rank, parent="", kind="tree"):
            return Vehicle(i, i.upper(), nation, branch, rank, [1.0 + rank] * 3, kind, "tank", 100, 100, 0,
                           parent, 0, rank, 1.0, [1] * 3, [0] * 3)

        vehicles = [v("a1", "usa", "army", 1), v("a2", "usa", "army", 2, "a1"), v("a3", "usa", "army", 3, "a2"),
                    v("p1", "usa", "aviation", 1), v("g1", "germany", "army", 1), v("g2", "germany", "army", 2, "g1"),
                    v("pr", "usa", "army", 5, kind="premium")]
        return GameData("t", vehicles, {}, {})

    def battles(self):
        def b(time, mine, status, vehicles, map_id, mode=1):
            return {"time": time, "mode": mode, "nation": "usa", "mine": mine, "top": mine + 3, "status": status,
                    "kills": 2, "deaths": 1, "assists": 0, "score": 300, "vehicles": vehicles, "map": map_id}
        return [b(1, 12, "success", ["a1"], "berlin"), b(2, 12, "fail", ["a1", "p1"], "berlin"),
                b(3, 15, "success", ["p1"], "fiji"), b(4, 15, "", ["a2"], "")]

    def test_filters(self):
        from wt_myhangar.core import history
        data, battles = self.data(), self.battles()
        self.assertEqual([b["time"] for b in history.select(data, battles)], [4, 3, 2, 1])
        self.assertEqual(len(history.select(data, battles, result="success")), 2)
        self.assertEqual(len(history.select(data, battles, vehicle="a1")), 2)
        self.assertEqual(len(history.select(data, battles, br=history.played_br(battles[2]))), 2)
        self.assertEqual(len(history.select(data, battles, branch="air")), 1)
        self.assertEqual(len(history.select(data, battles, map_id="berlin")), 2)
        self.assertEqual(len(history.select(data, battles, mode=0)), 0)

    def test_by_map(self):
        from wt_myhangar.core import history
        rows = dict(history.by_map(self.battles()))
        self.assertEqual(list(rows), ["berlin", "fiji"])         # un combat sans carte est ignoré
        self.assertEqual(rows["berlin"]["battles"], 2)
        self.assertEqual(rows["berlin"]["win_rate"], 50)
        self.assertEqual(history.map_name("sector_montmedy_snow"), "Sector Montmedy Snow")

    def test_balance(self):
        from wt_myhangar.core import balance
        data = self.data()
        owned = {"a1", "a2", "p1", "pr"}
        usa = balance.coverage(balance.tree_vehicles(data, "usa"), owned)
        self.assertEqual((usa["total"], usa["owned"], usa["top_rank"]), (4, 3, 2))   # le premium n'est pas compté
        rows = balance.by_nation(data, owned)
        self.assertEqual([n for n, _c in rows], ["usa", "germany"])
        self.assertEqual(balance.next_step(data, owned, "usa", "army").id, "a3")
        self.assertIsNone(balance.next_step(data, owned, "usa", "aviation"))
        weak = balance.to_strengthen(data, owned)
        self.assertEqual([(n, b) for n, b, _c in weak], [("usa", "army"), ("usa", "aviation")])  # l'Allemagne n'est pas entamée
        self.assertEqual([r for r, _c in balance.by_rank(data, owned, "usa", "army")], [1, 2, 3])

    def test_map_in_header(self):
        import struct
        from wt_myhangar import replays
        header = bytearray(1224)
        header[8:8 + 27] = b"levels/avg_soviet_range.bin\0"
        self.assertEqual(replays.map_of(bytes(header)), "soviet_range")
        header[8:8 + 20] = b"levels/avn_fiji.bin\0".ljust(20, b"\0")
        self.assertEqual(replays.map_of(bytes(header)), "fiji")


class HabitsRecapTest(unittest.TestCase):
    @staticmethod
    def battle(when, status, map_id="berlin", kind="domination"):
        import datetime as dt
        return {"time": dt.datetime(*when).timestamp(), "mode": 1, "nation": "usa", "mine": 12, "top": 14,
                "status": status, "kills": 1, "deaths": 1, "assists": 0, "score": 100, "vehicles": [],
                "map": map_id, "kind": kind}

    def test_streaks(self):
        from wt_myhangar.core import habits
        seq = ["success", "success", "fail", "", "fail", "fail", "fail", "success"]
        battles = [self.battle((2026, 12, 1, 10, i), s) for i, s in enumerate(seq)]
        run = habits.streaks(battles)
        self.assertEqual((run["current"], run["current_kind"], run["wins"], run["losses"]), (1, "success", 2, 4))   # la partie sans résultat ne coupe pas une série
        self.assertEqual(habits.streaks([])["current"], 0)

    def test_slots_and_days(self):
        from wt_myhangar.core import habits
        battles = [self.battle((2026, 12, 19, 23, 0), "success"),    # samedi soir
                   self.battle((2026, 12, 19, 2, 0), "fail"),        # samedi nuit
                   self.battle((2026, 12, 20, 13, 0), "success")]    # dimanche après-midi
        self.assertEqual([k for k, _p in habits.by_slot(battles)], ["night", "afternoon", "evening"])
        self.assertEqual([(d, p["battles"]) for d, p in habits.by_weekday(battles)], [(5, 2), (6, 1)])

    def test_map_ranking_needs_enough_battles(self):
        from wt_myhangar.core import history
        good = [self.battle((2026, 12, 1, 10, i), "success", "fiji") for i in range(5)]
        bad = [self.battle((2026, 12, 2, 10, i), "fail", "berlin") for i in range(4)] \
            + [self.battle((2026, 12, 2, 11, 0), "success", "berlin")]
        few = [self.battle((2026, 12, 3, 10, i), "fail", "rare") for i in range(2)]
        best, worst = history.map_extremes(good + bad + few)
        self.assertEqual((best[0], worst[0]), ("fiji", "berlin"))
        self.assertEqual([n for n, _p in history.weak_maps(good + bad + few)], ["berlin"])
        self.assertEqual(history.map_extremes(good), (None, None))
        self.assertEqual(history.by_kind(good)[0][0], "domination")
        self.assertEqual(len(history.select(None, good + bad, kind="conquest")), 0)

    def test_recap(self):
        import datetime as dt
        from wt_myhangar.core import recap
        now = dt.datetime(2026, 12, 20, 12, 0)
        battles = [self.battle((2026, 12, 19, 10, 0), "success", "fiji"), self.battle((2026, 12, 18, 10, 0), "fail", "fiji"),
                   self.battle((2026, 12, 1, 10, 0), "success", "berlin")]          # trop ancien
        log = [{"vehicle": "a", "date": "2026-12-10", "rp": 1000}, {"vehicle": "a", "date": "2026-12-19", "rp": 4000},
               {"vehicle": "b", "date": "2026-12-18", "rp": 500}, {"vehicle": "b", "date": "2026-12-19", "rp": 900},
               {"vehicle": "c", "date": "2026-12-01", "rp": 70}]
        week = recap.week(battles, log, now)
        self.assertEqual((week["battles"], week["win_rate"], week["top_map"]), (2, 50, "fiji"))
        self.assertEqual(week["rp"], 3000 + 400)       # « b » n'a pas de point avant la semaine : on part de son premier relevé
        self.assertEqual(recap.week([], [], now)["battles"], 0)

    def test_csv_and_kind(self):
        import csv
        import io
        from wt_myhangar import replays
        from wt_myhangar.core import history
        battle = self.battle((2026, 12, 19, 10, 0), "success", "=cmd")
        battle["vehicles"] = ["x"]
        rows = list(csv.reader(io.StringIO(history.to_csv(HistoryBalanceTest().data(), [battle]))))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1][4], "'=cmd")             # pas de formule dans un tableur
        self.assertEqual(rows[1][-1], "x")
        header = bytearray(1224)
        for text, kind in ((b"air_ground_Conq", "conquest"), (b"domination", "domination"), (b"", "other")):
            header[0x3C8:0x3C8 + 40] = text.ljust(40, b"\0")
            self.assertEqual(replays.kind_of(bytes(header)), kind)


class StandingTest(unittest.TestCase):
    @staticmethod
    def battle(**fields):
        base = {"time": 1, "mode": 1, "nation": "usa", "mine": 12, "top": 12, "status": "success", "kills": 1,
                "deaths": 1, "assists": 0, "score": 100, "vehicles": [], "players": 32, "place": 10,
                "team_place": 5, "team_players": 16, "share": 6.0, "squad": 1, "mates": [], "ally_rank": 38.0,
                "ally_n": 16, "enemy_rank": 38.0, "enemy_n": 16, "air": 1, "ground": 2, "naval": 0, "bots": 0,
                "team_kills": 0, "captures": 0, "zone_damage": 0, "award_damage": 0, "evades": 0, "intercepts": 0}
        return {**base, **fields}

    def test_placement(self):
        from wt_myhangar.core import standing
        battles = [self.battle(place=1, team_place=1, share=30.0), self.battle(place=20, team_place=10, share=2.0),
                   {"status": "success"}]                  # replay ancien sans place : ignoré
        result = standing.placement(battles)
        self.assertEqual((result["battles"], result["best"], result["team_first"], result["team_top3"]), (2, 1, 50, 50))
        self.assertEqual(result["place"], 10.5)
        self.assertEqual(standing.placement([])["battles"], 0)

    def test_squad_and_regulars(self):
        from wt_myhangar.core import standing
        mate = [["7", "Alice"]]
        battles = [self.battle(squad=2, mates=mate), self.battle(squad=2, mates=mate, status="fail"),
                   self.battle(squad=2, mates=mate), self.battle(squad=4, mates=[["8", "Bob"]]), self.battle()]
        self.assertEqual([(s, p["battles"]) for s, p in standing.squad_split(battles)], [(1, 1), (2, 3), (3, 1)])
        regulars = standing.regulars(battles)
        self.assertEqual([(n, p["battles"]) for n, p in regulars], [("Alice", 3)])      # Bob : 1 seul combat

    def test_strength(self):
        from wt_myhangar.core import standing
        weak = self.battle(ally_rank=37.0, enemy_rank=38.5)
        even = self.battle(ally_rank=38.4, enemy_rank=38.0)
        strong = self.battle(ally_rank=40.0, enemy_rank=38.0)
        unknown = self.battle(enemy_n=2)
        self.assertIsNone(standing.strength_gap(unknown))
        self.assertEqual([k for k, _p in standing.by_strength([strong, weak, even, unknown])],
                         ["weaker", "even", "stronger"])

    def test_combat_average(self):
        from wt_myhangar.core import standing
        average = standing.combat([self.battle(air=2, captures=1), self.battle(air=0, captures=0)])
        self.assertEqual((average["air"], average["captures"], average["ground"]), (1, 0.5, 2))
        self.assertEqual(standing.combat([{"status": "success"}]), {})

    def test_replay_fields(self):
        from wt_myhangar import replays

        def player(uid, team, score, squad, **extra):
            return {"userId": str(uid), "name": f"p{uid}", "team": team, "score": score, "squadId": squad, **extra}
        results = {"player": [player(1, 1, 500, 10, kills=2, groundKills=1, aiKills=3, captureZone=1),
                              player(2, 1, 300, 10), player(3, 1, 200, 0), player(4, 2, 900, 20),
                              player(5, 2, 100, 21), player(6, 0, 50, 0)]}
        info = [{"id": i, "team": 1 if i < 4 else 2, "mrank": 30 + i} for i in range(1, 6)]
        extra = replays._standing(results, "1", info, {"team": 1}, include_squadmates=True)
        private = replays._standing(results, "1", info, {"team": 1})
        self.assertEqual(private["mates"], [])
        self.assertEqual((extra["players"], extra["place"], extra["team_place"], extra["team_players"]), (5, 2, 1, 3))
        self.assertEqual((extra["squad"], extra["mates"], extra["share"]), (2, [["2", "p2"]], 50.0))
        self.assertEqual((extra["air"], extra["ground"], extra["bots"], extra["captures"]), (2, 1, 3, 1))
        self.assertEqual((extra["ally_rank"], extra["ally_n"], extra["enemy_rank"], extra["enemy_n"]), (32.0, 3, 34.5, 2))


class LineupTest(unittest.TestCase):
    def test_exact_lineups(self):
        from wt_myhangar.core import history, lineups
        data = HistoryBalanceTest().data()

        def b(time, vehicles, status):
            return {"time": time, "mode": 1, "nation": "usa", "mine": 12, "top": 12, "status": status, "kills": 1,
                    "deaths": 1, "assists": 0, "score": 100, "vehicles": vehicles}
        battles = [b(1, ["a1", "a2"], "success"), b(2, ["a2", "a1"], "fail"),     # même alignement, autre ordre
                   b(3, ["a1", "a2", "a3"], "success"), b(4, [], "success")]
        key = lineups.key_of(["a2", "a1"])
        self.assertEqual(key, "a1|a2")
        rows = lineups.rows(battles)
        self.assertEqual([(k, p["battles"]) for k, p in rows], [("a1|a2", 2), ("a1|a2|a3", 1)])
        self.assertEqual(len(history.select(data, battles, lineup=key)), 2)
        self.assertEqual(lineups.label(data, key, {}, []), "A1, A2")
        self.assertEqual(lineups.label(data, "a1|a2|a3|p1", {}, []), "A1, A2, A3 +1")
        saved = [{"vehicles": ["a2", "a1"], "name": "Mon roster"}]
        self.assertEqual(lineups.label(data, key, {}, saved), "Mon roster")
        self.assertEqual(lineups.label(data, key, {key: "Favori"}, saved), "Favori")


class OpponentsTest(unittest.TestCase):
    def test_presence_in_enemy_lineups(self):
        from wt_myhangar.core import opponents
        data = HistoryBalanceTest().data()
        battle = {"enemies": [["a1", "g1"]] * 12 + [["g1"]] * 8, "allies": [["a1"]] * 10, "status": "success"}
        rows = opponents.most_seen([battle])
        self.assertEqual([(v, round(e), round(a)) for v, e, a in rows], [("g1", 100, 0), ("a1", 60, 100)])
        self.assertEqual(opponents.observed([battle]), 20)
        self.assertEqual(opponents.most_seen([{"enemies": [["a1"]] * 19}]), [])       # trop peu d'alignements
        self.assertEqual(opponents.most_seen([{"status": "success"}]), [])             # ancien cache, sans alignements
        nations = dict(opponents.by_nation(data, [battle]))
        self.assertAlmostEqual(nations["germany"], 100 * 20 / 32)
        self.assertAlmostEqual(nations["usa"], 100 * 12 / 32)

    def test_lineups_read_from_replay(self):
        from wt_myhangar import replays
        players = [{"id": 1, "team": 1, "mrank": 30, "crafts": {"0": "a", "1": "b"}},
                   {"id": 2, "team": 1, "mrank": 30, "crafts": {"0": "c"}},
                   {"id": 3, "team": 2, "mrank": 31, "crafts": {"0": "d", "1": "d", "2": "e"}},
                   {"id": 4, "team": 0, "mrank": 31, "crafts": {"0": "z"}}]
        extra = replays._standing({}, "1", players, players[0])
        self.assertEqual(extra["enemies"], [["d", "e"]])        # l'équipe 0 et les doublons sont écartés
        self.assertEqual(extra["allies"], [["c"]])               # on ne compte pas son propre alignement


class SessionsTest(unittest.TestCase):
    @staticmethod
    def battle(ident, minutes, status="success", nation="usa"):
        return {"session": str(ident), "time": 1_800_000_000 + minutes * 60, "status": status, "nation": nation,
                "mode": 1, "mine": 12, "top": 12, "kills": 1, "deaths": 1, "assists": 0, "score": 100, "vehicles": []}

    def battles(self):
        # session 1 : 0, 30, 100 min (écarts 30 et 70) ; session 2 : 300 et 380 min (écart 80) ; session 3 : 600
        return [self.battle(i, m) for i, m in enumerate((0, 30, 100, 300, 380, 600), 1)]

    def test_split_and_rank(self):
        from wt_myhangar.core import sessions
        tags = sessions.tag(list(reversed(self.battles())))            # l'ordre d'entrée ne compte pas
        self.assertEqual([tags[str(i)] for i in range(1, 7)], [(1, 1), (1, 2), (1, 3), (2, 1), (2, 2), (3, 1)])
        self.assertEqual(sessions.tag(self.battles(), gap=60 * 60)["3"], (2, 1))      # 70 min > 60 min

    def test_filters_do_not_split_sessions(self):
        from wt_myhangar.core import sessions
        battles = self.battles()
        battles[1]["nation"] = "germany"
        tags = sessions.tag(battles)
        shown = [b for b in battles if b["nation"] == "usa"]            # le combat du milieu est masqué
        self.assertEqual([(n, len(part)) for n, part in sessions.groups(shown, tags)], [(3, 1), (2, 2), (1, 2)])
        self.assertEqual(sessions.overview(shown, tags)["count"], 3)

    def test_overview_and_stages(self):
        from wt_myhangar.core import sessions
        battles = self.battles()
        tags = sessions.tag(battles)
        total = sessions.overview(battles, tags)
        self.assertEqual((total["count"], total["most"], total["longest"]), (3, 3, 100 * 60))
        self.assertAlmostEqual(total["average"], 2.0)
        self.assertEqual(sessions.overview([], tags), {"count": 0})
        long_run = [self.battle(i, i * 10, "success" if i < 6 else "fail") for i in range(1, 13)]
        stages = dict(sessions.by_stage(long_run, sessions.tag(long_run)))
        self.assertEqual(sorted(stages), [(1, 3), (4, 6), (7, 9), (10, 10 ** 6)])
        self.assertEqual((stages[(1, 3)]["win_rate"], stages[(7, 9)]["win_rate"]), (100, 0))
        self.assertEqual([k for k, _p in sessions.by_stage(battles, tags)], [(1, 3)])      # 6 combats : un seul palier assez fourni


class PeriodScanTest(unittest.TestCase):
    RELEASES = [{"version": "2.61", "name": "A", "release": "2026-08-01"},
                {"version": "2.62", "name": "B", "release": "2026-10-20"},
                {"version": "2.63", "name": "C", "release": "2026-12-16"},
                {"version": "2.64", "name": "", "release": None}]          # pas encore sortie

    def test_released_skips_the_future(self):
        import datetime as dt
        from wt_myhangar.core import history
        today = dt.date(2026, 12, 20)
        self.assertEqual([r["version"] for r in history.released(self.RELEASES, today)], ["2.63", "2.62", "2.61"])
        self.assertEqual([r["version"] for r in history.released(self.RELEASES, today, 1)], ["2.63"])
        self.assertEqual([r["version"] for r in history.released(self.RELEASES, dt.date(2026, 12, 1))], ["2.62", "2.61"])

    def test_period_bounds(self):
        import datetime as dt
        from wt_myhangar.core import history
        today = dt.date(2026, 12, 20)
        midnight = lambda y, m, d: dt.datetime(y, m, d).timestamp()
        self.assertEqual(history.period("", self.RELEASES, today), (None, None))
        self.assertEqual(history.period("7d", self.RELEASES, today), (midnight(2026, 12, 14), None))     # aujourd'hui compris
        self.assertEqual(history.period("update:2.63", self.RELEASES, today), (midnight(2026, 12, 16), None))
        self.assertEqual(history.period("update:9.99", self.RELEASES, today), (None, None))
        self.assertEqual(history.period("custom", self.RELEASES, today, "2026-12-01", "2026-12-05"),
                         (midnight(2026, 12, 1), midnight(2026, 12, 6)))                                 # fin incluse
        self.assertEqual(history.period("custom", self.RELEASES, today, "n'importe quoi", ""), (None, None))

    def test_select_by_dates(self):
        import datetime as dt
        from wt_myhangar.core import history
        def b(day):
            return {"time": dt.datetime(2026, 12, day, 12).timestamp(), "mode": 1, "nation": "usa", "mine": 12,
                    "top": 12, "status": "success", "vehicles": []}
        battles = [b(1), b(10), b(16), b(20)]
        since, until = history.period("custom", [], dt.date(2026, 12, 20), "2026-12-10", "2026-12-16")
        self.assertEqual(len(history.select(None, battles, since=since, until=until)), 2)
        self.assertEqual(len(history.select(None, battles, since=history.period("update:2.63", self.RELEASES,
                                                                                dt.date(2026, 12, 20))[0])), 2)

    def test_fingerprint_changes_with_new_replay(self):
        import tempfile
        from pathlib import Path
        from wt_myhangar import replays
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(replays.fingerprint(folder), (0, 0))
            (Path(folder) / "a.wrpl").write_bytes(b"x")
            first = replays.fingerprint(folder)
            self.assertEqual(first[0], 1)
            (Path(folder) / "sub").mkdir()
            (Path(folder) / "sub" / "b.wrpl").write_bytes(b"y")
            (Path(folder) / "note.txt").write_bytes(b"z")                # ignoré
            self.assertEqual(replays.fingerprint(folder)[0], 2)


class AboveSortTest(unittest.TestCase):
    @staticmethod
    def battle(time, **fields):
        base = {"time": time, "mode": 1, "nation": "usa", "mine": 36, "top": 36, "status": "success", "kills": 1,
                "deaths": 1, "assists": 0, "score": 100, "vehicles": [], "players": 32, "place": 10,
                "above": 0, "known": 31}
        return {**base, **fields}

    def test_above_count(self):
        from wt_myhangar.core import matchmaking
        self.assertEqual(matchmaking.above_count(self.battle(1, above=4)), 4)                 # tous les rangs sont connus
        self.assertEqual(matchmaking.above_count(self.battle(1, above=3, known=15)), 6)       # 3 sur 15 connus -> ~6 sur 31
        self.assertIsNone(matchmaking.above_count(self.battle(1, above=3, known=5)))          # trop peu de rangs connus
        self.assertIsNone(matchmaking.above_count({"time": 1}))                               # ancien cache

    def test_by_above_and_overview(self):
        from wt_myhangar.core import matchmaking
        battles = [self.battle(1), self.battle(2, above=2), self.battle(3, above=9), self.battle(4, above=5),
                   self.battle(5, known=2)]
        self.assertEqual([k for k, _p in matchmaking.by_above(battles)], ["none", "few", "several", "many"])
        total = matchmaking.above_overview(battles)
        self.assertEqual((total["battles"], total["most"], total["none"]), (4, 9, 25.0))
        self.assertAlmostEqual(total["average"], (0 + 2 + 9 + 5) / 4)
        self.assertEqual(matchmaking.above_overview([{"time": 1}]), {"battles": 0})

    def test_sort(self):
        from wt_myhangar.core import history
        a = self.battle(1, score=500, place=3, kills=0, top=39, above=7)
        b = self.battle(2, score=100, place=20, kills=5)
        c = self.battle(3, score=300, place=1, kills=2, known=0)          # nombre au-dessus inconnu
        battles = [b, c, a]
        order = lambda key: [x["time"] for x in history.sort(battles, key)]
        self.assertEqual(order("newest"), [3, 2, 1])
        self.assertEqual(order("oldest"), [1, 2, 3])
        self.assertEqual(order("score"), [1, 3, 2])
        self.assertEqual(order("place"), [3, 1, 2])
        self.assertEqual(order("kills"), [2, 3, 1])
        self.assertEqual(order("spread"), [1, 3, 2])                      # le plus gros uptier d'abord, puis le plus récent
        self.assertEqual(order("above"), [1, 2, 3])                       # 7 au-dessus, puis 0, puis l'inconnu
        self.assertEqual(order("n'importe quoi"), [3, 2, 1])

    def test_replay_counts_players_above(self):
        from wt_myhangar import replays
        players = [{"id": 1, "team": 1, "mrank": 36, "crafts": {}}, {"id": 2, "team": 1, "mrank": 37, "crafts": {}},
                   {"id": 3, "team": 2, "mrank": 36, "crafts": {}}, {"id": 4, "team": 2, "mrank": 39, "crafts": {}},
                   {"id": 5, "team": 2, "crafts": {}}]                      # rang inconnu : ni compté ni au-dessus
        extra = replays._standing({}, "1", players, players[0])
        self.assertEqual((extra["above"], extra["known"]), (2, 3))


class SalesTest(unittest.TestCase):
    def setUp(self):
        from wt_myhangar.core import sales
        self.sales = sales
        self.catalogue = sales.load_catalogue({"sales": [
            {"id": "x", "name": "X", "years": {
                "2024": {"store": "2024-11-27", "offer": "o24"},
                "2025": {"store": "2025-11-26"},
                "2026": {"store": "2026-11-25"}}},
            {"id": "y", "name": "Y", "years": {"2026": {"store": "2026-05-06"}}}]})

    def test_merge_adds_years(self):
        merged = self.sales.load_catalogue(
            {"sales": [{"id": "x", "name": "X", "years": {"2025": {"store": "2025-11-26"}}}]},
            {"sales": [{"id": "x", "name": "X", "years": {"2026": {"store": "2026-11-25"}}}]})
        self.assertEqual(len(merged), 1)
        self.assertEqual(set(merged[0]["years"]), {2025, 2026})

    def test_estimate_needs_two_years(self):
        history = {2026: dt.date(2026, 5, 6)}
        self.assertIsNone(self.sales.estimate(history, 2027))

    def test_upcoming_estimates_next_year(self):
        found = self.sales.upcoming(self.catalogue, dt.date(2026, 12, 26))
        self.assertEqual([s["id"] for s in found], ["x"])
        x = next(s for s in found if s["id"] == "x")
        part = x["parts"][0]
        self.assertEqual(part["expected"].year, 2027)
        self.assertEqual(part["expected"].weekday(), 2)
        self.assertLessEqual(part["earliest"], part["expected"])
        self.assertGreaterEqual(part["latest"], part["expected"])

    def test_starting_soon(self):
        found = self.sales.upcoming(self.catalogue, dt.date(2026, 12, 26))
        part = next(s for s in found if s["id"] == "x")["parts"][0]
        day = part["expected"] - dt.timedelta(days=2)
        soon = self.sales.starting_soon(self.sales.upcoming(self.catalogue, day), day)
        self.assertTrue(any(s["id"] == "x" for s, _ in soon))
        far = part["expected"] - dt.timedelta(days=30)
        self.assertEqual([s for s, _ in self.sales.starting_soon(self.sales.upcoming(self.catalogue, far), far)
                          if s["id"] == "x"], [])

    def test_bundled_catalogue(self):
        import json
        from wt_myhangar.config import ASSETS_DIR
        data = json.loads((ASSETS_DIR / "sales.json").read_text())
        found = self.sales.upcoming(self.sales.load_catalogue(data), dt.date(2026, 12, 26))
        self.assertGreaterEqual(len(found), 5)


class _LangBase(unittest.TestCase):
    def setUp(self):
        import tempfile
        from pathlib import Path
        from wt_myhangar.core import gamemods, langinstall
        self.li, self.gm, self.Path = langinstall, gamemods, Path
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.game, self.backups = root / "game", root / "backups"
        (self.game / "lang").mkdir(parents=True)
        (self.game / "lang" / "units.csv").write_text("original")
        (self.game / "lang" / "other.csv").write_text("untouched")
        self._running = gamemods.game_running
        gamemods.game_running = lambda: False
        self.addCleanup(setattr, gamemods, "game_running", self._running)

    def zip(self, files):
        import io, zipfile
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            for name, content in files.items():
                archive.writestr(name, content)
        return buffer.getvalue()

    def lang(self, name):
        return self.game / "lang" / name



class LangInstallTest(_LangBase):
    def test_install_and_uninstall_restore_originals(self):
        data = self.zip({"repo-abc/units.csv": "mod", "repo-abc/new/extra.csv": "x", "repo-abc/README.md": "r"})
        manifest = self.li.install(str(self.game), data, "thcd", "31.0", self.backups)
        self.assertEqual(self.lang("units.csv").read_text(), "mod")
        self.assertEqual(self.lang("new/extra.csv").read_text(), "x")
        self.assertFalse(self.lang("README.md").exists())
        self.assertEqual(manifest["replaced"], ["units.csv"])
        self.assertEqual(self.li.read_manifest(str(self.game))["version"], "31.0")
        result = self.li.uninstall(str(self.game), self.backups)
        self.assertEqual(result, {"removed": 2, "kept": 0, "restored": 1})
        self.assertEqual(self.lang("units.csv").read_text(), "original")
        self.assertEqual(self.lang("other.csv").read_text(), "untouched")
        self.assertFalse(self.lang("new").exists())
        self.assertIsNone(self.li.read_manifest(str(self.game)))

    def test_edited_file_is_kept_aside(self):
        self.li.install(str(self.game), self.zip({"units.csv": "mod"}), "m", "1", self.backups)
        self.lang("units.csv").write_text("edited by the user")
        result = self.li.uninstall(str(self.game), self.backups)
        self.assertEqual(result["kept"], 1)
        self.assertEqual(self.lang("units.csv").read_text(), "original")
        kept = list(self.backups.rglob("edited/units.csv"))
        self.assertEqual([p.read_text() for p in kept], ["edited by the user"])

    def test_update_replaces_previous_install(self):
        self.li.install(str(self.game), self.zip({"units.csv": "v1", "old.csv": "old"}), "m", "1", self.backups)
        self.li.install(str(self.game), self.zip({"units.csv": "v2"}), "m", "2", self.backups)
        self.assertEqual(self.lang("units.csv").read_text(), "v2")
        self.assertFalse(self.lang("old.csv").exists())
        self.li.uninstall(str(self.game), self.backups)
        self.assertEqual(self.lang("units.csv").read_text(), "original")

    def test_unsafe_archive_is_refused_before_writing(self):
        for name in ("../evil.csv", "/abs.csv", "a/../../evil.csv", "C:/x.csv"):
            data = self.zip({"units.csv": "mod", name: "bad"})
            with self.assertRaises(ValueError, msg=name):
                self.li.install(str(self.game), data, "m", "1", self.backups)
        self.assertEqual(self.lang("units.csv").read_text(), "original")
        self.assertIsNone(self.li.read_manifest(str(self.game)))

    def test_requires_lang_folder_and_stopped_game(self):
        import shutil
        data = self.zip({"units.csv": "mod"})
        self.gm.game_running = lambda: True
        with self.assertRaises(RuntimeError):
            self.li.install(str(self.game), data, "m", "1", self.backups)
        with self.assertRaises(RuntimeError):
            self.li.uninstall(str(self.game), self.backups)
        self.gm.game_running = lambda: False
        shutil.rmtree(self.game / "lang")
        with self.assertRaises(FileNotFoundError):
            self.li.install(str(self.game), data, "m", "1", self.backups)

    def test_folder_detection(self):
        import io, zipfile
        data = self.zip({"Mod files/localization.blk": "b", "Mod files/a.csv": "a", "Packages/X/y.csv": "y",
                         "README.md": "r"})
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            self.assertEqual([r for _i, r in self.li.plan(archive)], ["a.csv", "localization.blk"])
            self.assertEqual([r for _i, r in self.li.plan(archive, "packages/x")], ["y.csv"])
            with self.assertRaises(FileNotFoundError):
                self.li.plan(archive, "missing")

    def test_tampered_manifest_cannot_delete_outside(self):
        outside = self.game / "keep.txt"
        outside.write_text("precious")
        self.li.install(str(self.game), self.zip({"units.csv": "mod"}), "m", "1", self.backups)
        import json
        path = self.lang(self.li.MANIFEST)
        manifest = json.loads(path.read_text())
        manifest["files"]["../keep.txt"] = self.li.sha1(outside)
        path.write_text(json.dumps(manifest))
        self.li.uninstall(str(self.game), self.backups)
        self.assertEqual(outside.read_text(), "precious")

    def test_release_choice_and_state(self):
        releases = [
            {"tag_name": "2.0", "draft": True},
            {"tag_name": "1.21.00", "published_at": "2026-12-26T17:52:27Z", "assets": [
                {"name": "notes.txt", "browser_download_url": "https://github.com/a/b/releases/download/x/notes.txt"},
                {"name": "WTHLM_1.21.00.zip", "size": 5,
                 "browser_download_url": "https://github.com/a/b/releases/download/1.21.00/WTHLM_1.21.00.zip"}]},
            {"tag_name": "1.20.00", "assets": []}]
        found = self.li.pick_release(releases, r"^WTHLM_.*\.zip$")
        self.assertEqual((found["version"], found["date"], found["name"]), ("1.21.00", "2026-12-26", "WTHLM_1.21.00.zip"))
        tagged = self.li.pick_release([{"tag_name": "v31.0", "assets": [],
                                        "zipball_url": "https://api.github.com/repos/a/b/zipball/v31.0"}])
        self.assertEqual((tagged["version"], tagged["url"][-5:]), ("31.0", "v31.0"))
        self.assertIsNone(self.li.pick_release([{"tag_name": "1", "zipball_url": "https://evil.example/z"}]))
        beta = [{"tag_name": "v0.2.2beta4", "prerelease": True, "assets": [
            {"name": "WTHAT-V0.2.2Beta4.zip", "browser_download_url": "https://github.com/a/b/x.zip"}]}]
        self.assertIsNone(self.li.pick_release(beta))
        self.assertEqual(self.li.pick_release(beta, "", True)["version"], "0.2.2beta4")
        self.assertEqual(self.li.state_of(None, found), "none")
        self.assertEqual(self.li.state_of({"version": "1.20.00"}, found), "update")
        self.assertEqual(self.li.state_of({"version": "1.21.00"}, found), "current")
        self.assertEqual(self.li.state_of({"version": "1.22.00"}, found), "current")
        self.assertEqual(self.li.state_of({"version": "abc"}, found), "update")


class LangPackagesTest(_LangBase):

    def archive(self):
        return self.zip({"Mod files/localization.blk": "blk", "Mod files/WTHLM_units.csv": "base",
                         "Packages/Package_A/a.csv": "a", "Packages/Package_A+B/ab.csv": "ab",
                         "Packages/Package_C/c.csv": "c", "Packages/Package_C/sub/c2.csv": "c2"})

    def test_list_and_install_selected_packages(self):
        data = self.archive()
        self.assertEqual(self.li.packages(data), ["Package_A", "Package_A+B", "Package_C"])
        manifest = self.li.install(str(self.game), data, "w", "1", self.backups, "", ["Package_A", "Package_C"])
        self.assertEqual(manifest["packages"], ["Package_A", "Package_C"])
        self.assertEqual(self.lang("Package_A/a.csv").read_text(), "a")
        self.assertEqual(self.lang("Package_C/sub/c2.csv").read_text(), "c2")
        self.assertEqual(self.lang("WTHLM_units.csv").read_text(), "base")
        self.assertFalse(self.lang("Package_A+B").exists())
        self.li.uninstall(str(self.game), self.backups)
        self.assertEqual(sorted(p.name for p in (self.game / "lang").iterdir()), ["other.csv", "units.csv"])

    def test_base_only_and_unknown_package(self):
        data = self.archive()
        self.li.install(str(self.game), data, "w", "1", self.backups)
        self.assertFalse(self.lang("Package_A").exists())
        with self.assertRaises(ValueError):
            self.li.install(str(self.game), data, "w", "2", self.backups, "", ["Package_Nope"])
        self.assertEqual(self.li.read_manifest(str(self.game))["version"], "1")

    def test_dependencies(self):
        requires = {"Z": ["Y"], "Y": ["X"], "W": ["X"]}
        self.assertEqual(self.li.with_requirements({"Z"}, requires), {"Z", "Y", "X"})
        self.assertEqual(self.li.dependents("X", requires), {"Z", "Y", "W"})
        self.assertEqual(self.li.dependents("Z", requires), set())
        self.assertEqual(self.li.label("Package_Full_Ammo_Names"), "Full Ammo Names")

    def test_catalogue_requires(self):
        import json
        from wt_myhangar.config import ASSETS_DIR
        data = json.loads((ASSETS_DIR / "mods.json").read_text())
        mod = next(m for m in self.gm.load_catalogue(data, None, "lang") if m["id"] == "wthlm")
        self.assertIn("Package_Mandarin", mod["requires"]["Package_Full_Mandarin"])
        self.assertEqual(self.gm.requires("bad"), {})


class PacksTest(_LangBase):
    def setUp(self):
        super().setUp()
        from wt_myhangar.core import packs
        self.packs = packs
        self.target = self.game / "sound" / "mod"
        self.store = self.Path(self.tmp.name) / "store"

    def put(self, mod, files, **kw):
        return self.packs.install(self.target, self.zip(files), mod, "1", self.backups, self.store, (".bank",), **kw)

    def test_two_packs_install_and_uninstall_separately(self):
        self.put("a", {"Pack A/sound/mod/x.bank": "x", "Pack A/sound/mod/y.bank": "y", "Pack A/readme.txt": "r"})
        self.put("b", {"z.bank": "z"})
        self.assertEqual(sorted(p.name for p in self.target.iterdir()), ["x.bank", "y.bank", "z.bank"])
        self.assertEqual(sorted(self.packs.read_all(self.store)), ["a", "b"])
        self.assertEqual(self.packs.uninstall(self.target, "a", self.backups, self.store),
                         {"removed": 2, "kept": 0, "restored": 0})
        self.assertEqual([p.name for p in self.target.iterdir()], ["z.bank"])
        self.assertIsNone(self.packs.read(self.store, "a"))

    def test_conflict_between_packs_is_refused(self):
        self.put("a", {"x.bank": "x"})
        with self.assertRaises(self.packs.Conflict) as caught:
            self.put("b", {"x.bank": "other", "w.bank": "w"})
        self.assertEqual(caught.exception.files, {"x.bank": "a"})
        self.assertEqual((self.target / "x.bank").read_text(), "x")
        self.assertFalse((self.target / "w.bank").exists())
        self.assertIsNone(self.packs.read(self.store, "b"))

    def test_reinstall_same_pack_and_original_restored(self):
        self.target.mkdir(parents=True)
        (self.target / "x.bank").write_text("mine")
        self.put("a", {"x.bank": "v1"})
        self.put("a", {"x.bank": "v2", "n.bank": "n"})
        self.assertEqual((self.target / "x.bank").read_text(), "v2")
        self.packs.uninstall(self.target, "a", self.backups, self.store)
        self.assertEqual((self.target / "x.bank").read_text(), "mine")
        self.assertFalse((self.target / "n.bank").exists())

    def test_ambiguous_archive_and_folder_choice(self):
        files = {"Option A/a.bank": "a", "Option B/b.bank": "b"}
        with self.assertRaises(ValueError):
            self.put("a", files)
        self.put("a", files, folder="Option B")
        self.assertEqual([p.name for p in self.target.iterdir()], ["b.bank"])

    def test_unsafe_and_running(self):
        with self.assertRaises(ValueError):
            self.put("a", {"x.bank": "x", "../evil.bank": "e"})
        self.assertFalse(self.target.exists() and any(self.target.iterdir()))
        self.gm.game_running = lambda: True
        with self.assertRaises(RuntimeError):
            self.put("a", {"x.bank": "x"})


class WtLiveTest(unittest.TestCase):
    def test_versions_and_dates(self):
        from wt_myhangar.core import wtlive
        self.assertEqual(wtlive.find_version("OPEX_v2.3.zip", ""), "2.3")
        self.assertEqual(wtlive.find_version("OPEX-2.3.1.zip", ""), "2.3.1")
        self.assertEqual(wtlive.find_version("x.zip", "Version: 4.0 beta"), "4.0")
        self.assertEqual(wtlive.find_version("x.zip", "nothing here"), "")
        self.assertEqual(wtlive.find_date("Updated 17 September, 2026"), dt.date(2026, 9, 17))
        self.assertEqual(wtlive.find_date("on 2026-02-03"), dt.date(2026, 2, 3))
        self.assertIsNone(wtlive.find_date("31 Smarch 2026"))
        self.assertEqual(wtlive.post_id("https://live.warthunder.com/post/1118327/en/"), "1118327")
        self.assertIsNone(wtlive.post_id("https://example.com/post/12/"))

    def test_release_from_post(self):
        from wt_myhangar.core import wtlive
        post = {"created": "2026-09-01T10:00:00", "description": "<p>Version 2.3 &amp; more - 17 September, 2026</p>",
                "file": {"name": "OPEX_v2.3.zip", "link": "/dl/abcd1234/", "size": "5000"},
                "author": {"nickname": "someone"}}
        found = wtlive.release(post)
        self.assertEqual((found["key"], found["version"], found["date"], found["size"], found["author"]),
                         ("abcd1234", "2.3", "2026-09-17", 5000, "someone"))
        self.assertEqual(found["url"], "https://live.warthunder.com/dl/abcd1234/")
        self.assertIn("&", found["text"])
        for bad in (None, {}, {"file": {}}, {"file": {"link": "https://evil.example/dl/abcd1234/"}},
                    {"file": {"link": "/dl/../x/"}}, {"file": {"link": 3}}):
            self.assertIsNone(wtlive.release(bad))

    def test_latest_with_wrapped_or_plain_answer(self):
        from wt_myhangar.core import wtlive
        post = {"file": {"name": "a.zip", "link": "/dl/hhhh1111/"}, "description": "v1.0"}
        seen = []
        fetch = lambda url, fields: (seen.append((url, fields)), {"data": post})[1]
        self.assertEqual(wtlive.latest("123", fetch)["version"], "1.0")
        self.assertEqual(seen[0][1], {"lang_group": "123", "language": "en"})
        self.assertEqual(wtlive.latest("123", lambda u, f: post)["key"], "hhhh1111")
        self.assertIsNone(wtlive.latest("123", lambda u, f: []))
        with self.assertRaises(ValueError):
            wtlive.latest("12/../3", fetch)


class SightsLayoutTest(_LangBase):
    def setUp(self):
        super().setUp()
        from wt_myhangar.core import packs
        self.packs = packs
        self.target = self.Path(self.tmp.name) / "production" / "UserSights"
        self.store = self.Path(self.tmp.name) / "store"

    def names(self, files):
        self.packs.install(self.target, self.zip(files), "s", "1", self.backups, self.store, (".blk",), layout="sights")
        out = sorted(str(p.relative_to(self.target)) for p in self.target.rglob("*.blk"))
        self.packs.uninstall(self.target, "s", self.backups, self.store)
        return out

    def test_loose_sights_go_to_all_tanks(self):
        self.assertEqual(self.names({"Pack/a.blk": "a", "Pack/b.blk": "b", "Pack/readme.txt": "r"}),
                         ["all_tanks/a.blk", "all_tanks/b.blk"])
        self.assertEqual(self.names({"Pack/Sights/a.blk": "a"}), ["all_tanks/a.blk"])

    def test_vehicle_folders_are_kept(self):
        self.assertEqual(self.names({"Pack/all_tanks/a.blk": "a", "Pack/ussr_t_72b/b.blk": "b"}),
                         ["all_tanks/a.blk", "ussr_t_72b/b.blk"])
        self.assertEqual(self.names({"Pack/ussr_t_72b/b.blk": "b"}), ["ussr_t_72b/b.blk"])

    def test_usersights_folder_is_the_root(self):
        self.assertEqual(self.names({"X/UserSights/all_tanks/a.blk": "a", "X/UserSights/us_m1/b.blk": "b",
                                     "X/other/c.blk": "c"}), ["all_tanks/a.blk", "us_m1/b.blk"])

    def test_accounts(self):
        from wt_myhangar.core import gamemods
        home = self.Path(self.tmp.name) / "cfg"
        (home / "WarThunder" / "Saves" / "222" / "production").mkdir(parents=True)
        (home / "WarThunder" / "Saves" / "111" / "production").mkdir(parents=True)
        (home / "WarThunder" / "Saves" / "333").mkdir(parents=True)
        found = gamemods.sights_accounts(home)
        self.assertEqual([p.parent.name for p in found], ["111", "222"])
        self.assertEqual(gamemods.sights_accounts(home / "none"), [])


class DirectDownloadTest(unittest.TestCase):
    def test_version_from_headers_and_name(self):
        from wt_myhangar.core import modsource
        mod = {"download": "https://example.org/OPEX-Overhaul-2-1-5.zip"}
        heads = lambda url: {"etag": '"abc123"', "last-modified": "Sat, 20 Dec 2026 10:00:00 GMT"}
        found = modsource.direct(mod, heads)
        self.assertEqual((found["version"], found["date"], found["key"], found["name"]),
                         ("2.1.5", "2026-12-20", "abc123", "OPEX-Overhaul-2-1-5.zip"))
        pack = modsource.direct({"download": "https://example.org/OPEX-Crew-pack-FR.zip"},
                                lambda url: {"last-modified": "Sat, 20 Dec 2026 10:00:00 GMT", "content-length": "99"})
        self.assertEqual((pack["version"], pack["key"]), ("", "Sat, 20 Dec 2026 10:00:00 GMT|99"))
        self.assertIsNone(modsource.direct(mod, lambda url: {}))

    def test_download_must_be_https(self):
        from wt_myhangar.core import gamemods
        data = {"sound": [{"id": "a", "name": "A", "download": "http://x/a.zip"},
                          {"id": "b", "name": "B", "download": "https://x/b.zip"}]}
        found = gamemods.load_catalogue(data, kind="sound")
        self.assertEqual([m["download"] for m in found], ["", "https://x/b.zip"])
        from wt_myhangar.core import modsource
        self.assertTrue(modsource.available(found[1]))
