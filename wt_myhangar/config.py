import os
from pathlib import Path


def _xdg(var: str, fallback: str) -> Path:
    return Path(os.environ.get(var) or Path.home() / fallback) / "wt-myhangar"


CACHE_DIR = _xdg("XDG_CACHE_HOME", ".cache")
DATA_DIR = _xdg("XDG_DATA_HOME", ".local/share")
ASSETS_DIR = Path(__file__).parent / "assets"

RAW = "https://raw.githubusercontent.com"
DATAMINE = f"{RAW}/gszabi99/War-Thunder-Datamine/refs/heads/master"
META_STATS = f"{RAW}/ultra119/WTMETACenter/main/dataset/stats"
BOMBING = f"{RAW}/PablitoEssasito/wt-bombing-calculator/main/src/data"
DAILY = f"{RAW}/ControlNet/wt-data-project.data/master/ts"
THUMBS = os.environ.get("WT_MYHANGAR_THUMBS") or "https://wtvehiclesapi.duckdns.org/assets/techtrees"

# Events and battle passes for the Planner: read from the repository, so they can be added without a new release.
PLANNER_URL = f"{RAW}/pixtolero/wt-myhangar/main/wt_myhangar/assets/planner.json"

# Latest release of this application, used by the update check.
RELEASES_API = "https://api.github.com/repos/pixtolero/wt-myhangar/releases/latest"

# Another project by the author, advertised in the Predictions tab.
ANALYZER_URL = "https://github.com/pixtolero/wt-datamines-auto-analyzer"
