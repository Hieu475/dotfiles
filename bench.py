#!/usr/bin/python3
"""Measure what the desktop layer costs: processes, memory (PSS and RSS) and CPU.

Measure inside the i3 session, with the same applications open every time:

    ./bench.py --save before.json          # 3 runs of 20 s
    (change the config, log in again)
    ./bench.py --save after.json
    ./bench.py --compare before.json after.json

PSS splits shared memory between the processes using it, so it can be added up.
RSS counts shared pages in full for every process, so its total reads too high.
PSS of some processes (for example Xorg running as root) cannot be read: they are
listed with '-' and left out of the PSS total; the report says how many.
CPU is given as % of ONE core and as % of the WHOLE machine (all cores = 100).
Finished child processes (the i3blocks scripts) count for their parent.
Browser, editor and terminal are deliberately left out.
"""
import argparse
import json
import os
import statistics
import sys
import time

NAMES = ("i3", "i3bar", "i3blocks", "Xorg", "picom", "ibus-daemon", "ibus-engine-bam", "ibus-x11",
         "ibus-ui-gtk3", "ibus-extension-", "copyq", "nm-applet", "pasystray", "xfce4-power-man",
         "xfce4-notifyd", "xss-lock", "polkit-gnome-au", "polybar", "xfconfd", "libinput-debug-")
SCRIPTS = ("autotiling.py", "gestures.py", "window-shots.py", "bar-autohide.py", "bar-title.py")
TICKS = os.sysconf("SC_CLK_TCK")
CORES = os.cpu_count() or 1


def read(path):
    with open(path, "rb") as f:
        return f.read().decode(errors="replace")


def desktop_processes():
    found = {}
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            comm = read(f"/proc/{pid}/comm").strip()
            if comm.startswith("python"):
                args = read(f"/proc/{pid}/cmdline").split("\0")
                comm = next((s for s in SCRIPTS if any(a.endswith(s) for a in args[1:2])), None)
            elif comm not in NAMES + SCRIPTS:
                comm = None
            if comm:
                found[int(pid)] = comm
        except OSError:
            pass
    return found


def field_kb(path, key):
    """value in kB of a 'Key:  123 kB' line, or None if it cannot be read"""
    try:
        for line in read(path).splitlines():
            if line.startswith(key + ":"):
                return int(line.split()[1])
    except OSError:
        pass
    return None


def cpu_ticks(pid):
    """own CPU time plus that of finished child processes"""
    try:
        fields = read(f"/proc/{pid}/stat").rsplit(")", 1)[1].split()
        return sum(int(fields[i]) for i in (11, 12, 13, 14))
    except (OSError, IndexError, ValueError):
        return None


def sample(seconds):
    procs = desktop_processes()
    start = {pid: cpu_ticks(pid) for pid in procs}
    time.sleep(seconds)
    rows = {}
    for pid, name in procs.items():
        begin, end = start[pid], cpu_ticks(pid)
        if begin is None or end is None:
            continue
        pss = field_kb(f"/proc/{pid}/smaps_rollup", "Pss")
        rss = field_kb(f"/proc/{pid}/status", "VmRSS") or 0
        row = rows.setdefault(name, {"count": 0, "pss_mb": 0.0, "rss_mb": 0.0, "no_pss": 0, "cpu_core": 0.0})
        row["count"] += 1
        row["rss_mb"] += rss / 1024
        if pss is None:
            row["no_pss"] += 1
        else:
            row["pss_mb"] += pss / 1024
        row["cpu_core"] += (end - begin) / TICKS / seconds * 100
    return rows


def totals(rows):
    out = {key: sum(r[key] for r in rows.values()) for key in ("count", "pss_mb", "rss_mb", "no_pss", "cpu_core")}
    out["cpu_machine"] = out["cpu_core"] / CORES
    return out


def measure(runs, seconds):
    results = []
    for number in range(1, runs + 1):
        print(f"run {number}/{runs}: sampling {seconds:.0f} s ...", file=sys.stderr)
        results.append(sample(seconds))
    return {
        "time": time.strftime("%Y-%m-%d %H:%M"),
        "session": os.environ.get("XDG_CURRENT_DESKTOP", "?"),
        "cores": CORES,
        "seconds": seconds,
        "runs": results,
    }


def summary(report):
    """median, lowest and highest total over the runs"""
    per_run = [totals(rows) for rows in report["runs"]]
    return {key: (statistics.median(t[key] for t in per_run),
                  min(t[key] for t in per_run),
                  max(t[key] for t in per_run))
            for key in per_run[0]}


def processes(report):
    return sorted({name for rows in report["runs"] for name in rows})


def print_report(report):
    print(f"session: {report['session']} | {report['cores']} cores | "
          f"{len(report['runs'])} runs x {report['seconds']:.0f} s | {report['time']}")
    if not any("i3" in rows for rows in report["runs"]):
        print("NOTE: i3 is not running, so this does not describe the i3 desktop.")
    print(f"\n{'process (median)':18}{'count':>6}{'PSS MB':>9}{'RSS MB':>9}{'CPU %core':>11}")
    table = []
    for name in processes(report):
        rows = [r[name] for r in report["runs"] if name in r]
        med = {k: statistics.median(r[k] for r in rows) for k in rows[0]}
        table.append((name, med))
    for name, med in sorted(table, key=lambda item: -item[1]["rss_mb"]):
        pss = "-" if med["no_pss"] >= med["count"] else f"{med['pss_mb']:.1f}"
        print(f"{name:18}{med['count']:6.0f}{pss:>9}{med['rss_mb']:9.1f}{med['cpu_core']:11.2f}")
    print(f"\n{'TOTAL':18}{'median':>10}{'lowest':>10}{'highest':>10}")
    labels = (("count", "processes"), ("pss_mb", "PSS MB"), ("rss_mb", "RSS MB"),
              ("cpu_core", "CPU % of 1 core"), ("cpu_machine", "CPU % of machine"))
    values = summary(report)
    for key, label in labels:
        median, low, high = values[key]
        print(f"{label:18}{median:10.2f}{low:10.2f}{high:10.2f}")
    if values["no_pss"][2]:
        print(f"PSS total leaves out {values['no_pss'][0]:.0f} process(es) whose PSS cannot be read.")


# smallest change worth reporting: (absolute, share of the 'before' value)
THRESHOLDS = {"count": (0, 0.0), "pss_mb": (5.0, 0.02), "rss_mb": (5.0, 0.02),
              "cpu_core": (0.5, 0.0), "cpu_machine": (0.05, 0.0)}


def judge(key, before, after):
    """before / after are (median, lowest, highest) of the runs"""
    absolute, share = THRESHOLDS[key]
    if abs(after[0] - before[0]) <= max(absolute, share * before[0]):
        return "no meaningful change"
    # if the ranges of the runs overlap, the difference may just be noise
    if before[1] <= after[2] and after[1] <= before[2]:
        return "within run-to-run noise"
    return "lower" if after[0] < before[0] else "higher"


def compare(before, after):
    print(f"before: {before['session']}, {before['time']}   after: {after['session']}, {after['time']}")
    warnings = []
    if before["session"] != after["session"]:
        warnings.append("different desktop sessions")
    if before["cores"] != after["cores"]:
        warnings.append("different core counts")
    if before["seconds"] != after["seconds"] or len(before["runs"]) != len(after["runs"]):
        warnings.append("different sample length or number of runs")
    a, b = summary(before), summary(after)
    if a["no_pss"][0] != b["no_pss"][0]:
        warnings.append("PSS could be read for a different number of processes, so PSS totals do not match up")
    for text in warnings:
        print("WARNING:", text)
    gone = sorted(set(processes(before)) - set(processes(after)))
    new = sorted(set(processes(after)) - set(processes(before)))
    print("processes only before:", ", ".join(gone) or "-")
    print("processes only after: ", ", ".join(new) or "-")
    print(f"\n{'median of totals':18}{'before':>10}{'after':>10}{'change':>10}  verdict")
    for key, label in (("count", "processes"), ("pss_mb", "PSS MB"), ("rss_mb", "RSS MB"),
                       ("cpu_core", "CPU % of 1 core"), ("cpu_machine", "CPU % of machine")):
        m1, m2 = a[key][0], b[key][0]
        print(f"{label:18}{m1:10.2f}{m2:10.2f}{m2 - m1:+10.2f}  {judge(key, a[key], b[key])}")


def main():
    parser = argparse.ArgumentParser(description="Benchmark the i3 desktop layer.")
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--seconds", type=float, default=20.0, help="length of each run")
    parser.add_argument("--save", metavar="FILE", help="also write the raw result as JSON")
    parser.add_argument("--compare", nargs=2, metavar=("BEFORE", "AFTER"))
    args = parser.parse_args()

    if args.compare:
        reports = []
        for path in args.compare:
            with open(path, encoding="utf-8") as f:
                reports.append(json.load(f))
        compare(*reports)
        return
    if args.runs < 1 or args.seconds <= 0:
        parser.error("--runs and --seconds must be positive")
    report = measure(args.runs, args.seconds)
    if args.save:
        with open(args.save, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=1)
    print_report(report)


if __name__ == "__main__":
    main()
