#!/bin/bash
# Foreground locker (used by lock.sh and xss-lock).
# Black i3lock; when it is unlocked, wake the displays and re-detect the monitors,
# because an HDMI screen can come back without a picture after being switched off.
#
# Before suspend, xss-lock passes a "sleep lock" fd (XSS_SLEEP_LOCK_FD) and holds the
# suspend until it is closed. We close it as soon as i3lock has grabbed the screen, so
# the laptop sleeps right away (not ~5 s later) and never shows the desktop on resume.
# Based on xss-lock's transfer-sleep-lock-i3lock.sh example.
opts=(-c 000000 -e -f)

if [[ -e /dev/fd/${XSS_SLEEP_LOCK_FD:--1} ]]; then
    kill_i3lock() { pkill -xu "$EUID" "$@" i3lock; }
    trap kill_i3lock TERM INT
    # i3lock forks once the screen is locked; it must not inherit the sleep lock fd
    i3lock "${opts[@]}" {XSS_SLEEP_LOCK_FD}<&-
    # release the sleep lock: the screen is locked now
    exec {XSS_SLEEP_LOCK_FD}<&-
    while kill_i3lock -0; do sleep 0.5; done
else
    trap 'kill %%' TERM INT
    i3lock -n "${opts[@]}" &
    wait
fi

xset dpms force on
"$HOME/.config/i3/monitor-setup.sh"
