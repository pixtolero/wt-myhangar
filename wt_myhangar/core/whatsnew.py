"""Nouveautés de la version installée, lues dans la copie du CHANGELOG fournie avec l'application."""
import re


def headline(item: str) -> str:
    """La première phrase d'un point : assez pour un résumé."""
    return re.split(r"(?<=\.) (?=[A-Z`])", item, maxsplit=1)[0]


def entries(text: str, version: str) -> list:
    """Les points de la section « ## [version] », sans la mise en forme Markdown ; [] si elle n'existe pas."""
    section = re.search(rf"^## \[{re.escape(version)}\][^\n]*\n(.*?)(?=^## \[|\Z)", text, re.M | re.S)
    if not section:
        return []
    items, open_item = [], False
    for line in section.group(1).splitlines():
        if line.startswith("- "):
            items.append(line[2:].strip())
            open_item = True
        elif open_item and line.startswith("  ") and line.strip():
            items[-1] += " " + line.strip()
        else:
            open_item = False
    return [re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", item).replace("**", "").replace("`", "") for item in items]
