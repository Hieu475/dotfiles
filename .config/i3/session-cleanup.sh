#!/bin/sh
# Run by start-i3-session after i3 exits: stop the i3 session's own helper programs.
#   $1 = the I3_SESSION_ID of that login
# Only the helpers listed below are stopped, and only the copies started by this login.
# Your own programs (tmux, builds, training jobs, containers...) are never touched,
# even though they were started from i3.
id=$1
[ -n "$id" ] || exit 0

# process names as in /proc/<pid>/comm (at most 15 characters)
HELPERS="i3blocks polybar libinput-debug- picom copyq nm-applet xfce4-power-man ibus-daemon ibus-ui-gtk3 ibus-x11 \
ibus-extension- ibus-engine-bam xss-lock polkit-gnome-au flameshot i3lock"

belongs_to_session() {
    tr '\0' '\n' 2>/dev/null <"/proc/$1/environ" | grep -qx "I3_SESSION_ID=$id"
}

for dir in /proc/[0-9]*; do
    pid=${dir#/proc/}
    [ "$pid" = "$$" ] && continue
    name=$(cat "$dir/comm" 2>/dev/null) || continue
    wanted=0
    for helper in $HELPERS; do
        [ "$name" = "$helper" ] && wanted=1
    done
    case $name in
        python*) tr '\0' ' ' 2>/dev/null <"$dir/cmdline" | grep -qE '/\.config/i3/(autotiling|gestures|window-shots)\.py' && wanted=1 ;;
    esac
    [ "$wanted" = 1 ] && belongs_to_session "$pid" && kill "$pid" 2>/dev/null
done

# window pictures can show private content: do not keep them after logout
rm -rf "${XDG_RUNTIME_DIR:-/tmp}/i3-window-shots"

# XFCE helpers are started over D-Bus (so they carry no session mark); GNOME never uses them
if [ -z "${I3_CLEANUP_KEEP_DBUS_HELPERS:-}" ]; then
    pkill -u "$(id -u)" -x xfce4-notifyd 2>/dev/null
    pkill -u "$(id -u)" -x xfconfd 2>/dev/null
fi
exit 0
