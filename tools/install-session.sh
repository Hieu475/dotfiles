#!/bin/sh
# One-time system setup for the isolated i3 session. Asks for sudo. Run from the repository
# after the files have been copied into your home directory.
#   1. adds the login screen entry "i3 (Isolated)"
#   2. masks the system-wide autorandr services (i3 uses hotplug-watch.sh instead)
# Undo:
#   sudo rm /usr/share/xsessions/i3-isolated.desktop
#   sudo systemctl unmask autorandr.service autorandr-lid-listener.service
#   sudo systemctl enable --now autorandr.service autorandr-lid-listener.service
set -eu
cd "$(dirname "$0")/.."

if [ ! -x "$HOME/.local/bin/start-i3-session" ]; then
    echo "First copy the files into your home directory: $HOME/.local/bin/start-i3-session is missing" >&2
    exit 1
fi

entry=$(mktemp)
trap 'rm -f -- "$entry"' EXIT
sed "s|__HOME__|$HOME|g" sessions/i3-isolated.desktop.in >"$entry"
sudo install -m 644 "$entry" /usr/share/xsessions/i3-isolated.desktop
sudo systemctl mask --now autorandr.service autorandr-lid-listener.service
echo "Done. Log out and choose 'i3 (Isolated)' with the gear icon on the login screen."
