#!/bin/sh
# (Re)start the top bar: polybar on every active monitor. By default it is hidden
# and shown while Super is held (bar-autohide.py); if ~/.config/i3/bar-pinned exists it is always visible. If polybar is not installed or
# does not start, the old i3bar + i3blocks bar stays visible instead.
# Run by monitor-setup.sh (login, restart, screen changes) and after a config reload.
exec 9>"${XDG_RUNTIME_DIR:-/tmp}/i3-bar.lock"
flock 9

command -v polybar >/dev/null 2>&1 || exit 0

# the auto-hide daemon goes first, so that it does not take this restart for a crash
hider=$("$HOME/.config/i3/own-pids.sh" -f '^/usr/bin/python3 [^ ]*/\.config/i3/bar-autohide\.py$')
# shellcheck disable=SC2086
[ -n "$hider" ] && kill $hider 2>/dev/null
own_bars() { "$HOME/.config/i3/own-pids.sh" -x polybar; }
old=$(own_bars)
# shellcheck disable=SC2086
[ -n "$old" ] && kill $old 2>/dev/null
i=0
while [ -n "$(own_bars)" ] && [ "$i" -lt 25 ]; do sleep 0.2; i=$((i + 1)); done

for supply in /sys/class/power_supply/*; do
    case $(cat "$supply/type" 2>/dev/null) in
        Battery) case ${supply##*/} in BAT*) POLY_BATTERY=${supply##*/} ;; esac ;;
        Mains)   POLY_ADAPTER=${supply##*/} ;;
    esac
done
export POLY_BATTERY POLY_ADAPTER

if [ -e "$HOME/.config/i3/bar-pinned" ]; then BAR_OVERLAY=false; else BAR_OVERLAY=true; fi
export BAR_OVERLAY

log="${XDG_RUNTIME_DIR:-/tmp}/polybar.log"
: >"$log"
pids=""
# lines of 'polybar --list-monitors':  eDP-1: 1920x1200+0+0 (primary)
list=$(polybar --list-monitors)
for m in $(printf '%s\n' "$list" | cut -d: -f1); do
    bar=side
    if printf '%s\n' "$list" | grep "^$m:" | grep -q '(primary)' || [ "$(printf '%s\n' "$list" | wc -l)" = 1 ]; then
        bar=main
    fi
    MONITOR=$m polybar "$bar" >>"$log" 2>&1 9>&- &
    pids="$pids $!"
done

sleep 1
ok=1
[ -n "$pids" ] || ok=0
for pid in $pids; do kill -0 "$pid" 2>/dev/null || ok=0; done
if [ "$ok" = 1 ]; then
    i3-msg 'bar mode invisible' >/dev/null
    if [ "$BAR_OVERLAY" = true ]; then
        /usr/bin/python3 "$HOME/.config/i3/bar-autohide.py" >>"$log" 2>&1 9>&- &
    fi
else
    # a bar that did start would lie over the windows with nothing to hide it
    left=$(own_bars)
    # shellcheck disable=SC2086
    [ -n "$left" ] && kill $left 2>/dev/null
    i3-msg 'bar mode dock' >/dev/null
    notify-send "Top bar" "polybar did not start, see $log"
fi
