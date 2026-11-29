#!/usr/bin/python3
"""Keep a small picture of every window for window-switcher.py.

i3 does not draw hidden workspaces or covered tabs, so a window can only be captured while
it is on screen. This daemon captures the visible windows shortly after something changes
and every few seconds. A hidden window keeps the picture from the last time it was seen.

Pictures live in $XDG_RUNTIME_DIR/i3-window-shots (memory, readable by you only).
Nothing is captured while the screen is locked or rofi is open.
Needs python3-i3ipc and python3-pil. Started from autostart.
  window-shots.py --once    capture what is visible now, then exit
"""
import os
import subprocess
import sys
import threading

import i3ipc
from PIL import ImageGrab

DIR = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "i3-window-shots")
SIZE = (640, 400)
DELAY = 0.6     # let the new screen content be drawn first
EVERY = 8.0     # refresh visible windows this often


def path(con_id):
    return os.path.join(DIR, f"{con_id}.png")


def overlaps(a, b):
    return a.x < b.x + b.width and b.x < a.x + a.width and a.y < b.y + b.height and b.y < a.y + a.height


def shown_tiles(node):
    """tiled windows under a container that are on screen (only the front tab of tabs/stacks)"""
    if node.window:
        return [node]
    children = node.nodes
    if node.layout in ("tabbed", "stacked") and node.focus:
        children = [c for c in children if c.id == node.focus[0]]
    return [w for child in children for w in shown_tiles(child)]


def visible_windows(i3):
    visible = {w.name for w in i3.get_workspaces() if w.visible}
    result = []
    for ws in i3.get_tree().workspaces():
        if ws.name not in visible:
            continue
        floating = [leaf for f in ws.floating_nodes for leaf in f.leaves() if leaf.window]
        tiles = [w for node in ws.nodes for w in shown_tiles(node)]
        if ws.window:
            tiles.append(ws)
        full = [w for w in tiles + floating if w.fullscreen_mode]
        if full:
            result += full
            continue
        # a tile partly covered by a floating window would get the wrong picture
        result += [t for t in tiles if not any(overlaps(t.rect, f.rect) for f in floating)]
        # of overlapping floating windows only the front one (last in the list) is whole
        result += [f for n, f in enumerate(floating)
                   if not any(overlaps(f.rect, above.rect) for above in floating[n + 1:])]
    return result


def blocked():
    return any(subprocess.run(["pgrep", "-u", str(os.getuid()), "-x", name],
                              stdout=subprocess.DEVNULL).returncode == 0
               for name in ("i3lock", "rofi"))


def capture(i3):
    if blocked():
        return
    os.makedirs(DIR, mode=0o700, exist_ok=True)
    windows = visible_windows(i3)
    if not windows:
        return
    screen = ImageGrab.grab(xdisplay=os.environ.get("DISPLAY"))
    for win in windows:
        r = win.rect
        picture = screen.crop((r.x, r.y, r.x + r.width, r.y + r.height))
        if not picture.getbbox():
            continue  # all black: displays are off
        picture.thumbnail(SIZE)
        tmp = path(win.id) + ".tmp"
        picture.save(tmp, "PNG")
        os.replace(tmp, path(win.id))


def main():
    if "--once" in sys.argv:
        capture(i3ipc.Connection())
        return

    events = i3ipc.Connection()
    queries = i3ipc.Connection()
    changed = threading.Event()

    def worker():
        while True:
            if changed.wait(EVERY):
                # wait until events stop arriving
                while True:
                    changed.clear()
                    if not changed.wait(DELAY):
                        break
            try:
                capture(queries)
            except Exception as error:  # a window closing mid-capture must not stop the daemon
                print(f"window-shots: {error}", file=sys.stderr)

    def on_event(_i3, _event):
        changed.set()

    def on_close(_i3, event):
        try:
            os.remove(path(event.container.id))
        except OSError:
            pass
        changed.set()

    for name in ("window::focus", "window::new", "window::move", "window::title",
                 "window::fullscreen_mode", "window::floating", "workspace::focus"):
        events.on(name, on_event)
    events.on("window::close", on_close)
    threading.Thread(target=worker, daemon=True).start()
    changed.set()
    events.main()  # returns when i3 exits


if __name__ == "__main__":
    main()
