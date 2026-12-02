"""Add one scoped test intervention to the pinned ordinary recycle draw loop."""
from pathlib import Path
import hashlib,shutil,subprocess,tempfile
HERE=Path(__file__).resolve().parent
SRC=Path('/private/tmp/gkbench-p3-rules67/GakumasCLI/native')
def main():
    with tempfile.TemporaryDirectory() as path:
        t=Path(path)
        for p in SRC.glob('*.h'):shutil.copy(p,t/p.name)
        h=(t/'core_deck.h').read_text(); anchor='// deck.py _draw\n'
        assert h.count(anchor)==1
        h=h.replace(anchor,(HERE/'hook.h').read_text()+'\n'+anchor)
        anchor='            deck_shuffle(c);\n            if (zlen(c, Z_DECK) == 0)'
        assert h.count(anchor)==1
        h=h.replace(anchor,'            deck_shuffle(c);\n            dose_swap(c, count - nd);\n            if (zlen(c, Z_DECK) == 0)')
        (t/'core_deck.h').write_text(h)
        (t/'api.cpp').write_text((SRC/'api.cpp').read_text()+(HERE/'hook_api.h').read_text())
        dst=HERE/'libgkmscore-draw.dylib'
        subprocess.run(['clang++','-O3','-ffp-contract=off','-std=c++17','-shared','-fPIC','-pthread',str(t/'api.cpp'),'-o',str(dst)],check=True)
        print(hashlib.sha256(dst.read_bytes()).hexdigest())
if __name__=='__main__':main()
