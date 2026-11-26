#!/usr/bin/python3
"""Checks used by check.sh: Python imports, i3 variables, autostart and i3/GNOME isolation.

Run from the repository root.
"""
import ast
import glob
import os
import re
import subprocess
import sys

REPO = os.getcwd()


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


# system autostart entries of i3 tools that GNOME would otherwise run: each needs a user
# override that keeps the command and limits it to i3
I3_ONLY_ENTRIES = ("picom", "autorandr")
# files that act on every desktop, so the i3 setup must not ship them
SHARED_FILES = (".xsessionrc", ".xprofile", ".profile", ".config/gtk-3.0/settings.ini",
                ".config/gtk-4.0/settings.ini")


def check_autostart():
    ok = True
    starts = {}
    for name, _always, command in explicit_programs():
        starts.setdefault(name, []).append(command)
    if "dex" in starts:
        print("FAIL  autostart runs dex: it starts every system autostart entry, including GNOME/Ubuntu ones")
        ok = False
    for name, commands in starts.items():
        # xset / helper scripts legitimately appear several times with different arguments
        if len(commands) != len(set(commands)):
            print(f"FAIL  autostart repeats the same command: {name}")
            ok = False
    if ok:
        print(f"ok    autostart: explicit list only, nothing repeated ({len(starts)} programs)")
    return ok


def check_isolation():
    ok = True
    for name in I3_ONLY_ENTRIES:
        path = f".config/autostart/{name}.desktop"
        try:
            with open(path, encoding="utf-8") as f:
                lines = f.read().splitlines()
        except OSError:
            print(f"FAIL  {path} is missing: GNOME would start {name}")
            ok = False
            continue
        if "OnlyShowIn=i3;" not in lines or not any(line.startswith("Exec=") for line in lines):
            print(f"FAIL  {path} needs 'OnlyShowIn=i3;' and must keep its Exec line")
            ok = False
    for path in sorted(glob.glob(".config/autostart/*.desktop")):
        if os.path.basename(path)[:-len(".desktop")] not in I3_ONLY_ENTRIES:
            print(f"FAIL  {path}: an override here changes other desktops too")
            ok = False
    for path in SHARED_FILES:
        if os.path.exists(path):
            print(f"FAIL  {path} also affects GNOME")
            ok = False
    if ok:
        print("ok    isolation: no shared files, i3 tools are kept out of GNOME")
    return ok


# shell variables that may legitimately appear inside exec commands
SHELL_VARIABLES = {"HOME", "USER", "PATH", "DISPLAY", "XDG_RUNTIME_DIR"}


def check_variables():
    """Every i3 $variable must be visible where it is used.

    A variable is visible if it was set earlier in the same file, or in the main config
    before the include. One set inside an included file is NOT visible in the other
    included files; i3 then runs the literal text (for example 'workspace number $ws1')
    and 'i3 -C' does not report it.
    """
    problems = []

    def scan(path, inherited):
        visible = set(inherited)
        with open(path, encoding="utf-8") as f:
            for number, line in enumerate(f, 1):
                text = line.strip()
                if not text or text.startswith("#"):
                    continue
                definition = re.match(r"set\s+\$(\w+)\s", text)
                if definition:
                    visible.add(definition.group(1))
                    continue
                include = re.match(r"include\s+~/(\S+)", text)
                if include:
                    scan(include.group(1), visible)
                    continue
                for name in re.findall(r"\$([A-Za-z_]\w*)", text):
                    if name not in visible and name not in SHELL_VARIABLES:
                        problems.append(f"{path}:{number}: ${name} is not defined here")

    scan(".config/i3/config", set())
    if problems:
        print(f"FAIL  i3 variables not visible where used ({len(problems)}):")
        for problem in problems[:6]:
            print("        " + problem)
        return False
    print("ok    i3 variables are visible where they are used")
    return True


if __name__ == "__main__":
    results = [check_variables(), check_imports(), check_autostart(), check_isolation()]
    sys.exit(0 if all(results) else 1)
