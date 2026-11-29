#!/bin/sh
# (Re)start the window picture daemon. Called with exec_always, so first stop any old copy.
pkill -u "$(id -u)" -f "$HOME/.config/i3/window-shots.py" 2>/dev/null
exec /usr/bin/python3 "$HOME/.config/i3/window-shots.py"
