#!/usr/bin/python3
"""Checks used by check.sh: Python imports, and programs that would start twice.

Run from the repository root.
"""
import ast
import glob
import os
import re
import shutil
import subprocess
import sys

REPO = os.getcwd()
# replaced by the bar's volume item; must stay hidden from dex
MUST_NOT_START = {"pasystray"}


def check_imports():
    missing = {}
    files = glob.glob(".config/i3/*.py") + glob.glob("*.py") + glob.glob("tests/*.py") + glob.glob("tools/*.py")
    for path in files:
        with open(path, encoding="utf-8") as f:
            tree = ast.parse(f.read(), path)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names = [node.module]
            else:
                continue
            for name in names:
                top = name.split(".")[0]
                if top not in sys.stdlib_module_names:
                    missing.setdefault(top, set()).add(path)
    ok = True
    for module, users in sorted(missing.items()):
        # the same interpreter the scripts name in their first line
        result = subprocess.run(["/usr/bin/python3", "-c", f"import {module}"], capture_output=True)
        if result.returncode != 0:
            print(f"FAIL  Python module '{module}' is not installed (used by {', '.join(sorted(users))})")
            ok = False
    if ok:
        print(f"ok    python imports ({', '.join(sorted(missing)) or 'standard library only'})")
    return ok


def program(command):
    """program name of a command line"""
    words = command.split()
    while words and re.match(r"^\w+=", words[0]):
        words = words[1:]
    return os.path.basename(words[0]) if words else ""


def explicit_programs():
    """programs started by exec lines in the i3 autostart file"""
    found = []
    with open(".config/i3/autostart", encoding="utf-8") as f:
        for line in f:
            match = re.match(r"^\s*exec(_always)?\s+(--no-startup-id\s+)?(.*)$", line)
            if match:
                found.append((program(match.group(3)), bool(match.group(1)), match.group(3)))
    return found


def check_autostart():
    ok = True
    explicit = explicit_programs()
    starts = {}
    for name, _always, command in explicit:
        starts.setdefault(name, []).append(command)
    for name, commands in starts.items():
        # xset / helper scripts legitimately appear several times with different arguments
        if len(commands) != len(set(commands)):
            print(f"FAIL  autostart repeats the same command: {name}")
            ok = False

    if not shutil.which("dex"):
        print("warn  dex not installed: cannot check what it starts")
        return ok
    # read the repository's autostart overrides, plus the system entries in /etc/xdg
    env = dict(os.environ, HOME=REPO, XDG_CONFIG_HOME=os.path.join(REPO, ".config"))
    result = subprocess.run(["dex", "--autostart", "--environment", "i3", "--dry-run"],
                            capture_output=True, text=True, env=env)
    if result.returncode != 0:
        print("FAIL  dex dry run failed:", result.stderr.strip()[:200])
        return False
    by_dex = set()
    for line in (result.stdout + result.stderr).splitlines():
        if line.startswith("Executing command: "):
            by_dex.add(program(line[len("Executing command: "):]))
    twice = sorted(by_dex & set(starts))
    if twice:
        print(f"FAIL  started both by dex and by an exec line: {', '.join(twice)}")
        ok = False
    unwanted = sorted(by_dex & MUST_NOT_START)
    if unwanted:
        print(f"FAIL  dex would start: {', '.join(unwanted)} (should be hidden in .config/autostart)")
        ok = False
    if ok:
        print(f"ok    autostart: nothing starts twice (dex starts {len(by_dex)}, autostart has {len(explicit)} lines)")
    return ok


if __name__ == "__main__":
    results = [check_imports(), check_autostart()]
    sys.exit(0 if all(results) else 1)
