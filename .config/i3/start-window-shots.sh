#!/bin/sh
# (Re)start the window picture daemon. Called with exec_always, so first stop any old copy.
old=$("$HOME/.config/i3/own-pids.sh" -f '^/usr/bin/python3 [^ ]*/\.config/i3/window-shots\.py$')
# shellcheck disable=SC2086
[ -n "$old" ] && kill $old 2>/dev/null
exec /usr/bin/python3 "$HOME/.config/i3/window-shots.py"
