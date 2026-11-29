#!/bin/sh
# Switch the top bar between hidden (default: shown while Super is held) and always visible, and remember it.
pinned="$HOME/.config/i3/bar-pinned"
if [ -e "$pinned" ]; then
    rm -f "$pinned"
    text="Hidden: hold Super to show it"
else
    : >"$pinned"
    text="Always visible"
fi
"$HOME/.config/i3/start-bar.sh" &
notify-send "Top bar" "$text"
