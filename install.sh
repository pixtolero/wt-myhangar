#!/bin/sh
# Ajoute My Hangar au menu des applications de l'utilisateur (sans root).
set -eu
DIR="$(dirname "$(readlink -f "$0")")"
SHARE="${XDG_DATA_HOME:-$HOME/.local/share}"
ID=io.github.wt_myhangar.MyHangar
mkdir -p "$SHARE/applications" "$SHARE/icons/hicolor/scalable/apps"
ICONS="$DIR/wt_myhangar/assets/icons/hicolor"
mkdir -p "$SHARE/icons/hicolor/symbolic/apps"
cp "$ICONS/scalable/apps/$ID.svg" "$SHARE/icons/hicolor/scalable/apps/"
cp "$ICONS/symbolic/apps/$ID-symbolic.svg" "$SHARE/icons/hicolor/symbolic/apps/"
command -v gtk4-update-icon-cache >/dev/null && gtk4-update-icon-cache -qtf "$SHARE/icons/hicolor" || true
sed "s|^Exec=.*|Exec=\"$DIR/run.sh\"|" "$DIR/data/$ID.desktop" > "$SHARE/applications/$ID.desktop"
echo "My Hangar installed. Do not move the folder $DIR, or run this script again afterwards."
