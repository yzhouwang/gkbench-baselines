"""drop_reserves.py STARTED DROPFILE EPOCH: remove from STARTED the reserve lines (key<TAB>EPOCH, exactly) of the keys in
DROPFILE; every other line (the pool's own starts) is kept. Read, filter, write a temp file, rename: a start appended
in the milliseconds between the read and the rename would be lost, and is re-read and kept by a second pass."""
import os
import sys
p, dropf, epoch = sys.argv[1], sys.argv[2], sys.argv[3]
drop = {f"{k.strip()}\t{epoch}" for k in open(dropf) if k.strip()}
for attempt in range(2):
    with open(p) as fh:
        lines = fh.read().splitlines()
    keep = [x for x in lines if x not in drop]
    tmp = p + ".tmp"
    with open(tmp, "w") as fh:
        fh.write("\n".join(keep) + "\n")
    after = open(p).read().splitlines()
    if len(after) == len(lines):            # nothing appended meanwhile: swap in
        os.replace(tmp, p)
        print(f"dropped {len(lines) - len(keep)} reserve lines; {len(keep)} lines kept")
        break
else:
    raise SystemExit("the file kept growing; not replaced")
