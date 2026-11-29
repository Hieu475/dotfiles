#!/usr/bin/python3
"""Overview of all windows as a grid of pictures (rofi), most recently used first.

Enter on the first item goes back to the previous window. Arrows or mouse choose,
typing filters by workspace / app / title, Esc closes.
"""
import html
import json
import os
import subprocess

import i3ipc

HERE = os.path.dirname(os.path.abspath(__file__))
RUNTIME = os.environ.get("XDG_RUNTIME_DIR", "/tmp")
SHOTS = os.path.join(RUNTIME, "i3-window-shots")
HISTORY = os.path.join(RUNTIME, "i3-focus-history.json")
# shown when there is no picture yet: window class -> icon name
ICONS = {"com.mitchellh.ghostty": "com.mitchellh.ghostty", "brave-browser": "brave-browser",
         "thunar": "thunar", "code": "vscode"}


def order(windows, history, focused):
    """recently used first; the window you are on goes last"""
    rank = {cid: n for n, cid in enumerate(history)}
    return sorted(windows, key=lambda w: (w.id == focused, rank.get(w.id, len(rank))))


def row(win, pictures=True):
    ws = win.workspace()
    where = "hidden" if ws is None or ws.name == "__i3_scratch" else ws.name
    app = (win.window_class or "?").split(".")[-1].split("-")[0].capitalize()
    title = " ".join((win.name or app).split())
    if len(title) > 38:
        # paths and commands: the end is usually what tells windows apart
        title = title[:17] + "…" + title[-20:]
    shot = os.path.join(SHOTS, f"{win.id}.png")
    cls = (win.window_class or "").lower()
    use_shot = pictures and os.path.exists(shot)
    icon = shot if use_shot else ICONS.get(cls, cls)
    text = f"<b>{html.escape(where)}</b> · {html.escape(app)}\n{html.escape(title)}"
    return f"{text}\0icon\x1f{icon}"


def main():
    if subprocess.run(["pgrep", "-u", str(os.getuid()), "-x", "rofi"],
                      stdout=subprocess.DEVNULL).returncode == 0:
        return
    # fresh pictures of what is on screen right now, before rofi covers it
    pictures = not os.path.exists(os.path.expanduser("~/.config/i3/no-window-pictures"))
    if pictures:
        subprocess.run([os.path.join(HERE, "window-shots.py"), "--once"], timeout=5)

    i3 = i3ipc.Connection()
    tree = i3.get_tree()
    windows = [w for w in tree.leaves() if w.window]
    if not windows:
        return
    focused = tree.find_focused()
    try:
        with open(HISTORY) as f:
            history = json.load(f)
    except (OSError, ValueError):
        history = []
    windows = order(windows, history, focused.id if focused else None)

    # '|' separates the entries because each one has two lines of text
    entries = "|".join(row(w, pictures).replace("|", "¦") for w in windows)
    result = subprocess.run(
        ["rofi", "-dmenu", "-i", "-no-custom", "-markup-rows", "-show-icons", "-sep", "|",
         "-eh", "2", "-format", "i", "-p", "windows",
         "-theme", os.path.expanduser("~/.config/rofi/overview.rasi"),
         "-kb-move-char-back", "Control+b", "-kb-move-char-forward", "Control+f",
         "-kb-row-left", "Left,Super+Left", "-kb-row-right", "Right,Super+Right"],
        input=entries, capture_output=True, text=True)
    if result.returncode == 0 and result.stdout.strip().isdigit():
        i3.command(f"[con_id={windows[int(result.stdout)].id}] focus")


if __name__ == "__main__":
    main()
