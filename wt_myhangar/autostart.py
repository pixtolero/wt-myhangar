"""Lancement automatique à l'ouverture de session (fichier XDG autostart), en arrière-plan."""
import os
import shlex
import shutil
import sys
from pathlib import Path

APP_ID = "io.github.wt_myhangar.MyHangar"


def available() -> bool:
    """Un Flatpak ne peut pas écrire dans l'autostart de l'hôte : il faudrait passer par le portail."""
    return not os.environ.get("FLATPAK_ID") and not Path("/.flatpak-info").exists()


def path() -> Path:
    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "autostart" / f"{APP_ID}.desktop"


def command() -> str:
    """Commande à lancer : le lanceur installé, sinon l'interpréteur courant."""
    launcher = shutil.which("wt-myhangar")
    return shlex.quote(launcher) if launcher else f"{shlex.quote(sys.executable)} -m wt_myhangar"


def enabled() -> bool:
    try:
        text = path().read_text(encoding="utf-8")
    except OSError:
        return False
    return "X-GNOME-Autostart-enabled=false" not in text and "Hidden=true" not in text


def set_enabled(on: bool, exec_line: str | None = None) -> None:
    target = path()
    if not on:
        target.unlink(missing_ok=True)
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        "[Desktop Entry]\nType=Application\nName=My Hangar\n"
        f"Comment=Unofficial companion for War Thunder\nExec={exec_line or command()} --background\n"
        f"Icon={APP_ID}\nTerminal=false\nX-GNOME-Autostart-enabled=true\n", encoding="utf-8")
