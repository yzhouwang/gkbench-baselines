"""cpu_tally.py: the study's CPU in workstation-equivalent hours, the one tool of addendum 8's budget (as amended after
its pre-game review); the session's earlier tally script with its constants frozen here.

Opening balance 420.0: the tuning study's 399.8 (REPORT.md: every row counted, duplicates included) plus 20.2 allowed
since 15:00 for the frontier's analysis runs before the pilot (the bank, the emulations, the shadow runs), which have
no row-level record. Rows: every rows file under out/pilot*/ on the Mac (the lanes' rows first copied with
env/fetch_rows.sh), each game's cpu field converted by machine: CPU-s / 3600 x 1.15 / F, with F the CPU a game takes
against the Mac's at one thread (Mac 1.0, workstation 1.15, laptop 2.15, Colab 2.87). Timing sample 6 ran on the
workstation.

h: workstation-equivalent hours a tuned-equivalent game, over the pilot's arm rows on C1 (each game weighted by its
arm's CPU ratio from the timing samples).

Projection (--queues DIR: the lanes' queue-<lane>.txt and <lane>.done files, as they stand on the machines): every
queued item not done costs its jobs that have no row on the Mac x its arm's CPU ratio x h, x 1.34 for a C2 game. An
item under way is priced the same way, so its games already played and copied are in the tally, not the projection.

    cpu_tally.py [--queues DIR] [--files]
"""
import glob
import gzip
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from fbtune.colab_claims import row_keys      # noqa: E402

OPENING = 420.0
F = {"mac": 1.0, "ws": 1.15, "lap": 2.15, "colab": 2.87}
C2_FACTOR = 1.34
RATIO = {"control": 0.477, "low-seq-z2+ord-32": 1.0, "race3-16x2": 1.046, "race3-8x3": 0.671, "reuse-tuned": 0.631,
         "reuse-race3-16x2": 0.807, "reusesel-tuned": 0.718, "reuse-race3-8x3": 0.609, "reuse-race3q-8x3": 0.456,
         "norecon-tuned": 0.447, "turnrecon-tuned": 0.731, "norecon-race3-16x2": 0.472, "norecon-race3-8x3": 0.331,
         "norecon-race3-32x2": 0.848}
C1_ARM_FOLDERS = ("pilot-race", "pilot-reuse", "pilot-sel", "pilot-stack", "pilot-nr", "pilot-nr3", "pilot-nr5")


def machine(p):
    if "/colab/" in p:
        return "colab"
    if p.endswith("out/pilot/timing6.jsonl.gz") or "/ws/" in p or "-ws" in p:
        return "ws"
    if "/lap/" in p or "-lap" in p:
        return "lap"
    return "mac"


def rows_of(p):
    try:
        with gzip.open(p, "rt") as fh:
            for line in fh:
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    return
    except (EOFError, OSError):
        return


def tally(show):
    tot, w_c1, eq_c1 = {}, 0.0, 0.0
    for p in sorted(set(glob.glob(str(REPO / "out/pilot*/**/*.jsonl.gz"), recursive=True))):
        rel = str(Path(p).relative_to(REPO))
        m = machine(rel)
        s = n = 0
        folder = rel.split("/")[1]
        for r in rows_of(p):
            s += r.get("cpu", 0.0)
            n += 1
            if folder in C1_ARM_FOLDERS and r.get("setting") in RATIO:
                eq_c1 += RATIO[r["setting"]]
                w_c1 += r.get("cpu", 0.0) / 3600 * 1.15 / F[m]
        wseq = s / 3600 * 1.15 / F[m]
        tot[folder] = tot.get(folder, 0.0) + wseq
        if show:
            print(f"{rel:72s} {m:5s} games {n:6d} ws-eq {wseq:6.1f}")
    return tot, w_c1 / eq_c1


def projection(qdir, h):
    have, out = {}, []
    for q in sorted(Path(qdir).glob("queue-*.txt")):
        lane = q.name[len("queue-"):-len(".txt")]
        d = Path(qdir) / f"{lane}.done"
        done = set(d.read_text().splitlines()) if d.exists() else set()
        for item in q.read_text().splitlines():
            if not item.strip() or item.startswith("#") or item in done:
                continue
            stage, snap, sl, folder = item.split()
            if folder not in have:
                have[folder] = set()
                for p in glob.glob(str(REPO / f"out/{folder}/**/*.jsonl.gz"), recursive=True):
                    have[folder] |= row_keys(p, failed=True)
            a, b = map(int, sl.split(":"))
            jobs = json.loads((REPO / "stages" / f"{stage}.jobs.json").read_bytes())["jobs"][a:b]
            left = [j for j in jobs if f"{j[0]}|{j[1]}" not in have[folder]]
            k = C2_FACTOR if stage.startswith("pilot-c2") else 1.0
            out.append((lane, item, len(left), sum(RATIO[j[0]] for j in left) * h * k))
    return out


def main():
    argv = sys.argv[1:]
    tot, h = tally("--files" in argv)
    rows = sum(tot.values())
    print({k: round(v, 1) for k, v in sorted(tot.items())})
    print(f"opening {OPENING:.1f} + rows {rows:.1f} = {OPENING + rows:.1f} ws-eq hours; h = {h:.5f} ws-eq hours a "
          "tuned-equivalent game (pilot C1 arm rows)")
    if "--queues" in argv:
        items = projection(argv[argv.index("--queues") + 1], h)
        for lane, item, n, c in items:
            print(f"  {lane:6s} {item:52s} games left {n:5d} projected {c:5.1f}")
        rest = sum(c for *_x, c in items)
        print(f"projected remaining {rest:.1f}; study at the end of the queues {OPENING + rows + rest:.1f}")


if __name__ == "__main__":
    main()
