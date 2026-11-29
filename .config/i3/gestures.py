#!/usr/bin/python3
"""Three-finger touchpad swipes for i3 (X11), read from 'libinput debug-events'.

left -> next workspace, right -> previous workspace (on the focused screen),
up   -> list of open windows.
Only touchpads are opened, not keyboards or other devices.
Needs libinput-tools (apt) and read access to /dev/input (the 'input' group).
Started from autostart. Problems are shown as a notification.
"""
import glob
import os
import re
import shutil
import signal
import subprocess
import sys
import time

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


RESTARTS = 3        # give up after this many quick failures in a row
HEALTHY = 60        # a reader that ran this many seconds resets the count


def properties(device):
    """udev properties of a device node"""
    out = subprocess.run(["udevadm", "info", "--query=property", f"--name={device}"],
                         capture_output=True, text=True, check=False).stdout
    return dict(line.split("=", 1) for line in out.splitlines() if "=" in line)


def touchpads(devices=None, query=properties):
    """the event devices that udev says are touchpads"""
    if devices is None:
        devices = sorted(glob.glob("/dev/input/event*"))
    return [d for d in devices if query(d).get("ID_INPUT_TOUCHPAD") == "1"]


def problem(pads):
    """why gestures cannot work, or None"""
    if not shutil.which("libinput"):
        return "'libinput' not found: sudo apt install libinput-tools"
    if not pads:
        return "no touchpad found"
    if not all(os.access(path, os.R_OK) for path in pads):
        return ("no permission to read the touchpad: sudo usermod -aG input $USER, "
                "then log in again")
    return None


def fail(message):
    print(f"gestures: {message}", file=sys.stderr)
    if shutil.which("notify-send"):
        subprocess.run(["notify-send", "Touchpad gestures are off", message], check=False)
    sys.exit(1)


def main():
    reason = problem(touchpads())
    if reason:
        fail(reason)
    reader = None

    def stop(_signum, _frame):
        if reader:
            reader.terminate()
        sys.exit(0)

    signal.signal(signal.SIGTERM, stop)
    failures = 0
    while failures < RESTARTS:
        started = time.monotonic()
        # stdbuf: without it the events arrive in large delayed blocks
        # looked up each time: the device number can change
        reader = subprocess.Popen(["stdbuf", "-oL", "libinput", "debug-events", "--device", *touchpads()],
                                  stdout=subprocess.PIPE, text=True)
        for found in swipes(reader.stdout):
            if found in ACTIONS:
                subprocess.Popen(ACTIONS[found], stdout=subprocess.DEVNULL)
                # reap finished actions
                subprocess._cleanup()
        reader.wait()
        failures = 1 if time.monotonic() - started > HEALTHY else failures + 1
        time.sleep(5)
    fail("'libinput debug-events' keeps stopping")


if __name__ == "__main__":
    main()
