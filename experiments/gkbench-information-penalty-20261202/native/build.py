"""Build the fixed rules-67 research kernel in an isolated temporary directory."""
import argparse
import hashlib
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile

HERE=Path(__file__).resolve().parent
EXACT=HERE.parents[1]/"gkbench-p3-research-20261201/exact"

def replace(src, old, new):
    if src.count(old)!=1:
        raise ValueError(f"Unexpected pinned source around {old!r}")
    return src.replace(old,new)

def build(checkout, output):
    src=checkout/"GakumasCLI/native"
    base=replace((src/"core_base.h").read_text(), "    const RoundDesc *R;",
                 "    const RoundDesc *R;\n    double info_sum; int info_events;")
    deck=replace((src/"core_deck.h").read_text(), "// deck.py _draw\n",
                 (HERE/"draw.h").read_text()+"\n// deck.py _draw\n")
    deck=replace(deck,"            deck_shuffle(c);\n            if (zlen(c, Z_DECK) == 0)",
                 "            deck_shuffle(c);\n            info_after_recycle(c, count - nd);\n            if (zlen(c, Z_DECK) == 0)")
    core=(src/"core_search.h").read_text()
    core=replace(core,"struct Completion {","struct Completion { double charge; int events;")
    core=replace(core,"    if (a->score != b->score) return a->score > b->score;",
                 """    if (a->charge != b->charge) {
        const double av = static_cast<double>(a->score) - a->charge;
        const double bv = static_cast<double>(b->score) - b->charge;
        if (av != bv) return av > bv;
    } else if (a->score != b->score) return a->score > b->score;""")
    core=replace(core,"    dst->major = src->major;","    dst->charge = src->charge; dst->events = src->events;\n    dst->major = src->major;")
    core=replace(core,"        s->has_best = 1;","        info_best_sum = r->charge; info_best_events = r->events;\n        s->has_best = 1;")
    core=replace(core,"    r->score = c->g.st.score;","    r->charge = c->info_sum; r->events = c->info_events;\n    r->score = c->g.st.score;")
    core=replace(core,"struct Search {","struct PrefixNode;\nstruct Search {\n    PrefixNode *prefixes; uint16_t prefix_count; Core *snapshots; int snapshot_count; int prefix_complete, proof_length; double proof_score; uint16_t proof_path[18];")
    core=replace(core,"GK_FN int stopped(Search *s) {","GK_FN int stopped(Search *s) {\n    if (s->prefix_complete) return 1;")
    memo=(EXACT/"memo_playout.h").read_text()
    memo=replace(memo,"    int64_t score, stamina;","    int64_t score, stamina; double charge; int events;")
    memo=replace(memo,"    node.score = c->g.st.score;","    node.score = c->g.st.score; node.charge = c->info_sum; node.events = c->info_events;")
    memo=replace(memo,"    line->score = node->score;","    line->score = node->score; line->charge = node->charge; line->events = node->events;")
    memo=replace(memo,"line->score == s->proof_score","(static_cast<double>(line->score) - line->charge) == s->proof_score")
    cert=(EXACT/"certificate.h").read_text()
    cert=replace(cert,"    int64_t best_score;","    double best_score;")
    cert=replace(cert,"        bool wins = !proof.have_best || c->g.st.score > proof.best_score;",
                 "        const double objective = static_cast<double>(c->g.st.score) - c->info_sum;\n        bool wins = !proof.have_best || objective > proof.best_score;")
    cert=replace(cert,"            proof.best_score = c->g.st.score;","            proof.best_score = objective;")
    marker="GK_FN int playout(Search *s, const double *pol, int greedy) {"
    core=replace(core,marker,memo+"\n"+cert+"\n"+marker+"\n    if (s->prefixes) return prefix_playout(s, pol, greedy);")
    anchor="    playout(s, zero, 1);"
    core=replace(core,anchor,"""    s->prefixes = nullptr;
    s->proof_length = -1;
    s->prefix_complete = 0;
    s->snapshots = nullptr; s->snapshot_count = 0;
    const char *m = getenv("GKMSCLIGPU_DRINK_MACRO");
    const char *q = getenv("GKMSCLIGPU_SELECT_SEARCH");
    if (!s->rules && s->P->deadline < 0 && s->P->transitions >= 0 &&
        s->P->transitions <= 65000 && !(m && *m == '1') && !(q && *q == '1')) {
        s->prefixes = static_cast<PrefixNode*>(malloc(sizeof(PrefixNode) * (s->P->transitions + S_MAXPATH + 1)));
        if (s->prefixes) { s->snapshots = static_cast<Core*>(malloc(sizeof(Core) * 16)); s->prefix_count = 0; prefix_init(s->prefixes[0], s->root); }
    }
    try_certificate(s);
"""+anchor)
    core=replace(core,"    R->n_keys = s->n_keys;","    free(s->prefixes); free(s->snapshots);\n    R->n_keys = s->n_keys;")
    api=(src/"api.cpp").read_text()+"\n"+(HERE/"api.h").read_text()
    with tempfile.TemporaryDirectory() as td:
        work=Path(td)
        for p in src.glob("*.h"):
            shutil.copyfile(p,work/p.name)
        for fn,body in [('core_base.h',base),('core_deck.h',deck),('core_search.h',core),('api.cpp',api)]:
            (work/fn).write_text(body)
        compiler=shutil.which("clang++") or shutil.which("g++")
        subprocess.run([compiler,"-O3","-ffp-contract=off","-std=c++17","-shared","-fPIC","-pthread",str(work/'api.cpp'),"-o",str(output.resolve())],check=True)
    print(hashlib.sha256(output.read_bytes()).hexdigest(),output)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument('checkout',type=Path);p.add_argument('output',type=Path,nargs='?',
        default=HERE/('libgkmscore-info.dylib' if platform.system()=='Darwin' else 'libgkmscore-info.so'))
    args=p.parse_args();build(args.checkout,args.output)
