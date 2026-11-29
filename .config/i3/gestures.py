#!/usr/bin/python3
"""Three-finger touchpad swipes for i3 (X11), read from 'libinput debug-events'.

left -> next workspace, right -> previous workspace (on the focused screen),
up   -> list of open windows.
Needs libinput-tools (apt) and membership of the 'input' group. Started from autostart.
"""
import os
import re
import shutil
import subprocess
import sys

FINGERS = 3
THRESHOLD = 60  # how far the fingers must travel; raise it if swipes trigger too easily
ACTIONS = {
    "left": ["i3-msg", "workspace", "next_on_output"],
    "right": ["i3-msg", "workspace", "prev_on_output"],
    "up": [os.path.expanduser("~/.config/i3/window-switcher.py")],
}
# ' event7  GESTURE_SWIPE_UPDATE  12 +3.21s  3 -1.2/ 0.4 (...)'  (the '12' is not always there)
LINE = re.compile(r"GESTURE_SWIPE_(BEGIN|UPDATE|END)\s.*?\+[\d.]+m?s\s+(\d+)(.*)")
DELTA = re.compile(r"^\s*(-?[\d.]+)\s*/\s*(-?[\d.]+)")


def direction(x, y):
    if max(abs(x), abs(y)) < THRESHOLD:
        return None
    if abs(x) > abs(y):
        return "left" if x < 0 else "right"
    return "up" if y < 0 else "down"


def swipes(lines):
    """Yield the direction of every finished swipe with FINGERS fingers."""
    x = y = 0.0
    for line in lines:
        match = LINE.search(line)
        if not match or int(match.group(2)) != FINGERS:
            continue
        kind, rest = match.group(1), match.group(3)
        if kind == "BEGIN":
            x = y = 0.0
        elif kind == "UPDATE":
            delta = DELTA.match(rest)
            if delta:
                x += float(delta.group(1))
                y += float(delta.group(2))
        elif "cancelled" not in rest:
            found = direction(x, y)
            if found:
                yield found


def main():
    if not shutil.which("libinput"):
        sys.exit("gestures: 'libinput' not found (sudo apt install libinput-tools)")
    # stdbuf: without it the events arrive in large delayed blocks
    reader = subprocess.Popen(["stdbuf", "-oL", "libinput", "debug-events"],
                              stdout=subprocess.PIPE, text=True)
    for found in swipes(reader.stdout):
        if found in ACTIONS:
            subprocess.Popen(ACTIONS[found], stdout=subprocess.DEVNULL)
            # reap finished actions
            subprocess._cleanup()


if __name__ == "__main__":
    main()
