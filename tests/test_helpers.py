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

print(f"{sum(results)}/{len(results)} passed")
sys.exit(0 if all(results) else 1)
