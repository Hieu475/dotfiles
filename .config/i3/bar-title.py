#!/usr/bin/python3
"""The focused application for the top bar, like the macOS app menu:
the application name in bold, then the window title, dimmed.

Prints one line per change (polybar: custom/script with tail = true). Needs python3-i3ipc.
"""
import i3ipc

NAMES = {"com.mitchellh.ghostty": "Ghostty", "dev.dropdown": "Terminal", "dev.btop": "btop",
         "brave-browser": "Brave", "code": "VS Code", "thunar": "Files", "copyq": "CopyQ",
         "pavucontrol": "Sound", "nm-connection-editor": "Network"}
LIMIT = 60


def app_name(window_class):
    if not window_class:
        return "Window"
    known = NAMES.get(window_class.lower())
    if known:
        return known
    last = window_class.split(".")[-1]
    return last[:1].upper() + last[1:]


def clean(text):
    """Window titles come from programs and web pages. polybar would run '%{A...}' tags
    found in them, so every '%{' is broken apart."""
    text = " ".join(text.split())
    while "%{" in text:
        text = text.replace("%{", "% {")
    return text


def line(window_class, title):
    if window_class is None and title is None:
        return "%{T3}Desktop%{T-}"
    app = clean(app_name(window_class))
    title = clean(title or "")
    # 'New Tab - Brave' -> 'New Tab': the application is already named
    for separator in (" - ", " — ", " – "):
        head, found, tail = title.rpartition(separator)
        if found and tail.lower().endswith(app.lower()):
            title = head
            break
    if title.lower() == app.lower():
        title = ""
    if len(title) > LIMIT:
        title = title[:LIMIT - 1] + "…"
    text = f"%{{T3}}{app}%{{T-}}"
    return f"{text}   %{{F#99ffffff}}{title}%{{F-}}" if title else text


def main():
    i3 = i3ipc.Connection()
    last = [None]

    def show(*_):
        window = i3.get_tree().find_focused()
        if window is None or not window.window:
            text = line(None, None)
        else:
            text = line(window.window_class, window.name)
        if text != last[0]:
            last[0] = text
            print(text, flush=True)

    for event in ("window::focus", "window::title", "window::close", "workspace::focus"):
        i3.on(event, show)
    show()
    i3.main()


if __name__ == "__main__":
    try:
        main()
    except (BrokenPipeError, KeyboardInterrupt):
        pass
