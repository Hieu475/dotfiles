#!/usr/bin/python3
"""The top bar with real polybar, i3 and X windows, in a private virtual X server.
Run through tests/run.sh. Needs polybar, i3, xvfb and python3-xlib.

It never touches the session you are using: its own display, runtime directory, HOME and
session id; no D-Bus; notifications go to a stand-in notify-send.
"""
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time

from Xlib import X, XK, display
from Xlib.ext import xtest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
results = []


def check(name, passed, detail=""):
    results.append(bool(passed))
    print(("PASS " if passed else "FAIL ") + name + ("" if passed else f"   -> {detail}"), flush=True)


def wait_for(condition, timeout=8.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.05)
    return bool(condition())


def gone(pid):
    """has the process ended (a zombie counts)"""
    try:
        with open(f"/proc/{pid}/status") as f:
            return "State:\tZ" in f.read()
    except OSError:
        return True  # it can disappear at any moment, also while being read


def session_processes(session):
    """pids of all processes carrying this test's session id"""
    wanted, found = f"I3_SESSION_ID={session}".encode(), []
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            with open(f"/proc/{pid}/environ", "rb") as f:
                if wanted in f.read().split(b"\0") and int(pid) != os.getpid():
                    found.append(int(pid))
        except OSError:
            pass  # another user's process, or it just exited
    return found


def stop_session(session):
    """stop everything the test started and wait for it; returns what survived"""
    for sig in (signal.SIGTERM, signal.SIGKILL):
        for pid in session_processes(session):
            try:
                os.kill(pid, sig)
            except OSError:
                pass
        if wait_for(lambda: not session_processes(session), 5):
            break
    return session_processes(session)


def run_tests(tmp, env, x, i3_process):
    root = x.screen().root
    home = env["HOME"]
    i3dir = f"{home}/.config/i3"

    def i3msg(*args):
        return subprocess.run(["i3-msg", *args], env=env, capture_output=True, text=True, check=False).stdout

    def own(*pattern):
        out = subprocess.run([f"{i3dir}/own-pids.sh", *pattern], env=env, capture_output=True,
                             text=True, check=False).stdout
        return [int(p) for p in out.split()]

    def daemons():
        return own("-f", r"^/usr/bin/python3 [^ ]*/\.config/i3/bar-autohide\.py$")

    def bar_states():
        states = []
        for window in root.query_tree().children:
            try:
                if str(window.get_wm_name()).startswith("polybar-"):
                    states.append(window.get_attributes().map_state)
            except Exception:  # the window just closed
                pass
        return states

    def hidden():
        states = bar_states()
        return bool(states) and all(s == X.IsUnmapped for s in states)

    def visible():
        states = bar_states()
        return bool(states) and all(s == X.IsViewable for s in states)

    def stays(condition, seconds=1.0):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if not condition():
                return False
            time.sleep(0.05)
        return True

    def super_key(kind):
        xtest.fake_input(x, kind, x.keysym_to_keycode(XK.string_to_keysym("Super_L")))
        x.sync()

    def notes():
        if not os.path.exists(f"{tmp}/notifications"):
            return ""
        with open(f"{tmp}/notifications") as f:
            return f.read()

    def start_bar():
        subprocess.run([f"{i3dir}/start-bar.sh"], env=env, check=False, timeout=30,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def super_works():
        super_key(X.KeyPress)
        shown = wait_for(visible, 3)
        super_key(X.KeyRelease)
        return shown and wait_for(hidden, 3)

    bars = i3msg("-t", "get_bar_config").strip()
    check("the i3 config starts no i3bar", bars == "[]", bars)

    # at login: monitor-setup.sh starts the bar, also when there is no eDP screen (as here)
    subprocess.run([f"{i3dir}/monitor-setup.sh"], env=env, check=False, timeout=30,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    check("monitor-setup.sh starts the bar without a laptop screen",
          wait_for(lambda: hidden() and len(daemons()) == 1, 10), (bar_states(), daemons()))
    check("the bar stays hidden", stays(hidden), bar_states())
    super_key(X.KeyPress)
    check("holding Super shows it", wait_for(visible, 3) and stays(visible), bar_states())
    super_key(X.KeyRelease)
    check("releasing Super hides it", wait_for(hidden, 3), bar_states())

    before, old_daemon = own("-x", "polybar"), daemons()
    start_bar()
    check("after start-bar.sh runs again: one new bar and one daemon",
          wait_for(hidden) and len(daemons()) == 1 and daemons() != old_daemon
          and len(own("-x", "polybar")) == len(before) and own("-x", "polybar") != before,
          (before, own("-x", "polybar"), old_daemon, daemons()))
    check("Super works after the restart", super_works(), bar_states())

    # polybar alone restarts while the daemon keeps running
    daemon = daemons()
    monitors = []
    for pid in own("-x", "polybar"):
        with open(f"/proc/{pid}/environ", "rb") as f:
            monitors += [v[8:].decode() for v in f.read().split(b"\0") if v.startswith(b"MONITOR=")]
        os.kill(pid, signal.SIGKILL)
    time.sleep(1.5)
    replacements = [subprocess.Popen(["polybar", "main"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                     env=dict(env, MONITOR=m, BAR_OVERLAY="true")) for m in monitors]
    check("polybar restarted on its own is found again", wait_for(hidden) and super_works(), bar_states())
    time.sleep(10)  # longer than the daemon waits before giving up
    check("...by the same daemon, which does not give up",
          daemons() == daemon and "polybar" not in notes(), (daemon, daemons(), notes()))

    # a binding mode that is already active when the daemon starts
    os.kill(daemons()[0], signal.SIGTERM)
    wait_for(lambda: not daemons())
    i3msg("mode", "resize")
    late = subprocess.Popen(["/usr/bin/python3", f"{i3dir}/bar-autohide.py"], env=env)
    check("resize mode that was active before the daemon started shows the bar",
          wait_for(visible, 5) and stays(visible), bar_states())
    i3msg("mode", "default")
    check("leaving resize mode hides it", wait_for(hidden, 3), bar_states())

    # polybar crashes and stays away
    for process in replacements:
        process.kill()
        process.wait()
    crashed = time.monotonic()
    check("a crash is not reported at once", stays(lambda: "polybar" not in notes(), 3), notes())
    check("a crashed polybar is reported", wait_for(lambda: "polybar stopped" in notes(), 15), notes())
    waited = time.monotonic() - crashed
    check("...after a few seconds", 6 <= waited <= 14, f"{waited:.1f} s")
    check("...and the daemon exits instead of searching for ever",
          wait_for(lambda: late.poll() is not None, 5))

    start_bar()
    check("start-bar.sh (Super+Shift+c) brings polybar back",
          wait_for(hidden) and super_works(), bar_states())

    # polybar cannot start at all
    config = f"{home}/.config/polybar/config.ini"
    os.rename(config, config + ".away")
    start_bar()
    check("a polybar that does not start is reported, with nothing left over",
          "polybar did not start" in notes() and wait_for(lambda: not own("-x", "polybar") and not daemons()),
          (notes(), own("-x", "polybar"), daemons()))
    os.rename(config + ".away", config)
    start_bar()
    check("...and the bar works again once it can", wait_for(hidden) and super_works(), bar_states())

    daemon = daemons()
    i3msg("exit")
    i3_process.wait(timeout=10)
    check("the daemon exits when i3 exits", len(daemon) == 1 and wait_for(lambda: gone(daemon[0]), 5), daemon)


def main():
    missing = [c for c in ("Xvfb", "i3", "i3-msg", "polybar") if not shutil.which(c)]
    if missing:
        if os.environ.get("CI"):
            sys.exit(f"FAIL  bar tests cannot run, not installed: {', '.join(missing)}")
        print(f"SKIP  bar tests: not installed: {', '.join(missing)}")
        return
    with tempfile.TemporaryDirectory() as tmp:
        home, runtime, fake = f"{tmp}/home", f"{tmp}/run", f"{tmp}/bin"
        shutil.copytree(f"{REPO}/.config", f"{home}/.config")
        os.makedirs(runtime, mode=0o700)
        os.makedirs(fake)
        with open(f"{fake}/notify-send", "w") as f:
            f.write(f'#!/bin/sh\necho "$@" >>"{tmp}/notifications"\n')
        os.chmod(f"{fake}/notify-send", 0o755)
        # never start your own autostart programs or a status command here
        with open(f"{tmp}/i3.conf", "w") as f:
            f.write("# i3 config file (v4)\nfont pango:monospace 10\n"
                    'mode "resize" {\n    bindsym Escape mode "default"\n}\n'
                    # the real appearance file, where a bar block would be
                    f"include {home}/.config/i3/appearance\n")
        env = {k: v for k, v in os.environ.items()
               if k not in ("I3SOCK", "WAYLAND_DISPLAY", "XAUTHORITY", "XDG_CONFIG_HOME")}
        env.update(HOME=home, XDG_RUNTIME_DIR=runtime, XDG_CONFIG_HOME=f"{home}/.config",
                   PATH=f"{fake}:{env['PATH']}", I3_SESSION_ID=f"bar-test-{os.getpid()}",
                   DBUS_SESSION_BUS_ADDRESS="unix:path=/nonexistent", PYTHONDONTWRITEBYTECODE="1")

        read_end, write_end = os.pipe()
        server = subprocess.Popen(["Xvfb", "-displayfd", str(write_end), "-screen", "0", "1280x720x24",
                                   "-nolisten", "tcp"], pass_fds=[write_end],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        os.close(write_end)
        i3_process = None
        try:
            with os.fdopen(read_end) as pipe:
                env["DISPLAY"] = ":" + pipe.readline().strip()
            i3_process = subprocess.Popen(["i3", "-c", f"{tmp}/i3.conf"], env=env,
                                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

            def socket_path():
                return subprocess.run(["i3", "--get-socketpath"], env=env, capture_output=True,
                                      text=True, check=False).stdout.strip()

            # refuse to continue unless the socket belongs to the i3 started above
            if not wait_for(lambda: socket_path().startswith(runtime + "/") and os.path.exists(socket_path())):
                sys.exit(f"FAIL  the test i3 did not start (socket: '{socket_path()}')")
            env["I3SOCK"] = socket_path()
            x = display.Display(env["DISPLAY"])
            run_tests(tmp, env, x, i3_process)
            x.close()
        finally:
            left = stop_session(env["I3_SESSION_ID"])
            check("the test leaves no process behind", not left, left)
            for process in (i3_process, server):
                if process and process.poll() is None:
                    process.terminate()
                    process.wait(timeout=5)
    print(f"{sum(results)}/{len(results)} passed")
    sys.exit(0 if results and all(results) else 1)


if __name__ == "__main__":
    main()
