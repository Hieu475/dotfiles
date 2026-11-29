#!/usr/bin/python3
"""Wi-Fi drop-down of the top bar: pick a network, switch Wi-Fi on or off.

Network names come from whoever runs a nearby access point, so they are only ever passed
to nmcli as single arguments, never through a shell.
"""
import os
import subprocess

THEME = os.path.expanduser("~/.config/rofi/menu.rasi")
POSITION = "window { location: north east; anchor: north east; x-offset: -8px; y-offset: 26px; width: 260px; }"


def run(*command, **options):
    return subprocess.run(command, capture_output=True, text=True, check=False, **options)


def fields(line):
    """split one line of 'nmcli -t' output; ':' and '\\' inside values are escaped"""
    out, current, escaped = [], "", False
    for char in line:
        if escaped:
            current, escaped = current + char, False
        elif char == "\\":
            escaped = True
        elif char == ":":
            out.append(current)
            current = ""
        else:
            current += char
    return out + [current]


def networks(text):
    """[(name, signal, secured, in use)], one per name, current first, then strongest"""
    best = {}
    for line in text.splitlines():
        parts = fields(line)
        if len(parts) != 4 or not parts[3]:
            continue
        used, signal, security, name = parts
        item = (name, int(signal or 0), security not in ("", "--"), used == "*")
        if name not in best or (item[3], item[1]) > (best[name][3], best[name][1]):
            best[name] = item
    return sorted(best.values(), key=lambda n: (not n[3], -n[1]))


def choose(items, *extra):
    result = run("rofi", "-dmenu", "-i", "-no-custom", "-format", "i", "-theme", THEME,
                 "-theme-str", POSITION, "-hover-select", "-me-select-entry", "",
                 "-me-accept-entry", "MousePrimary", *extra,
                 input="\n".join(i.replace("\n", " ") for i in items))
    answer = result.stdout.strip()
    return int(answer) if result.returncode == 0 and answer.isdigit() else None


def connect(name, secured):
    if run("nmcli", "-w", "20", "connection", "up", "id", name).returncode == 0:
        return True
    password = ""
    if secured:
        result = run("rofi", "-dmenu", "-password", "-p", "password",
                     "-theme-str", "window { width: 360px; } listview { lines: 0; }", input="")
        password = result.stdout.rstrip("\n")
        if result.returncode != 0 or not password:
            return None  # cancelled
    # --ask reads the password from stdin, so it never appears in the process list
    return run("nmcli", "-w", "30", "--ask", "device", "wifi", "connect", name,
               input=password + "\n").returncode == 0


def main():
    enabled = run("nmcli", "radio", "wifi").stdout.strip() == "enabled"
    found = []
    if enabled:
        found = networks(run("nmcli", "-t", "-f", "IN-USE,SIGNAL,SECURITY,SSID",
                             "device", "wifi", "list", "--rescan", "auto").stdout)[:8]
    items = [f"{'✓' if used else '   '}  {name}    {signal}%{'   🔒' if secured else ''}"
             for name, signal, secured, used in found]
    items += ["Turn Wi-Fi Off" if enabled else "Turn Wi-Fi On", "Network Settings…"]
    index = choose(items)
    if index is None:
        return
    if index < len(found):
        name, _signal, secured, used = found[index]
        if used:
            return
        result = connect(name, secured)
        if result is not None:
            run("notify-send", "Wi-Fi", f"Connected to {name}" if result else f"Could not connect to {name}")
    elif index == len(found):
        run("nmcli", "radio", "wifi", "off" if enabled else "on")
    else:
        subprocess.Popen(["nm-connection-editor"])


if __name__ == "__main__":
    main()
