#!/bin/sh
# Lance My Hangar avec le premier Python qui dispose de PyGObject
# (un Python installé à part, pyenv ou /usr/local, ne l'a souvent pas).
cd "$(dirname "$(readlink -f "$0")")" || exit 1
# Le rendu Vulkan de GTK est instable avec certains pilotes (« radv is not a
# conformant Vulkan implementation ») : OpenGL par défaut, modifiable.
export GSK_RENDERER="${GSK_RENDERER:-gl}"
for py in python3 /usr/bin/python3 /usr/bin/python3.[0-9]*; do
    if "$py" -c 'from gi.repository import GLib' 2>/dev/null; then
        exec "$py" -m wt_myhangar "$@"
    fi
done
echo "PyGObject not found: see the Installation section of README.md" >&2
exit 1
