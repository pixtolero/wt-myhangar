"""Ajoute les actualités officielles de warthunder.com à wt_myhangar/assets/news.json.

Usage : python3 tools/update_news.py   (à lancer depuis une machine qui accède à warthunder.com)
"""
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from wt_myhangar.core import news  # noqa: E402

TARGET = ROOT / "wt_myhangar" / "assets" / "news.json"


def main():
    request = urllib.request.Request(news.LISTING, headers={"User-Agent": "wt-myhangar-news/1.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        fresh = news.parse_listing(response.read().decode("utf-8", "replace"))
    if not fresh:
        sys.exit("Aucune actualité reconnue : la page a peut-être changé de structure.")
    known = json.loads(TARGET.read_text(encoding="utf-8"))["items"]
    merged = news.merge(known, fresh)
    TARGET.write_text(json.dumps({"source": news.LISTING, "items": merged}, ensure_ascii=False, indent=1) + "\n",
                      encoding="utf-8")
    print(f"{len(merged) - len(known)} nouvelles entrées, {len(merged)} au total.")


if __name__ == "__main__":
    main()
