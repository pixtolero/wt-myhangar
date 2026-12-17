"""Convertit l'export CSV du tableur « WT spreadsheet by gszabi99 – Updates » en assets/updates.json.

Usage : python3 tools/import_updates.py updates.csv
"""
import csv
import json
import re
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "wt_myhangar" / "assets" / "updates.json"


def date(text):
    match = re.match(r"(\d{4}-\d{2}-\d{2})", (text or "").strip())
    return match.group(1) if match else None


def main(path):
    releases = []
    with open(path, newline="", encoding="utf-8") as handle:
        for row in csv.reader(handle):
            if len(row) < 7 or not re.fullmatch(r"\d+\.\d+", row[0].strip()):
                continue
            version, name, release = row[0].strip(), row[1].strip(), date(row[2])
            announcement = (row[4] or "").strip()
            releases.append({
                "version": version, "name": "" if name in ("", "-") else name,
                "release": release, "devblog": date(row[6]),
                "announcement": announcement[:16] if date(announcement) else None})
    releases = [r for r in releases if r["release"] or r["devblog"]]
    OUT.write_text(json.dumps({
        "source": "https://docs.google.com/spreadsheets/d/1tLfjD1qd828sre0NWrgO5snCdnZOvCyF4cRG2AQ6EGo (WT spreadsheet by gszabi99, Updates)",
        "note": "release: public release; devblog: first devblog of the update; announcement: UTC. Add new rows at the end.",
        "releases": releases}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(len(releases), "rows ->", OUT)


if __name__ == "__main__":
    main(sys.argv[1])
