"""Keep this study's lanes on one Linux machine within the thread cap shared with other sessions' jobs (the user's
rule: at most 24 threads in all, with any other session's jobs), and end them at the deadline.

    cap_guard.py DEADLINE_EPOCH LANE [LANE ...]        (run from the repo; lanes in the order they are kept longest)

Every 60 s it measures, over 10 s, the machine's busy logical CPUs (/proc/stat) and this study's own share (the CPU
ticks of every process in a running lane's process group, out/lanes/LANE.pgid). Others = busy - mine. With 8
workers a lane: if 8 x (running lanes) + others > CAP + 1 at two checks in a row, the last running lane in the list
is paused (SIGSTOP to its group; out/lanes/LANE.paused); if 8 x (running lanes + 1) + others <= CAP at three checks
in a row, the first paused lane is resumed. At the deadline every lane's group is resumed and sent SIGTERM, and
out/lanes/stop is written (rows written so far stay). Ends when no lane runner is alive. Log: out/lanes/guard.log.
"""
import os
import signal
import sys
import time
from pathlib import Path

CAP, W = 24, 8
deadline = int(sys.argv[1])
lanes = sys.argv[2:]
L = Path("out/lanes")
HZ = os.sysconf("SC_CLK_TCK")
paused, over, under = [], 0, 0


def log(msg):
    with open(L / "guard.log", "a") as f:
        f.write(time.strftime("%F %T ") + msg + "\n")


def pgid(lane):
    try:
        return int((L / f"{lane}.pgid").read_text())
    except (OSError, ValueError):
        return None


def alive(lane):
    try:
        os.kill(int((L / f"{lane}.runner").read_text()), 0)
        return True
    except (OSError, ValueError):
        return False


def cpu_total():
    v = list(map(int, open("/proc/stat").readline().split()[1:]))
    return sum(v[:8]), v[3] + v[4]


def mine(groups):
    """CPU ticks of every process in GROUPS, by pid (a worker that ends between two samples drops out; one that starts
    counts from zero), so a pool's recycled workers do not turn into a negative share."""
    t = {}
    for p in os.listdir("/proc"):
        if p.isdigit():
            try:
                s = open(f"/proc/{p}/stat").read().rsplit(")", 1)[1].split()
                if int(s[2]) in groups:
                    t[int(p)] = int(s[11]) + int(s[12])
            except (OSError, ValueError, IndexError):
                pass
    return t


def sig(g, s):
    try:
        os.killpg(g, s)
    except OSError:
        pass


ncpu = os.cpu_count()
log(f"guard start: cap {CAP}, lanes {lanes}, deadline {time.strftime('%F %T', time.localtime(deadline))}, {ncpu} cpus")
while True:
    if time.time() >= deadline:
        (L / "stop").write_text("deadline\n")
        for ln in lanes:
            g = pgid(ln)
            if g:
                sig(g, signal.SIGCONT)
                sig(g, signal.SIGTERM)
        log("deadline: every lane stopped")
        break
    if not any(alive(ln) for ln in lanes):
        log("no lane runner alive: guard ends")
        break
    groups = {g for g in (pgid(ln) for ln in lanes) if g}
    t0, i0 = cpu_total(); m0 = mine(groups)
    time.sleep(10)
    t1, i1 = cpu_total(); m1 = mine(groups)
    busy = (t1 - t0 - (i1 - i0)) / max(1, t1 - t0) * ncpu
    own = sum(v - m0.get(k, 0) for k, v in m1.items()) / HZ / 10
    others = max(0.0, busy - own)
    paused = [ln for ln in paused if pgid(ln)]            # a lane whose item ended is no longer paused
    running = [ln for ln in lanes if pgid(ln) and ln not in paused]
    over = over + 1 if W * len(running) + others > CAP + 1 else 0
    under = under + 1 if paused and W * (len(running) + 1) + others <= CAP else 0
    if over >= 2 and running:
        ln = running[-1]
        sig(pgid(ln), signal.SIGSTOP); paused.append(ln); (L / f"{ln}.paused").write_text(time.strftime("%T\n"))
        log(f"pause {ln}: others {others:.1f}, mine {own:.1f}, running {running}")
        over = 0
    elif under >= 3:
        ln = paused.pop(0)
        sig(pgid(ln), signal.SIGCONT); (L / f"{ln}.paused").unlink(missing_ok=True)
        log(f"resume {ln}: others {others:.1f}, mine {own:.1f}")
        under = 0
    with open(L / "guard.now", "w") as f:
        f.write(f"{time.strftime('%T')} busy {busy:.1f} mine {own:.1f} others {others:.1f} running {running} paused {paused}\n")
    time.sleep(50)
