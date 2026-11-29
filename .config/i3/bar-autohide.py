#!/usr/bin/python3
"""Show the polybar top bar only while Super is held.

Press Super: the bar of every screen appears at once.  Release it: gone at once.  To click
an item, keep Super held while clicking.  The bar also shows while an i3 binding mode
(resize) is active.  It lies over the windows, which are never resized.
The bar windows are mapped and unmapped directly, which is faster than asking polybar.
Only the state of the Super modifier is read, not what is typed.
If a screen loses its bar (polybar crashed) and does not get it back within a few
seconds, the fallback i3bar is shown and this daemon exits.
Started by start-bar.sh unless the bar is pinned (Super+Shift+b, bar-mode.sh).
Needs python3-i3ipc and python3-xlib.
"""
import json
import os
import signal
import subprocess
import threading
import time

import i3ipc
from Xlib import X, display

POLL = 0.03         # how often the Super key is looked at (seconds)
RESCAN = 2.0        # look for restarted bars this often
FAST = 0.1          # while a bar is missing: look this often ...
FAST_FOR = 3.0      # ... for this long (a bar that is starting appears quickly),
SLOW = 1.0          # then only this often
GIVE_UP = 8.0       # a bar missing this long is not coming back: use the fallback bar


def wanted(held, resize_mode):
    """should the bar be on screen"""
    return bool(held or resize_mode)


def missing_bars(expected, running, outputs):
    """screens that should have a bar and have none.
    expected: screens that had a bar; running: screens with a bar window now;
    outputs: i3's active screens, or None if unknown. An unplugged screen is not missing."""
    if not expected:
        return set() if running else {"any screen"}
    gone = expected - running
    return gone if outputs is None else gone & outputs


def rescan_every(missing_for):
    """seconds until the next look at the bars; missing_for is None while all are there"""
    if missing_for is None:
        return RESCAN
    return FAST if missing_for < FAST_FOR else SLOW


def i3_reply(kind):
    """'i3-msg -t kind' as data, or None (i3ipc here has no get_binding_state)"""
    try:
        result = subprocess.run(["i3-msg", "-t", kind], capture_output=True, text=True,
                                timeout=2, check=True)
        return json.loads(result.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def active_outputs():
    outputs = i3_reply("get_outputs")
    return None if outputs is None else {o["name"] for o in outputs if o["active"]}


def fall_back(pids):
    """show i3bar, stop what is left of polybar and tell the user"""
    subprocess.run(["i3-msg", "bar mode dock"], capture_output=True, check=False)
    for pid in pids:
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
    try:
        subprocess.run(["notify-send", "Top bar", "polybar stopped: using the fallback bar. "
                        "Super+Shift+c starts polybar again."], check=False, timeout=5)
    except (OSError, subprocess.SubprocessError):
        pass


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


def bar_windows(screen, bars):
    """{monitor: [bar windows]} for bars = {monitor: polybar pid}"""
    atom = screen.get_atom("_NET_WM_PID")
    monitor_of = {pid: name for name, pid in bars.items()}
    found = {}
    for window in screen.screen().root.query_tree().children:
        try:
            value = window.get_full_property(atom, X.AnyPropertyType)
            if value and value.value[0] in monitor_of and str(window.get_wm_name()).startswith("polybar-"):
                found.setdefault(monitor_of[value.value[0]], []).append(window)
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
    mode = {"active": None}

    def on_mode(_i3, event):
        mode["active"] = event.change != "default"

    def listen():
        i3.on("mode", on_mode)
        i3.main()
        os._exit(0)  # i3 has exited

    threading.Thread(target=listen, daemon=True).start()
    # a binding mode may already be active: no event will announce it
    state = i3_reply("get_binding_state")
    if mode["active"] is None:
        mode["active"] = bool(state) and state.get("name") != "default"

    screen = display.Display()
    # a window can disappear between finding it and using it (bar restart): not an error
    screen.set_error_handler(lambda *_: None)
    root = screen.screen().root
    windows, expected, shown = [], set(), None
    scanned, missing_since = 0.0, None
    while True:
        now = time.monotonic()
        missing_for = None if missing_since is None else now - missing_since
        if now - scanned >= rescan_every(missing_for):
            scanned = now
            bars = own_bars()
            by_monitor = bar_windows(screen, bars)
            found = [w for group in by_monitor.values() for w in group]
            if {w.id for w in found} != {w.id for w in windows}:
                shown = None  # new bar windows: set their state again
            elif shown is False and any(w.get_attributes().map_state != X.IsUnmapped for w in found):
                shown = None  # polybar mapped itself again (it does after starting)
            windows = found
            running = set(by_monitor)
            expected |= running
            gone = missing_bars(expected, running, None)
            if gone:
                gone = missing_bars(expected, running, active_outputs())
            if not gone:
                missing_since = None
            elif missing_since is None:
                missing_since = now
            elif now - missing_since >= GIVE_UP:
                print(f"bar-autohide: no bar on {', '.join(sorted(gone))}: fallback bar", flush=True)
                fall_back(bars.values())
                return
        show = wanted(root.query_pointer().mask & X.Mod4Mask, mode["active"])
        if windows and show != shown:
            apply(screen, windows, show)
            shown = show
        time.sleep(POLL)


if __name__ == "__main__":
    main()
