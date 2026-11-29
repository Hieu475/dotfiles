#!/bin/sh
# Run by start-i3-session after i3 exits: stop the i3 session's own helper programs.
#   $1 = the I3_SESSION_ID of that login
#   $2 = pids of the XFCE D-Bus helpers that were already running before i3 started
#        (may be empty; if the argument is missing, those helpers are left alone)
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
    # our Python helpers: the process is named python3 or, if started through its first
    # line, after the script itself
    case $name in
        python*|gestures.py|window-shots.py|autotiling.py|bar-title.py|bar-autohide.py)
            tr '\0' ' ' 2>/dev/null <"$dir/cmdline" | grep -qE '/\.config/i3/(autotiling|gestures|window-shots|bar-title|bar-autohide)\.py' && wanted=1 ;;
    esac
    [ "$wanted" = 1 ] && belongs_to_session "$pid" && kill "$pid" 2>/dev/null
done

# window pictures can show private content: do not keep them after logout
rm -rf "${XDG_RUNTIME_DIR:-/tmp}/i3-window-shots"

# XFCE helpers are started over D-Bus, so they carry no session mark. One is stopped only if
# all of this is true; when in doubt it is left running:
#   - the launcher told us what was running before i3, and this process was not
#   - no GNOME desktop of this user is running now
# (the I3_CLEANUP_* variables exist for tests/test_session_cleanup.sh)
[ "$#" -ge 2 ] || exit 0
[ -z "${I3_CLEANUP_KEEP_DBUS_HELPERS:-}" ] || exit 0
pgrep -u "$(id -u)" -x "${I3_CLEANUP_DESKTOP:-gnome-shell}" >/dev/null && exit 0
for helper in ${I3_CLEANUP_DBUS_NAMES:-xfce4-notifyd xfconfd}; do
    for pid in $(pgrep -u "$(id -u)" -x "$helper"); do
        case " $2 " in
            *" $pid "*) ;;
            *) kill "$pid" 2>/dev/null ;;
        esac
    done
done
exit 0
