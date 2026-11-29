#!/bin/sh
# Lay out the screens: the laptop (eDP*) is primary, external screens go to the
# left or the right of it, as stored in ~/.config/i3/monitor-side ("left" by default).
# Super+Shift+m flips the side (flip-monitor.sh). Super+Ctrl+m re-runs this script,
# for example after plugging in a screen.
side=$(cat "$HOME/.config/i3/monitor-side" 2>/dev/null)
[ "$side" = "right" ] || side=left

internal=$(xrandr --query | awk '$1 ~ /^eDP/ && $2 == "connected" {print $1; exit}')
[ -n "$internal" ] || exit 0

args="--output $internal --primary --auto"
prev=$internal
for out in $(xrandr --query | awk -v i="$internal" '$2 == "connected" && $1 != i {print $1}'); do
    args="$args --output $out --auto --$side-of $prev"
    prev=$out
done
# switch off screens that were unplugged but are still configured
for out in $(xrandr --query | awk '$2 == "disconnected" && $3 ~ /^[0-9]+x[0-9]+\+/ {print $1}'); do
    args="$args --output $out --off"
done

# shellcheck disable=SC2086
xrandr $args

# the background and the bar follow the screens
"$HOME/.config/i3/set-wallpaper.sh"
"$HOME/.config/i3/start-bar.sh" &
