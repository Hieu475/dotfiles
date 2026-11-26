#!/bin/sh
# Put the external screen on the other side of the laptop (left <-> right) and remember it.
file="$HOME/.config/i3/monitor-side"
if [ "$(cat "$file" 2>/dev/null)" = "right" ]; then side=left; else side=right; fi
echo "$side" >"$file"
"$HOME/.config/i3/monitor-setup.sh"
if [ "$side" = "left" ]; then text="bên trái"; else text="bên phải"; fi
notify-send "Màn hình ngoài: $text" "Bấm Super+Shift+m để lật lại"
