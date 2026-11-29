#!/usr/bin/python3
"""Tests of the helper daemons' logic. Needs no X server. Run through tests/run.sh."""
import importlib.util
import os
import sys
import threading
import time

sys.dont_write_bytecode = True
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
results = []


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), f"{REPO}/.config/i3/{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check(name, passed, detail=""):
    results.append(bool(passed))
    print(("PASS " if passed else "FAIL ") + name + ("" if passed else f"   -> {detail}"), flush=True)


def swipe(dx, dy, fingers=3, end=""):
    return [f" event7   GESTURE_SWIPE_BEGIN     +1.00s\t{fingers}",
            f" event7   GESTURE_SWIPE_UPDATE   2  +1.01s\t{fingers} {dx}/ {dy} (0.0/ 0.0 unaccelerated)",
            f" event7   GESTURE_SWIPE_END       +1.50s\t{fingers}{end}"]


gestures = load("gestures")
lines = (swipe(-90, 5) + swipe(90, -5) + swipe(1, -99) + swipe(-90, 0, fingers=4)
         + swipe(-90, 0, end=" cancelled") + swipe(-10, 0))
found = list(gestures.swipes(lines))
check("gestures: three-finger swipes only; cancelled and tiny ones ignored",
      found == ["left", "right", "up"], found)

fake = {"/dev/input/event3": {"ID_INPUT_KEYBOARD": "1"}, "/dev/input/event7": {"ID_INPUT_TOUCHPAD": "1"},
        "/dev/input/event9": {"ID_INPUT_MOUSE": "1"}}
pads = gestures.touchpads(sorted(fake), fake.get)
check("gestures: only touchpads are opened (no keyboard, no mouse)", pads == ["/dev/input/event7"], pads)

shots = load("window-shots")
changed, stop = threading.Event(), threading.Event()


def noisy():
    while not stop.is_set():
        changed.set()
        time.sleep(0.02)


threading.Thread(target=noisy, daemon=True).start()
started = time.monotonic()
waiter = threading.Thread(target=shots.wait_until_quiet, args=(changed, 0.2, 0.6), daemon=True)
waiter.start()
waiter.join(3)
elapsed = time.monotonic() - started
stop.set()
check("window pictures: constant events cannot postpone a capture for ever",
      not waiter.is_alive() and 0.5 < elapsed < 1.5, f"{elapsed:.2f} s")
time.sleep(0.1)
started = time.monotonic()
shots.wait_until_quiet(changed, 0.2, 5)
check("window pictures: a quiet period ends the wait early", time.monotonic() - started < 1)

title = load("bar-title")
evil = "x %{A1:touch /tmp/pwned:}click%{A} %%{F#f00}"
out = title.line("brave-browser", evil)
allowed = out.replace("%{T3}", "").replace("%{T-}", "").replace("%{F#99ffffff}", "").replace("%{F-}", "")
check("top bar: a window title cannot inject polybar commands", "%{" not in allowed, out)
out = title.line("brave-browser", "New Tab - Brave")
check("top bar: bold app name, without repeating it in the title",
      out.startswith("%{T3}Brave%{T-}") and "New Tab" in out and "- Brave" not in out, out)
check("top bar: a title equal to the app name is not shown twice",
      title.line("com.mitchellh.ghostty", "Ghostty") == "%{T3}Ghostty%{T-}")

spec = importlib.util.spec_from_file_location("wifi_menu", f"{REPO}/.config/polybar/wifi-menu.py")
wifi = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wifi)
listing = "\n".join([" :40:WPA2:home", "*:70:WPA2:home", " :90::cafe\\: free", " :55:WPA2:", " :20:WPA2:far"])
got = wifi.networks(listing)
check("wifi menu: one entry per name, current first, escaped ':' kept, hidden names skipped",
      got == [("home", 70, True, True), ("cafe: free", 90, False, False), ("far", 20, True, False)], got)

hide = load("bar-autohide")
got = [hide.wanted(0, False), hide.wanted(64, False), hide.wanted(0, True)]
check("bar: shown exactly while Super is held (or in resize mode)", got == [False, True, True], got)
both = {"eDP-1", "HDMI-1-0"}
got = [hide.missing_bars(both, both, both),
       hide.missing_bars(both, {"eDP-1"}, both),          # one bar crashed
       hide.missing_bars(both, {"eDP-1"}, {"eDP-1"}),     # that screen was unplugged
       hide.missing_bars(both, set(), None),              # i3 cannot be asked
       hide.missing_bars(set(), set(), both)]             # no bar ever appeared
check("bar: a crash is told apart from an unplugged screen",
      got == [set(), {"HDMI-1-0"}, set(), both, {"any screen"}], got)
got = [hide.rescan_every(None), hide.rescan_every(0.5), hide.rescan_every(5.0)]
check("bar: a missing bar is searched for quickly only at first",
      got == [hide.RESCAN, hide.FAST, hide.SLOW], got)

print(f"{sum(results)}/{len(results)} passed")
sys.exit(0 if all(results) else 1)
