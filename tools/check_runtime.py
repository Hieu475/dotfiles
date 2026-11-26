#!/usr/bin/python3
"""Checks the RUNNING session: duplicate or missing daemons, and programs of the other desktop.

Use:  ./check.sh --runtime   (run it in i3, and again in GNOME)
A process whose parent has the same name is a helper of it (i3blocks forks one per
item, CopyQ starts monitor processes) and is not counted as a second instance.
"""
import os
import sys

# name as in /proc/<pid>/comm (15 characters at most), or a script name
EXPECTED = ("i3", "i3blocks", "picom", "nm-applet", "xfce4-power-man", "ibus-daemon", "xss-lock",
            "polkit-gnome-au", "copyq", "autotiling.py", "udevadm")
UNWANTED = ("pasystray", "dunst")
# the GNOME desktop itself: must not run inside i3
GNOME_DESKTOP = ("gnome-shell", "gnome-session-b", "mutter-x11-fram")
# i3 tools: must not run inside GNOME
I3_ONLY = ("i3", "i3bar", "i3blocks", "autotiling.py", "picom", "nm-applet", "xfce4-power-man",
           "xfce4-notifyd", "xss-lock", "copyq", "i3lock", "udevadm", "pasystray", "dunst")


def read(path):
    with open(path, "rb") as f:
        return f.read().decode(errors="replace")


def processes():
    table = {}
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            if os.stat(f"/proc/{pid}").st_uid != os.getuid():
                continue
            name = read(f"/proc/{pid}/comm").strip()
            if name.startswith("python"):
                args = read(f"/proc/{pid}/cmdline").split("\0")
                if len(args) > 1 and args[1].endswith(".py"):
                    name = os.path.basename(args[1])
            parent = int(read(f"/proc/{pid}/stat").rsplit(")", 1)[1].split()[1])
            table[int(pid)] = (name, parent)
        except (OSError, IndexError, ValueError):
            pass
    return table


def main():
    table = processes()
    instances = {}
    for pid, (name, parent) in table.items():
        if table.get(parent, ("", 0))[0] != name:
            instances.setdefault(name, []).append(pid)
    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "")
    failed = False

    if "i3" in instances:
        print("session: i3")
        for name in EXPECTED:
            pids = instances.get(name, [])
            if len(pids) > 1:
                print(f"FAIL  {name}: {len(pids)} instances (pids {', '.join(map(str, sorted(pids)))})")
                failed = True
            elif not pids:
                print(f"warn  {name}: not running")
            else:
                print(f"ok    {name}: 1 instance")
        for name in UNWANTED + GNOME_DESKTOP:
            if name in instances:
                print(f"FAIL  {name} is running but does not belong to this i3 session")
                failed = True
        helpers = sorted(name for name in instances if name.startswith("gsd-"))
        if helpers:
            print(f"warn  GNOME settings helpers are running: {', '.join(helpers)}")
    elif "gnome-shell" in instances or "GNOME" in desktop:
        print("session: GNOME")
        leaked = sorted(name for name in I3_ONLY if name in instances)
        for name in leaked:
            print(f"FAIL  i3 program running in GNOME: {name}")
        if leaked:
            failed = True
        else:
            print("ok    no i3 programs are running")
    else:
        print("skip  runtime check: neither i3 nor GNOME is running")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
