#!/usr/bin/python3
"""Checks the RUNNING i3 desktop for daemons that run twice or are missing.

Use:  ./check.sh --runtime   (inside the i3 session)
A process whose parent has the same name is a helper of it (i3blocks forks one per
item, CopyQ starts monitor processes) and is not counted as a second instance.
"""
import os
import sys

# name as in /proc/<pid>/comm (15 characters at most), or a script name
EXPECTED = ("i3", "i3blocks", "picom", "nm-applet", "xfce4-power-man", "ibus-daemon", "xss-lock",
            "polkit-gnome-au", "copyq", "autotiling.py")
UNWANTED = ("pasystray", "dunst")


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
    if "i3" not in instances:
        print("skip  runtime check: i3 is not running (log in to the i3 session first)")
        return 0
    failed = False
    for name in EXPECTED:
        pids = instances.get(name, [])
        if len(pids) > 1:
            print(f"FAIL  {name}: {len(pids)} instances (pids {', '.join(map(str, sorted(pids)))})")
            failed = True
        elif not pids:
            print(f"warn  {name}: not running")
        else:
            print(f"ok    {name}: 1 instance")
    for name in UNWANTED:
        if name in instances:
            print(f"FAIL  {name} is running but should not be")
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
