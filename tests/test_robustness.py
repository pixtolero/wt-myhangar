import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


class DownloadTest(unittest.TestCase):
    def test_oversized_response_uses_stale_cache_or_fails_cleanly(self):
        from wt_myhangar import net

        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self, size):
                return b"x" * size

        with tempfile.TemporaryDirectory() as folder:
            cache = Path(folder)
            with (patch.object(net, "CACHE_DIR", cache), patch.object(net, "MAX_DOWNLOAD_BYTES", 8),
                  patch("urllib.request.urlopen", return_value=Response())):
                with self.assertRaises(net.Unavailable):
                    net.fetch("https://example.invalid/data", max_age=0)
                path = cache / "http" / net.hashlib.sha1(b"https://example.invalid/data").hexdigest()
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"old")
                self.assertEqual(net.fetch("https://example.invalid/data", max_age=0), b"old")


class GameDataCacheTest(unittest.TestCase):
    def test_corrupt_compact_cache_is_rebuilt(self):
        from wt_myhangar import gamedata, net

        with tempfile.TemporaryDirectory() as folder:
            cache = Path(folder)
            compact = cache / "gamedata.json"
            compact.write_text("not json", encoding="utf-8")

            def fetch(url, max_age=net.DAY):
                if url.endswith("/version"):
                    return b"1"
                if url.endswith("/units.csv"):
                    return b"<ID>;<English>\n"
                raise AssertionError(url)

            with (patch.object(gamedata, "CACHE_DIR", cache), patch.object(gamedata.net, "fetch", side_effect=fetch),
                  patch.object(gamedata.net, "fetch_json", side_effect=[{}, {}, {}])):
                data = gamedata.load()
            self.assertEqual(data.version, "1")
            saved = json.loads(compact.read_text(encoding="utf-8"))
            self.assertEqual((saved["schema"], saved["version"], saved["vehicles"]), (gamedata.SCHEMA, "1", []))


if __name__ == "__main__":
    unittest.main()
