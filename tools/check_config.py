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
    results = [check_variables(), check_imports(), check_autostart()]
    sys.exit(0 if all(results) else 1)
