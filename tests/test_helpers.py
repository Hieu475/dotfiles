#!/usr/bin/python3
"""Tests of the helper daemons' logic. Needs no X server. Run through tests/run.sh."""
import importlib.util
import os
import subprocess
import sys
import tempfile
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

clock, naps = [0.0], []
last_input = [0.0]
def pretend_idle():
    return clock[0] - last_input[0]
def pretend_sleep(seconds):
    naps.append(seconds)
    clock[0] += seconds
    if len(naps) == 1:
        last_input[0] = clock[0] - 0.5     # the user typed again during the first wait
waited = shots.wait_until_idle(pretend_idle, 2.5, pretend_sleep)
check("window pictures: waits until keyboard and mouse are left alone",
      waited and len(naps) == 2 and pretend_idle() >= 2.5, (waited, naps, pretend_idle()))
check("window pictures: no wait if the user is already idle",
      not shots.wait_until_idle(lambda: 9.0, 2.5, pretend_sleep) and len(naps) == 2, naps)

# monitor-setup.sh with a stand-in xrandr that records what it is asked to do
QUERY = """Screen 0: minimum 320 x 200, current 3840 x 1200, maximum 16384 x 16384
eDP-1 connected primary 1920x1200+0+0 (normal) 344mm x 215mm
   1920x1200    165.00*+  60.03 +  60.03
HDMI-1 connected 1920x1080+1920+0 (normal) 597mm x 336mm
   1920x1080     60.00*+ 120.00   100.00    59.94
   1280x720     144.00    60.00
"""
def layout_command(rate):
    with tempfile.TemporaryDirectory() as home:
        os.makedirs(f"{home}/.config/i3")
        os.makedirs(f"{home}/bin")
        for name in ("set-wallpaper.sh", "start-bar.sh"):
            with open(f"{home}/.config/i3/{name}", "w") as f:
                f.write("#!/bin/sh\n")
            os.chmod(f"{home}/.config/i3/{name}", 0o755)
        if rate:
            with open(f"{home}/.config/i3/monitor-rate", "w") as f:
                f.write(rate + "\n")
        with open(f"{home}/query", "w") as f:
            f.write(QUERY)
        with open(f"{home}/bin/xrandr", "w") as f:
            f.write(f'#!/bin/sh\nif [ "$1" = --query ]; then cat "{home}/query"; else echo "$@" >"{home}/asked"; fi\n')
        os.chmod(f"{home}/bin/xrandr", 0o755)
        subprocess.run(["sh", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                           ".config/i3/monitor-setup.sh")],
                       env=dict(os.environ, HOME=home, PATH=f"{home}/bin:{os.environ['PATH']}"), check=True,
                       capture_output=True)  # also waits for the start-bar.sh left in the background
        with open(f"{home}/asked") as f:
            return f.read().strip()
LAPTOP = "--output eDP-1 --primary --auto --output HDMI-1 "
got = [layout_command(rate) for rate in ("", "120", "144", "fast")]
check("monitors: a chosen refresh rate is used only if the preferred resolution offers it",
      got == [LAPTOP + "--auto --left-of eDP-1", LAPTOP + "--mode 1920x1080 --rate 120 --left-of eDP-1",
              LAPTOP + "--auto --left-of eDP-1", LAPTOP + "--auto --left-of eDP-1"], got)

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
