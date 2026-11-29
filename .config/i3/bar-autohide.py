#!/usr/bin/python3
"""Show the polybar top bar only while Super is held.

Press Super: the bar of every screen appears at once.  Release it: gone at once.  To click
an item, keep Super held while clicking.  The bar also shows while an i3 binding mode
(resize) is active.  It lies over the windows, which are never resized.
The bar windows are mapped and unmapped directly, which is faster than asking polybar.
Only the state of the Super modifier is read, not what is typed.
Started by start-bar.sh unless the bar is pinned (Super+Shift+b, bar-mode.sh).
Needs python3-i3ipc and python3-xlib.
"""
import os
import threading
import time

import i3ipc
from Xlib import X, display

POLL = 0.03         # how often the Super key is looked at (seconds)
RESCAN = 2.0        # look for restarted bars this often


def wanted(held, resize_mode):
    """should the bar be on screen"""
    return bool(held or resize_mode)


def own_bars():
    """{monitor name: pid} of the polybar processes of this session (same rule as
    own-pids.sh, read directly from /proc: starting processes every second costs CPU)"""
    mine = {key: os.environ.get(key, "") for key in ("DISPLAY", "I3_SESSION_ID")}
    bars = {}
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            with open(f"/proc/{pid}/comm") as f:
                if f.read().strip() != "polybar":
                    continue
            with open(f"/proc/{pid}/environ", "rb") as f:
                env = dict(item.split(b"=", 1) for item in f.read().split(b"\0") if b"=" in item)
        except OSError:
            continue  # not ours, or it just exited
        if all(env.get(key.encode(), b"").decode() == value for key, value in mine.items()) and b"MONITOR" in env:
            bars[env[b"MONITOR"].decode()] = int(pid)
    return bars


def bar_windows(screen, pids):
    """the bar windows of these polybar processes"""
    atom = screen.get_atom("_NET_WM_PID")
    found = []
    for window in screen.screen().root.query_tree().children:
        try:
            value = window.get_full_property(atom, X.AnyPropertyType)
            if value and value.value[0] in pids and str(window.get_wm_name()).startswith("polybar-"):
                found.append(window)
        except Exception:  # windows can vanish while being looked at
            pass
    return found


def apply(screen, windows, show):
    for window in windows:
        try:
            if show:
                window.configure(stack_mode=X.Above)
                window.map()
            else:
                window.unmap()
        except Exception:
            pass
    screen.flush()


def main():
    i3 = i3ipc.Connection()
    mode = {"active": False}

    def on_mode(_i3, event):
        mode["active"] = event.change != "default"

    def listen():
        i3.on("mode", on_mode)
        i3.main()
        os._exit(0)  # i3 has exited

    threading.Thread(target=listen, daemon=True).start()

    screen = display.Display()
    # a window can disappear between finding it and using it (bar restart): not an error
    screen.set_error_handler(lambda *_: None)
    root = screen.screen().root
    windows, shown, scanned = [], None, 0.0
    while True:
        now = time.monotonic()
        # until the bars exist look often, afterwards only now and then
        if now - scanned >= (RESCAN if windows else 0.1):
            scanned = now
            found = bar_windows(screen, set(own_bars().values()))
            if {w.id for w in found} != {w.id for w in windows}:
                shown = None  # new bar windows: set their state again
            elif shown is False and any(w.get_attributes().map_state != X.IsUnmapped for w in found):
                shown = None  # polybar mapped itself again (it does after starting)
            windows = found
        show = wanted(root.query_pointer().mask & X.Mod4Mask, mode["active"])
        if windows and show != shown:
            apply(screen, windows, show)
            shown = show
        time.sleep(POLL)


if __name__ == "__main__":
    main()
