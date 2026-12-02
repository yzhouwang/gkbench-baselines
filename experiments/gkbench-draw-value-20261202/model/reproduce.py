"""Rebuild the trained table independently and time fitting plus held-out diagnostics."""
from pathlib import Path
from types import SimpleNamespace
import contextlib
import hashlib
import io
import json
import tempfile
import time

import fit

HERE = Path(__file__).resolve().parent


def main():
    args = SimpleNamespace(labels=HERE.parent/"labels/pairs.jsonl",
                           master=Path("/private/tmp/gkbench-p3-rules67/GakumasCLI/ro/master/tables"))
    with tempfile.TemporaryDirectory() as work:
        fit.HERE = Path(work)
        cpu,wall = time.process_time(),time.monotonic()
        with contextlib.redirect_stdout(io.StringIO()):
            fit.fit_model(args)
        cpu,wall=time.process_time()-cpu,time.monotonic()-wall
        hashes={}
        for name in ("draw-model.json","training.json"):
            data=(fit.HERE/name).read_bytes()
            assert data == (HERE/name).read_bytes(), name
            hashes[name]=hashlib.sha256(data).hexdigest()
    out=dict(rebuilt_sha256=hashes,fit_and_diagnostics_process_cpu_s=cpu,fit_and_diagnostics_elapsed_s=wall)
    (HERE/"rebuild.json").write_text(json.dumps(out,indent=2)+"\n")
    print(out)


if __name__=="__main__":
    main()
