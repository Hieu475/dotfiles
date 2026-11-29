#!/bin/sh
# Run the window-management tests in a private, invisible X server (Xvfb) with its own i3.
# It never touches the session you are using. Needs: i3, xvfb, xterm, python3-i3ipc.
cd "$(dirname "$0")/.." || exit 1
repo=$(pwd)

# tests that need no X server
/usr/bin/python3 -B "$repo/tests/test_helpers.py" || exit 1
sh "$repo/tests/test_session_cleanup.sh" || exit 1
# the top bar: starts its own X server and i3 (skipped without polybar, except in CI)
/usr/bin/python3 -B "$repo/tests/test_bar.py" || exit 1
tmp=$(mktemp -d) || exit 1
xpid=""
i3pid=""
cleanup() {
    [ -n "$i3pid" ] && kill "$i3pid" 2>/dev/null
    [ -n "$xpid" ] && kill "$xpid" 2>/dev/null
    wait 2>/dev/null
    rm -rf -- "${tmp:?}"
}
trap cleanup EXIT INT TERM

# isolate everything from the real session
unset I3SOCK WAYLAND_DISPLAY
export XDG_RUNTIME_DIR="$tmp"

# -displayfd lets Xvfb pick a free display number and tell us which one
Xvfb -displayfd 3 -screen 0 1280x720x24 -nolisten tcp 3>"$tmp/display" >"$tmp/xvfb.log" 2>&1 &
xpid=$!
i=0
while [ ! -s "$tmp/display" ] && [ "$i" -lt 50 ]; do sleep 0.2; i=$((i + 1)); done
[ -s "$tmp/display" ] || { echo "Xvfb did not start"; cat "$tmp/xvfb.log"; exit 1; }
DISPLAY=":$(cat "$tmp/display")"
export DISPLAY

i3 -c "$repo/tests/i3test.conf" >"$tmp/i3.log" 2>&1 &
i3pid=$!
sock=""
i=0
while [ "$i" -lt 50 ]; do
    sock=$(i3 --get-socketpath 2>/dev/null)
    [ -S "$sock" ] && break
    sleep 0.2
    i=$((i + 1))
done
# refuse to run unless the socket belongs to the i3 we just started
case "$sock" in
    "$tmp"/*) ;;
    *) echo "test i3 did not start (socket: '$sock')"; cat "$tmp/i3.log"; exit 1 ;;
esac

I3SOCK="$sock" REPO="$repo" /usr/bin/python3 -B "$repo/tests/test_autotiling.py"
