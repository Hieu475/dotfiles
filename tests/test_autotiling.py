#!/usr/bin/python3
"""Window-management tests with real windows. Run through tests/run.sh only."""
import importlib.util
import os
import subprocess
import sys
import time
import types

import i3ipc
from PIL import Image
from Xlib import X, display
from Xlib.ext import xtest

REPO = os.environ["REPO"]
DAEMON = os.environ.get("AUTOTILING", f"{REPO}/.config/i3/autotiling.py")

i3 = i3ipc.Connection()
windows = {}
daemon = None
results = []
workspace_number = 0


# ---- helpers ------------------------------------------------------------------
def wait_for(condition, timeout=5.0):
    end = time.time() + timeout
    while time.time() < end:
        if condition():
            return True
        time.sleep(0.05)
    return False


def settle(seconds=0.5):
    """give the daemon time to react to the last events"""
    time.sleep(seconds)


def find(title):
    return next((c for c in i3.get_tree().leaves() if c.window_title == title), None)


def run(command):
    i3.command(command)
    settle()


def focus(title):
    run(f"[con_id={find(title).id}] focus")


def spawn(title, window_class="XTerm"):
    windows[title] = subprocess.Popen(["xterm", "-class", window_class, "-T", title, "-e", "sleep", "600"])
    if not wait_for(lambda: find(title) is not None, 10):
        raise RuntimeError(f"window {title} did not appear")
    settle(0.7)


def close(title):
    windows.pop(title).terminate()
    wait_for(lambda: find(title) is None)
    settle()


def start_daemon():
    global daemon
    daemon = subprocess.Popen(["/usr/bin/python3", DAEMON])
    settle(1.0)


def stop_daemon():
    daemon.terminate()
    daemon.wait(timeout=5)


def reset():
    """close every window and move to a fresh workspace"""
    global workspace_number
    for title in list(windows):
        windows.pop(title).terminate()
    wait_for(lambda: not i3.get_tree().leaves())
    workspace_number += 1
    run(f"workspace t{workspace_number}")



def below(top, bottom):
    a, b = find(top).rect, find(bottom).rect
    return b.y > a.y and abs(b.x - a.x) < 10


def beside(left, right):
    a, b = find(left).rect, find(right).rect
    return b.x > a.x and abs(b.y - a.y) < 40


def layout():
    def describe(node):
        if node.window:
            return node.window_title or "?"
        return f"{node.layout}[{', '.join(describe(c) for c in node.nodes)}]"
    return describe(i3.get_tree().find_focused().workspace())


def check(name, passed, detail=""):
    results.append(bool(passed))
    print(("PASS " if passed else "FAIL ") + name + ("" if passed else f"   -> {detail}"), flush=True)


def test_tiling():
    reset()
    spawn("a")
    spawn("b")
    check("a wide window is split horizontally (b beside a)", beside("a", "b"), layout())
    spawn("c")
    check("a tall window is split vertically (c below b)", below("b", "c"), layout())
    spawn("dialog", "floatme")
    check("a floating window is left alone", find("dialog").floating in ("auto_on", "user_on"), layout())
    close("dialog")
    run("layout tabbed")
    spawn("d")
    check("a new window in tabs becomes a tab (no split)", find("d").parent.layout == "tabbed", layout())


def test_focus_history():
    reset()
    spawn("a")
    spawn("b")
    focus("a")
    focus("b")
    subprocess.run(["/usr/bin/python3", f"{REPO}/.config/i3/focus-last.py"])
    settle()
    check("focus-last jumps back to the previous window", i3.get_tree().find_focused().window_title == "a")


def test_split_targets_the_inspected_window():
    """the focus can change between looking at a window and splitting it"""
    spec = importlib.util.spec_from_file_location("daemon_under_test", DAEMON)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    window = types.SimpleNamespace(
        id=4242, marks=[], floating="auto_off", fullscreen_mode=0,
        rect=types.SimpleNamespace(width=300, height=900),
        parent=types.SimpleNamespace(layout="splith", orientation="horizontal"))
    sent = []
    tree = types.SimpleNamespace(find_focused=lambda: window, find_marked=lambda _p: [])
    module.adjust(types.SimpleNamespace(get_tree=lambda: tree, command=sent.append))
    check("split is sent to the inspected window, not to 'whatever has focus'",
          sent == ["[con_id=4242] split v"], sent)


def tab_toggle():
    subprocess.run(["/usr/bin/python3", f"{REPO}/.config/i3/tab-toggle.py"], timeout=10)
    settle()


def one_row_of_tabs(*titles):
    parents = [find(t).parent for t in titles]
    return len({p.id for p in parents}) == 1 and parents[0].layout == "tabbed"


def focused_title():
    return i3.get_tree().find_focused().window_title


def floating(title):
    return find(title).floating in ("auto_on", "user_on")


def test_tab_toggle():
    reset()
    spawn("a")
    tab_toggle()
    check("tab-toggle leaves a single window alone", find("a").parent.layout != "tabbed", layout())
    spawn("b")
    spawn("c")  # nested split: c below b
    focus("b")
    workspace = find("b").workspace().name
    tab_toggle()
    check("nested splits become one row of tabs", one_row_of_tabs("a", "b", "c"), layout())
    check("the focused window and workspace stay the same",
          focused_title() == "b" and find("b").workspace().name == workspace, layout())
    tab_toggle()
    check("pressing again goes back to tiles",
          all(find(t).parent.layout != "tabbed" for t in "abc"), layout())


def test_tab_toggle_floating_and_two_tab_groups():
    reset()
    spawn("a")
    spawn("b")
    run("layout tabbed")
    focus("a")
    run("split h")
    spawn("c")
    run("layout tabbed")  # a second tabbed container inside the first
    spawn("dialog", "floatme")
    focus("a")
    tab_toggle()
    check("several tab groups are merged into one", one_row_of_tabs("a", "b", "c"), layout())
    check("a floating window stays floating", floating("dialog"), layout())


def test_tab_toggle_fullscreen():
    reset()
    spawn("a")
    spawn("b")
    run("fullscreen enable")
    tab_toggle()
    check("with a fullscreen window all windows still end up in one row of tabs",
          one_row_of_tabs("a", "b"), layout())


def load_shots():
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("window_shots", f"{REPO}/.config/i3/window-shots.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    # the real check would also see rofi / i3lock of the session the tests are run from
    module.blocked = lambda: False
    return module


def shown(shots):
    return sorted(w.window_title for w in shots.visible_windows(i3))


def spawn_colour(title, colour, window_class="XTerm"):
    windows[title] = subprocess.Popen(["xterm", "-class", window_class, "-T", title, "-bg", colour,
                                       "-fg", colour, "-cr", colour, "-e", "sleep", "600"])
    if not wait_for(lambda: find(title) is not None, 10):
        raise RuntimeError(f"window {title} did not appear")
    settle(0.9)


def main_colour(shots, title):
    """the colour in the middle of the saved picture of a window, or None"""
    try:
        with Image.open(shots.path(find(title).id)) as picture:
            return picture.convert("RGB").getpixel((picture.width // 2, picture.height // 2))
    except OSError:
        return None


def test_window_pictures():
    shots = load_shots()
    reset()
    spawn_colour("red", "#ff0000")
    spawn_colour("blue", "#0000ff")
    shots.capture(i3)
    colours = (main_colour(shots, "red"), main_colour(shots, "blue"))
    check("each picture shows its own window", colours == ((255, 0, 0), (0, 0, 255)), colours)

    first = find("red").workspace().name
    run(f"workspace {first}-other")
    spawn_colour("green", "#00ff00")
    shots.capture(i3)
    check("a hidden workspace is not captured and keeps its picture",
          shown(shots) == ["green"] and main_colour(shots, "red") == (255, 0, 0), shown(shots))
    close("green")
    run(f"workspace {first}")

    focus("blue")
    tab_toggle()
    check("in tabs only the front tab is captured",
          one_row_of_tabs("red", "blue") and shown(shots) == ["blue"], (layout(), shown(shots)))
    tab_toggle()
    run("fullscreen enable")
    check("with a fullscreen window only that one is captured", shown(shots) == ["blue"], shown(shots))
    run("fullscreen disable")

    spawn_colour("float", "#ffffff", "floatme")
    run(f"[con_id={find('float').id}] resize set 1200 600, move position center")
    check("tiles covered by a floating window are skipped", shown(shots) == ["float"], shown(shots))
    close("float")

    # the lock screen appears between the first check and saving
    for name in os.listdir(shots.DIR):
        os.remove(os.path.join(shots.DIR, name))
    answers = iter([False, True])
    shots.blocked = lambda: next(answers)
    shots.capture(i3)
    check("nothing is saved if the screen gets locked during a capture", not os.listdir(shots.DIR),
          os.listdir(shots.DIR))
    check("the picture folder is private", os.stat(shots.DIR).st_mode & 0o077 == 0)

    # the real daemon, with real input in this X server: nothing is captured while it is used
    def pictures():
        try:
            return [n for n in os.listdir(shots.DIR) if n.endswith(".png")]
        except FileNotFoundError:
            return []

    server = display.Display()

    def use_the_mouse(seconds):
        seen, end, x = [], time.monotonic() + seconds, 0
        while time.monotonic() < end:
            x = (x + 7) % 200
            xtest.fake_input(server, X.MotionNotify, x=100 + x, y=100)
            server.sync()
            seen += pictures()
            time.sleep(0.2)
        return seen

    use_the_mouse(0.2)
    daemon = subprocess.Popen(["/usr/bin/python3", "-B", f"{REPO}/.config/i3/window-shots.py"])
    try:
        during = use_the_mouse(shots.IDLE + shots.MAXWAIT + 1)
        check("the picture daemon captures nothing while the mouse is in use",
              not during and daemon.poll() is None, (during[:3], daemon.poll()))
        stopped = time.monotonic()
        while not pictures() and time.monotonic() < stopped + 10:
            time.sleep(0.1)
        took = time.monotonic() - stopped
        check("...and captures once it is left alone",
              pictures() and shots.IDLE - 0.5 <= took <= shots.IDLE + 3, (pictures(), round(took, 1)))
    finally:
        daemon.terminate()
        daemon.wait(timeout=5)
        server.close()


def main():
    start_daemon()
    try:
        for test in (test_tiling, test_focus_history, test_split_targets_the_inspected_window,
                     test_tab_toggle, test_tab_toggle_floating_and_two_tab_groups,
                     test_tab_toggle_fullscreen, test_window_pictures):
            print(f"-- {test.__name__}", flush=True)
            try:
                test()
            except Exception as error:  # report and continue with the next group
                check(f"{test.__name__} crashed", False, repr(error))
    finally:
        for process in windows.values():
            process.terminate()
        stop_daemon()
    print(f"{sum(results)}/{len(results)} passed", flush=True)
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
