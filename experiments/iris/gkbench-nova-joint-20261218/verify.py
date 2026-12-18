"""Check the published Nova results in isolation. Requires only Python and NumPy."""
from pathlib import Path
import csv
import json
import math
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent


def compare(a, b):
    if isinstance(a, dict):
        assert a.keys() == b.keys()
        for k in a:
            compare(a[k], b[k])
    elif isinstance(a, list):
        for left, right in zip(a, b, strict=True):
            compare(left, right)
    elif isinstance(a, float):
        assert math.isclose(a, b, rel_tol=1e-11, abs_tol=1e-11), (a, b)
    else:
        assert a == b, (a, b)


def check_table(left, right):
    with left.open(encoding='utf-8-sig', newline='') as f, right.open(encoding='utf-8-sig', newline='') as g:
        for a, b in zip(csv.reader(f), csv.reader(g), strict=True):
            for x, y in zip(a, b, strict=True):
                if x != y:
                    compare(float(x), float(y))


def main():
    if not __debug__:
        raise SystemExit('Python assertions must be enabled.')
    with tempfile.TemporaryDirectory() as scratch:
        tmp = Path(scratch)
        for file in ('analysis.py', 'report.py', 'joint.py', 'PLAN.zh.md', 'sealed.sha256',
                     'games.jsonl', 'fresh.json', 'order.json', 'panel_check.json', 'hands.csv',
                     'replay.json', 'explorer.template.html'):
            shutil.copyfile(ROOT/file, tmp/file)
        for script in ('analysis.py', 'report.py'):
            subprocess.run([sys.executable, '-B', script], cwd=tmp, check=True, stdout=subprocess.DEVNULL)
        compare(json.loads((ROOT/'results.json').read_text()), json.loads((tmp/'results.json').read_text()))
        for file in ('deals.csv', 'decisions.csv', 'questions.csv'):
            check_table(ROOT/file, tmp/file)
    print('Verified 352 paired practice deals, 704 scores, all three tables and paired intervals.')


if __name__ == '__main__':
    main()
