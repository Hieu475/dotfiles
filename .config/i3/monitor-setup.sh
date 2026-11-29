#!/bin/sh
# Lay out the screens: the laptop (eDP*) is primary, external screens go to the
# left or the right of it, as stored in ~/.config/i3/monitor-side ("left" by default).
# Super+Shift+m flips the side (flip-monitor.sh). Super+Ctrl+m re-runs this script,
# for example after plugging in a screen.
side=$(cat "$HOME/.config/i3/monitor-side" 2>/dev/null)
[ "$side" = "right" ] || side=left
# a faster refresh rate for external screens: put it in ~/.config/i3/monitor-rate (e.g. 120).
# A screen that does not offer it at its preferred resolution keeps its default.
rate=$(cat "$HOME/.config/i3/monitor-rate" 2>/dev/null)

# $1 = output, $2 = rate: prints the preferred resolution if it is offered at that rate
preferred_mode_at() {
    xrandr --query | awk -v out="$1" -v rate="$2" '
        /^[^ ]/ { inside = ($1 == out); next }
        inside && /\+/ {
            for (i = 2; i <= NF; i++) {
                value = $i; gsub(/[*+]/, "", value)
                if (value != "" && int(value + 0.5) == rate) { print $1; exit }
            }
            exit
        }'
}

internal=$(xrandr --query | awk '$1 ~ /^eDP/ && $2 == "connected" {print $1; exit}')
# without a laptop screen the layout is left as it is
if [ -n "$internal" ]; then
    args="--output $internal --primary --auto"
    prev=$internal
    for out in $(xrandr --query | awk -v i="$internal" '$2 == "connected" && $1 != i {print $1}'); do
        mode=""
        [ -n "$rate" ] && mode=$(preferred_mode_at "$out" "$rate")
        if [ -n "$mode" ]; then size="--mode $mode --rate $rate"; else size="--auto"; fi
        args="$args --output $out $size --$side-of $prev"
        prev=$out
    done
    # switch off screens that were unplugged but are still configured
    for out in $(xrandr --query | awk '$2 == "disconnected" && $3 ~ /^[0-9]+x[0-9]+\+/ {print $1}'); do
        args="$args --output $out --off"
    done

    # shellcheck disable=SC2086
    xrandr $args
fi

# the background and the bar follow the screens
"$HOME/.config/i3/set-wallpaper.sh"
"$HOME/.config/i3/start-bar.sh" &
