#!/bin/sh
# i3 only: re-apply the monitor layout when a screen is plugged in or removed.
# Replaces the system-wide autorandr service, which also acted on other desktops.
# Called with exec_always, so stop an older watcher first.
#
# One plug (or a driver reset) can send many events. They are merged: the layout is
# applied once, 2 seconds after the LAST event. Events arriving within 5 seconds
# after that run are ignored, so applying a layout can never re-trigger itself.
pkill -u "$(id -u)" -f '^udevadm monitor --udev --subsystem-match=drm' 2>/dev/null

state=${XDG_RUNTIME_DIR:-/tmp}/i3-hotplug
mkdir -p "$state"
: >"$state/latest"
echo 0 >"$state/applied"

stdbuf -oL udevadm monitor --udev --subsystem-match=drm | while read -r line; do
    case $line in
        *" change "*) ;;
        *) continue ;;
    esac
    [ $(($(date +%s) - $(cat "$state/applied"))) -lt 5 ] && continue
    stamp=$(date +%s%N)
    echo "$stamp" >"$state/latest"
    (
        sleep 2
        # only the newest event of a burst gets to run
        [ "$(cat "$state/latest")" = "$stamp" ] || exit 0
        date +%s >"$state/applied"
        "$HOME/.config/i3/monitor-setup.sh"
        date +%s >"$state/applied"
    ) &
done
