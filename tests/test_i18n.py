import ast
import json
import re
import string
import unittest
from pathlib import Path

from wt_myhangar import gamedata, i18n

ROOT = Path(__file__).resolve().parent.parent / "wt_myhangar"


def source_texts() -> set:
    found = set()
    for path in ROOT.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (isinstance(node, ast.Call) and getattr(node.func, "id", "") in ("tr", "N_")
                    and node.args and isinstance(node.args[0], ast.Constant)):
                found.add(node.args[0].value)
            elif (isinstance(node, ast.Call) and getattr(node.func, "id", "") == "tr_in"
                    and len(node.args) > 1 and isinstance(node.args[1], ast.Constant)):
                found.add(node.args[1].value)
    return found


def fields(text: str) -> tuple:
    names = sorted(name for _, name, _, _ in string.Formatter().parse(text) if name)
    return names, sorted(re.findall(r"%[a-zA-Z]", text))


class TranslationTest(unittest.TestCase):
    def test_every_catalog_is_complete_and_keeps_placeholders(self):
        texts = source_texts()
        for code in i18n.LANGUAGES:
            if code == i18n.DEFAULT:
                continue
            catalog = json.loads((ROOT / "assets" / "i18n" / f"{code}.json").read_text(encoding="utf-8"))
            self.assertEqual(set(catalog), texts, code)
            for source, translated in catalog.items():
                self.assertEqual(fields(translated), fields(source), f"{code}: {source}")

    def test_vehicle_names_follow_the_language(self):
        header = "<ID>;<English>;<French>;<Italian>;<German>;<Spanish>;<Russian>\n"
        names = gamedata.parse_names(header + "a_shop;Tiger;Tiger;Tiger;Tiger;Tiger;Тигр\n")
        self.assertEqual(names["en"], {"a": "Tiger"})
        self.assertEqual((names["ru"], names["fr"]), ({"a": "Тигр"}, {}))


if __name__ == "__main__":
    unittest.main()
