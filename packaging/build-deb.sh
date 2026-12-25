#!/bin/sh
# Builds dist/wt-myhangar_<version>_all.deb from the working tree.  Usage: packaging/build-deb.sh 0.11.0
set -eu
VERSION="${1:?usage: build-deb.sh VERSION}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
STAGE="$(mktemp -d)/wt-myhangar"
trap 'rm -rf "$(dirname "$STAGE")"' EXIT

make -C "$ROOT" install DESTDIR="$STAGE" PREFIX=/usr COMPILE=no
install -d "$STAGE/DEBIAN" "$STAGE/usr/share/doc/wt-myhangar"
install -m 644 "$ROOT/CHANGELOG.md" "$STAGE/usr/share/doc/wt-myhangar/changelog"
SIZE="$(du -sk "$STAGE" | cut -f1)"
cat > "$STAGE/DEBIAN/control" <<EOF
Package: wt-myhangar
Version: $VERSION
Section: games
Priority: optional
Architecture: all
Installed-Size: $SIZE
Depends: python3 (>= 3.10), python3-gi, python3-gi-cairo, gir1.2-gtk-4.0 (>= 4.12), gir1.2-adw-1 (>= 1.5), librsvg2-common
Maintainer: pixtolero <pixtolero@users.noreply.github.com>
Homepage: https://github.com/pixtolero/wt-myhangar
Description: Unofficial War Thunder companion
 My Hangar helps with research grinds, lineups, matchmaking statistics from
 your replays, vehicle comparison, update predictions and more. It is built
 with GTK 4 and libadwaita and is not affiliated with Gaijin Entertainment.
EOF
mkdir -p "$ROOT/dist"
dpkg-deb --root-owner-group --build "$STAGE" "$ROOT/dist/wt-myhangar_${VERSION}_all.deb"
