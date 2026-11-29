#!/bin/sh
# session-cleanup.sh must stop only what belongs to the i3 login. Uses stand-in processes
# with made-up names, so the real helpers of a running session are never matched.
cd "$(dirname "$0")/.." || exit 1
cleanup_script=$PWD/.config/i3/session-cleanup.sh
tmp=$(mktemp -d) || exit 1
pids=""
trap 'kill $pids 2>/dev/null; rm -rf -- "${tmp:?}"' EXIT INT TERM
cp "$(command -v sleep)" "$tmp/zz-dbus-helper"
mkdir -p "$tmp/.config/i3"
printf '#!/usr/bin/python3\nimport time\ntime.sleep(60)\n' >"$tmp/.config/i3/gestures.py"
chmod +x "$tmp/.config/i3/gestures.py"
fail=0
check() { if [ "$2" = "$3" ]; then echo "PASS $1"; else echo "FAIL $1 (expected $3, got $2)"; fail=1; fi; }
state() { sleep 0.3; s=$(ps -o stat= -p "$1"); case $s in ''|Z*) echo stopped ;; *) echo running ;; esac; }
start() { "$@" >/dev/null 2>&1 & last=$!; pids="$pids $last"; sleep 0.3; }
run_cleanup() {
    XDG_RUNTIME_DIR="$tmp" I3_CLEANUP_DBUS_NAMES=zz-dbus-helper I3_CLEANUP_DESKTOP="${desktop:-zz-no-desktop}" \
        sh "$cleanup_script" "$@"
}
id="test-$$"

start "$tmp/zz-dbus-helper" 60; before=$last
start "$tmp/zz-dbus-helper" 60; after=$last
run_cleanup "$id"
check "without the list from the launcher, D-Bus helpers are left alone" "$(state $after)" running
desktop=zz-dbus-helper run_cleanup "$id" "$before "
check "while another desktop runs, D-Bus helpers are left alone" "$(state $after)" running
run_cleanup "$id" "$before "
check "a D-Bus helper that was running before i3 survives" "$(state $before)" running
check "a D-Bus helper started during the session is stopped" "$(state $after)" stopped

I3_SESSION_ID="$id" start "$tmp/.config/i3/gestures.py"; mine=$last
I3_SESSION_ID="other-login" start "$tmp/.config/i3/gestures.py"; other=$last
run_cleanup "$id"
check "gestures.py of this login is stopped" "$(state $mine)" stopped
check "gestures.py of another login survives" "$(state $other)" running

# own-pids.sh: used by the start-*.sh scripts before restarting a helper
own=$PWD/.config/i3/own-pids.sh
I3_SESSION_ID="$id" start "$tmp/zz-dbus-helper" 61; mine=$last
I3_SESSION_ID="other-login" start "$tmp/zz-dbus-helper" 61; other=$last
DISPLAY=:987 I3_SESSION_ID="$id" start "$tmp/zz-dbus-helper" 61; elsewhere=$last
found=$(I3_SESSION_ID="$id" sh "$own" -x zz-dbus-helper | tr '\n' ' ')
check "own-pids.sh lists only this session and display (by name)" "$found" "$mine "
found=$(I3_SESSION_ID="$id" sh "$own" -f 'zz-dbus-helper 61$' | tr '\n' ' ')
check "own-pids.sh lists only this session and display (by command line)" "$found" "$mine "
exit "$fail"
