#!/usr/bin/python3
"""Keep a small picture of every window for window-switcher.py.

i3 does not draw hidden workspaces or covered tabs, so a window can only be captured while
it is on screen. Grabbing the screen can make the desktop hitch, so this daemon waits: after
something changes (focus, new window, move, title, workspace) it captures the visible windows
only once keyboard and mouse have been left alone for IDLE seconds; there is no timer. The
overview also captures what is visible when it opens. A hidden window keeps the picture from
the last capture (it may have none if you left it before pausing).

To turn pictures off (the overview then shows icons only, and this daemon exits):
  touch ~/.config/i3/no-window-pictures      then Super+Shift+r

Pictures live in $XDG_RUNTIME_DIR/i3-window-shots (memory, readable by you only).
Nothing is captured while the screen is locked or rofi is open.
Needs python3-i3ipc, python3-pil and python3-xlib. Started from autostart.
  window-shots.py --once    capture what is visible now, then exit
"""
import ctypes
import os
import shutil
import subprocess
import sys
import threading
import time

import i3ipc
from PIL import ImageGrab

DIR = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "i3-window-shots")
SIZE = (640, 400)
DELAY = 0.6     # capture once events have been quiet this long (the screen is drawn by then)
MAXWAIT = 3.0   # but never wait longer than this: a title that keeps changing must not block
IDLE = 2.5      # capture only after this long without keyboard or mouse input
MIN_GAP = 5.0   # at most one capture in this many seconds
OFF_FILE = os.path.expanduser("~/.config/i3/no-window-pictures")


def path(con_id):
    return os.path.join(DIR, f"{con_id}.png")


def enabled():
    return not os.path.exists(OFF_FILE)


def wait_until_quiet(changed, delay=DELAY, maxwait=MAXWAIT):
    """return once no event arrived for 'delay' seconds, or after 'maxwait' seconds"""
    deadline = time.monotonic() + maxwait
    while True:
        changed.clear()
        left = deadline - time.monotonic()
        if left <= 0 or not changed.wait(min(delay, left)):
            return


def idle_reader():
    """a function returning the seconds since the last keyboard or mouse input,
    or None if the X server cannot tell"""
    try:
        from Xlib import display
        server = display.Display()
        if not server.has_extension("MIT-SCREEN-SAVER"):
            return None
        root = server.screen().root
        root.screensaver_query_info()
    except Exception:
        return None
    return lambda: root.screensaver_query_info().idle / 1000


def wait_until_idle(idle_seconds, needed=IDLE, sleep=time.sleep):
    """wait for 'needed' seconds without input; True if there was anything to wait for"""
    waited = False
    while True:
        left = needed - idle_seconds()
        if left <= 0:
            return waited
        waited = True
        sleep(max(left, 0.1))


def wait_for_a_good_moment(changed, idle_seconds):
    """the screen is drawn (no new events) and the user is not typing or pointing"""
    while True:
        wait_until_quiet(changed)
        # after a wait for the user, look at the events again: the screen may have changed
        if idle_seconds is None or not wait_until_idle(idle_seconds):
            return


def release_memory():
    """give the memory of the full-screen grab back to the system"""
    try:
        ctypes.CDLL(None).malloc_trim(0)
    except (OSError, AttributeError):
        pass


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
    if blocked():
        return  # the lock screen or rofi appeared while grabbing: keep the old pictures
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
    if not enabled():
        shutil.rmtree(DIR, ignore_errors=True)
        return
    if "--once" in sys.argv:
        capture(i3ipc.Connection())
        return

    # pictures are named after i3's window ids, which are only valid for the running i3:
    # start empty so that an old picture can never be shown for another window
    shutil.rmtree(DIR, ignore_errors=True)

    events = i3ipc.Connection()
    queries = i3ipc.Connection()
    changed = threading.Event()
    idle_seconds = idle_reader()
    if idle_seconds is None:
        print("window-shots: idle time unknown, capturing without waiting for a pause", file=sys.stderr)

    def worker():
        while True:
            changed.wait()
            try:
                wait_for_a_good_moment(changed, idle_seconds)
                capture(queries)
            except Exception as error:  # a window closing mid-capture must not stop the daemon
                print(f"window-shots: {error}", file=sys.stderr)
            release_memory()
            # events during this pause are kept and cause one more capture
            time.sleep(MIN_GAP)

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
