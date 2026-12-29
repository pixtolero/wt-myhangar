import json
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from wt_myhangar import replays
from wt_myhangar.core import matchmaking


def uleb(n):
    out = bytearray()
    while True:
        out.append((n & 0x7F) | (0x80 if n > 0x7F else 0))
        n >>= 7
        if not n:
            return bytes(out)


def blk(tree):
    """Encode un dictionnaire au format BLK « FAT », pour fabriquer des replays d'essai."""
    names, data, params, blocks = [], bytearray(), bytearray(), []

    def nid(name):
        if name not in names:
            names.append(name)
        return names.index(name)

    queue = [("", tree)]
    for name, node in queue:                 # la file s'allonge : parcours en largeur
        values = {k: v for k, v in node.items() if not isinstance(v, (dict, list))}
        children = []
        for key, value in node.items():
            if isinstance(value, dict):
                children.append((key, value))
            elif isinstance(value, list):
                children.extend((key, item) for item in value if isinstance(item, dict))
        for key, value in values.items():
            kind, word = (1 if isinstance(value, str) else 12), len(data)
            data.extend(value.encode() + b"\0" if isinstance(value, str) else struct.pack("<q", value))
            params.extend(struct.pack("<II", nid(key) | kind << 24, word))
        block = uleb(nid(name) + 1 if name else 0) + uleb(len(values)) + uleb(len(children))
        if children:
            block += uleb(len(queue))
        blocks.append(block)
        queue.extend(children)
    table = b"".join(n.encode() + b"\0" for n in names)
    return (b"\x01" + uleb(len(names)) + uleb(len(table)) + table + uleb(len(blocks))
            + uleb(len(params) // 8) + uleb(len(data)) + data + params + b"".join(blocks))


def replay(author, crafts, battle_class=b"", session=1, mrank=9, top=12, status="success", with_mate=False):
    header = bytearray(replays.HEADER)
    struct.pack_into("<I", header, 0, replays.MAGIC)
    struct.pack_into("<I", header, replays.RESULTS_OFFSET, len(header) + 16)
    header[replays.BATTLE_CLASS:replays.BATTLE_CLASS + len(battle_class)] = battle_class
    players = {f"__int_{uid}": {"id": uid, "name": f"p{uid}", "country": "country_japan", "mrank": mrank if uid == author else top,
                                "crafts": {f"slot{i}": name for i, name in enumerate(names)}}
               for uid, names in ((99, ["ussr_t_34"]), (author, crafts))}
    header[replays.DIFFICULTY] = 0x75
    struct.pack_into("<Q", header, replays.SESSION, session)
    struct.pack_into("<I", header, replays.START_TIME, 1000 + session)
    result = {"userId": str(author), "navalKills": 2, "deaths": 1, "score": 500}
    if with_mate:
        players[f"__int_{author}"].update(team=1, squadId=10)
        players["__int_8"] = {"id": 8, "name": "Alice", "country": "country_japan", "mrank": top,
                              "team": 1, "squadId": 10, "crafts": {"slot0": "germ_mate"}}
        result.update(team=1, squadId=10)
        result = [result, {"userId": "8", "name": "Alice", "team": 1, "squadId": 10, "score": 100}]
    results = {"authorUserId": str(author), "status": status,
               "player": result, "uiScriptsData": {"playersInfo": players}}
    return bytes(header) + bytes(16) + blk(results)


class ReplayTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.addCleanup(setattr, replays, "CACHE_DIR", replays.CACHE_DIR)
        replays.CACHE_DIR = Path(self.folder.name) / "cache"

    def write(self, name, content):
        (Path(self.folder.name) / name).write_bytes(content)

    def test_only_the_author_vehicles_are_counted(self):
        self.write("a.wrpl", replay(7, ["germ_a", "germ_b"]))
        self.write("b.wrpl", replay(7, ["germ_a"], session=2, mrank=12, status="fail"))
        self.write("copie.wrpl", replay(7, ["germ_a"], session=2, mrank=12, status="fail"))
        self.write("essai.wrpl", replay(7, ["germ_essai"], b"test\0"))
        self.write("abime.wrpl", replay(7, ["germ_c"])[:-40])
        self.write("autre.wrpl", b"pas un replay")
        unfinished = bytearray(replay(7, ["germ_d"]))
        struct.pack_into("<I", unfinished, replays.RESULTS_OFFSET, 0)             # replay sans résultats
        self.write("inacheve.wrpl", bytes(unfinished))
        for _ in range(2):          # la seconde passe lit le cache
            found = replays.scan(self.folder.name)
            self.assertEqual((found["files"], found["read"]), (7, 3))
            # Le bilan est identique avec ou sans cache, et chaque fichier écarté a un motif.
            self.assertEqual(found["skipped"]["unfinished"], 1)
            self.assertEqual(found["skipped"]["test"], 1)
            self.assertEqual(found["skipped"]["invalid"], 1)
            self.assertEqual(sum(found["skipped"].values()) + found["read"], found["files"])
            self.assertEqual(found["skipped"]["unreadable"], 1)
            self.assertEqual(found["problems"], ["abime.wrpl"])
            account = found["accounts"]["7"]
            self.assertEqual((account["name"], account["replays"]), ("p7", 3))
            self.assertEqual(account["vehicles"], {"germ_a": 3, "germ_b": 1})
            battles = account["battles"]            # la copie de la même partie est écartée
            self.assertEqual([(b["mode"], b["mine"], b["top"], b["status"], b["kills"]) for b in battles],
                             [(1, 12, 12, "fail", 2), (1, 9, 12, "success", 2)])
            total = matchmaking.summary(battles)
            self.assertEqual((total["win_rate"], total["kd"], total["top"], total["full"]), (50, 2, 50, 50))
            self.assertAlmostEqual(total["spread"], 0.5)
            self.assertEqual([part["battles"] for part in matchmaking.by_step(battles)], [1, 0, 0, 1])
            self.assertEqual([br for br, _part in matchmaking.by_br(battles)], [4.0, 5.0])

    def test_squadmate_identities_are_opt_in_and_purged(self):
        self.write("a.wrpl", replay(7, ["germ_a"], with_mate=True))
        private = replays.scan(self.folder.name)
        self.assertEqual(private["accounts"]["7"]["battles"][0]["mates"], [])
        identifiable = replays.scan(self.folder.name, include_squadmates=True)
        self.assertEqual(identifiable["accounts"]["7"]["battles"][0]["mates"], [["8", "Alice"]])
        private_path = replays._cache_path(False)
        identifiable_path = replays._cache_path(True)
        self.assertNotEqual(private_path, identifiable_path)
        cached = json.loads(private_path.read_text(encoding="utf-8"))
        for entry in cached.values():
            if entry.get("battle"):
                entry["battle"]["mates"] = [["8", "Alice"]]
        private_path.write_text(json.dumps(cached), encoding="utf-8")
        legacy = replays.CACHE_DIR / "replays-9.json"
        legacy.write_text(json.dumps(cached), encoding="utf-8")
        replays.purge_squadmates()
        self.assertFalse(identifiable_path.exists())
        self.assertFalse(legacy.exists())
        cleaned = json.loads(private_path.read_text(encoding="utf-8"))
        self.assertTrue(all(not entry.get("battle") or entry["battle"]["mates"] == [] for entry in cleaned.values()))
        private_path.write_text("not json", encoding="utf-8")
        replays.purge_squadmates()
        self.assertFalse(private_path.exists())

    def test_stale_caches_are_removed_even_when_squadmates_are_kept(self):
        self.write("a.wrpl", replay(7, ["germ_a"]))
        replays.scan(self.folder.name, include_squadmates=True)
        stale = [replays.CACHE_DIR / f"replays-{n}.json" for n in (8, 9)]
        for path in stale:
            path.write_text(json.dumps({"x": {"battle": {"mates": [["8", "Alice"]]}}}), encoding="utf-8")
        replays.remove_stale_caches()
        self.assertFalse(any(path.exists() for path in stale))
        self.assertTrue(replays._cache_path(True).exists())               # le cache courant est conservé

    def test_remove_stale_caches_keeps_both_current_caches(self):
        replays.CACHE_DIR.mkdir(parents=True, exist_ok=True)
        current = [replays._cache_path(False), replays._cache_path(True)]
        for path in current:
            path.write_text("{}", encoding="utf-8")
        stale = [
            replays.CACHE_DIR / "replays-8.json",
            replays.CACHE_DIR / "replays-9.json",
            replays.CACHE_DIR / "replays-9-squadmates.json",
        ]
        for path in stale:
            path.write_text("{}", encoding="utf-8")
        replays.remove_stale_caches()
        self.assertFalse(any(path.exists() for path in stale))
        self.assertTrue(all(path.exists() for path in current))

    def test_remove_stale_caches_handles_missing_directory(self):
        self.assertFalse(replays.CACHE_DIR.exists())
        replays.remove_stale_caches()
        self.assertFalse(replays.CACHE_DIR.exists())

    def test_remove_stale_caches_handles_deletion_errors(self):
        replays.CACHE_DIR.mkdir(parents=True, exist_ok=True)
        current = replays._cache_path(False)
        current.write_text("{}", encoding="utf-8")
        failing = replays.CACHE_DIR / "replays-8.json"
        removable = replays.CACHE_DIR / "replays-9.json"
        for path in (failing, removable):
            path.write_text("{}", encoding="utf-8")

        real_unlink = Path.unlink
        attempted = []

        def unlink_with_error(path, missing_ok=False):
            attempted.append(path)
            if path == failing:
                raise OSError("permission denied")
            return real_unlink(path, missing_ok=missing_ok)

        with patch.object(Path, "unlink", autospec=True, side_effect=unlink_with_error):
            replays.remove_stale_caches()

        self.assertCountEqual(attempted, [failing, removable])
        self.assertTrue(failing.exists())
        self.assertFalse(removable.exists())
        self.assertTrue(current.exists())

    def test_scan_rebuilds_bad_cache_and_prunes_deleted_files(self):
        path = Path(self.folder.name) / "a.wrpl"
        self.write("a.wrpl", replay(7, ["germ_a"]))
        cache_path = replays._cache_path(False)
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text("not json", encoding="utf-8")
        found = replays.scan(self.folder.name)
        self.assertEqual(found["read"], 1)
        self.assertEqual(len(json.loads(cache_path.read_text(encoding="utf-8"))), 1)
        path.unlink()
        found = replays.scan(self.folder.name)
        self.assertEqual((found["files"], found["read"]), (0, 0))
        self.assertEqual(json.loads(cache_path.read_text(encoding="utf-8")), {})


if __name__ == "__main__":
    unittest.main()
