#!/usr/bin/python3
"""i3 helper daemon: automatic split direction + focus history.

1. Autotiling: the focused tiled window is split the way that suits its shape:
   wider than tall -> new window goes right, taller than wide -> new window goes below.
   Floating, fullscreen, tabbed and stacked windows are left alone.
2. Focus history for focus-last.py (Alt+Tab).

tab-toggle.py pauses it (flag file) while it rearranges windows.
Needs python3-i3ipc (apt). Started from ~/.config/i3/autostart.
"""
import json
import os
import tempfile
import time

import i3ipc

RUNTIME = os.environ.get("XDG_RUNTIME_DIR", "/tmp")
HISTORY_FILE = os.environ.get("I3_FOCUS_HISTORY") or os.path.join(RUNTIME, "i3-focus-history.json")
PAUSE_FILE = os.path.join(RUNTIME, "i3-autotiling-pause")
history = []


def save_history():
    try:
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(HISTORY_FILE))
        with os.fdopen(fd, "w") as f:
            json.dump(history, f)
        os.replace(tmp, HISTORY_FILE)
    except OSError:
        pass


def adjust(i3, _event=None):
    try:
        if time.time() - os.path.getmtime(PAUSE_FILE) < 10:
            return
    except OSError:
        pass
    try:
        con = i3.get_tree().find_focused()
        if con is None or con.floating in ("auto_on", "user_on") or con.fullscreen_mode:
            return
        parent = con.parent
        if parent is None or parent.layout in ("stacked", "tabbed"):
            return
        want = "vertical" if con.rect.height > con.rect.width else "horizontal"
        if parent.orientation != want:
            # split exactly the window that was inspected, not whatever has focus now
            i3.command(f"[con_id={con.id}] split {'v' if want == 'vertical' else 'h'}")
    except Exception:
        pass  # a window closing mid-query must never kill the daemon


def on_focus(i3, event):
    cid = event.container.id
    if cid in history:
        history.remove(cid)
    history.insert(0, cid)
    del history[40:]
    save_history()
    adjust(i3)


def on_close(_i3, event):
    if event.container.id in history:
        history.remove(event.container.id)
        save_history()


def main():
    i3 = i3ipc.Connection()
    i3.on("window::focus", on_focus)
    i3.on("window::close", on_close)
    i3.on("window::new", adjust)
    i3.on("window::move", adjust)
    i3.main()


if __name__ == "__main__":
    main()
