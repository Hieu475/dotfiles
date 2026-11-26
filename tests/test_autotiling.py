#!/usr/bin/python3
"""Window-management tests with real windows. Run through tests/run.sh only."""
import importlib.util
import os
import subprocess
import sys
import time
import types

import i3ipc

REPO = os.environ["REPO"]
DAEMON = os.environ.get("AUTOTILING", f"{REPO}/.config/i3/autotiling.py")
MARK = "^_manual$"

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


def marked():
    return [c.window_title for c in i3.get_tree().find_marked(MARK)]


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


def two_windows_b_marked_horizontal():
    """b is tall, so automatic tiling would split it vertically; the user chooses horizontal"""
    reset()
    spawn("a")
    spawn("b")
    focus("b")
    run("split h, mark _manual")


# ---- tests --------------------------------------------------------------------
def test_basics():
    reset()
    spawn("a")
    spawn("b")
    spawn("c")
    check("automatic: a tall window is split vertically", below("b", "c"), layout())

    two_windows_b_marked_horizontal()
    focus("a")
    focus("b")
    check("manual choice survives focus changes", marked() == ["b"], marked())
    spawn("c")
    check("next window opens as chosen (beside)", beside("b", "c"), layout())
    check("the choice is used up", marked() == [], marked())

    reset()
    spawn("a")
    run("split v, mark _manual")
    spawn("b")
    check("manual vertical on a wide window", below("a", "b"), layout())

    two_windows_b_marked_horizontal()
    focus("a")
    spawn("x")
    check("a window opened elsewhere keeps the choice", marked() == ["b"], marked())


def test_single_override():
    two_windows_b_marked_horizontal()
    run("split v, mark _manual")
    check("pressing the other split key keeps one mark", marked() == ["b"], marked())
    spawn("c")
    check("...and the newest direction wins", below("b", "c"), layout())

    two_windows_b_marked_horizontal()
    focus("a")
    run("split h, mark _manual")
    check("pressing on another window moves the mark", marked() == ["a"], marked())

    two_windows_b_marked_horizontal()
    first_workspace = i3.get_tree().find_focused().workspace().name
    run("workspace other")
    spawn("z")
    run("split v, mark _manual")
    check("only one pending choice across workspaces", marked() == ["z"], marked())
    run(f"workspace {first_workspace}")


def test_stale():
    cases = [
        ("moved to another workspace", "move container to workspace elsewhere"),
        ("moved to the scratchpad", "move scratchpad"),
        ("made floating", "floating enable"),
        ("moved to another container on the same workspace", "move left"),
    ]
    for name, command in cases:
        two_windows_b_marked_horizontal()
        run(command)
        check(f"dropped: {name}", marked() == [], marked())

    two_windows_b_marked_horizontal()
    run("layout tabbed")
    focus("a")
    focus("b")
    check("dropped: container turned into tabs", marked() == [], marked())


def test_lifecycle():
    reset()
    spawn("a")
    run("split v, mark _manual")
    spawn("dialog", "floatme")
    check("a floating window does not use up the choice (single window)", marked() == ["a"], marked())
    close("dialog")
    focus("a")
    spawn("b")
    check("...and the next tiled window opens as chosen", below("a", "b"), layout())

    two_windows_b_marked_horizontal()
    spawn("dialog", "floatme")
    check("a floating window does not use up the choice (two windows)", marked() == ["b"], marked())

    two_windows_b_marked_horizontal()
    close("a")
    check("closing another window keeps the choice", marked() == ["b"], f"{marked()} {layout()}")
    focus("b")
    spawn("c")
    check("...and the next window opens as chosen", beside("b", "c"), layout())

    two_windows_b_marked_horizontal()
    close("b")
    check("closing the marked window leaves no mark", marked() == [], marked())
    spawn("c")
    spawn("d")
    check("...and automatic tiling continues", below("c", "d"), layout())

    two_windows_b_marked_horizontal()
    stop_daemon()
    start_daemon()
    focus("a")
    focus("b")
    check("a daemon restart keeps the pending choice", marked() == ["b"], marked())
    spawn("c")
    check("...which is still honoured", beside("b", "c"), layout())

    two_windows_b_marked_horizontal()
    run("rename workspace to renamed")
    focus("a")
    focus("b")
    check("renaming the workspace keeps the choice", marked() == ["b"], marked())

    two_windows_b_marked_horizontal()
    run("workspace faraway")
    spawn("z")
    check("a window on another workspace keeps the choice", marked() == ["b"], marked())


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


def main():
    start_daemon()
    try:
        for test in (test_basics, test_single_override, test_stale, test_lifecycle,
                     test_split_targets_the_inspected_window):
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
