"""Build the S2 search accelerator from a separately supplied rules-67 GKMSProject."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import runpy
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ENGINE_REVISION = 'a9ba6865266b7bb525775c5f0d3866536c27b91a'


def substitute(source, old, new, occurrences=1):
    if source.count(old) != occurrences:
        raise ValueError(f'Unexpected rules-67 source near {old!r}')
    return source.replace(old, new)


def patch_search(source):
    # Index and compact trace rows are search-local. Trie nodes remain stationary
    # until the search ends, so a completion only needs a pointer and its choice.
    source = substitute(source, 'struct Completion {',
                        'struct TraceRef { const TraceStep *features; int chosen; };\nstruct Completion {')
    source = substitute(source, 'TraceStep tr[S_MAXPATH];',
                        'union { TraceStep tr[S_MAXPATH]; TraceRef refs[S_MAXPATH]; };')
    source = substitute(source, '    memcpy(dst->tr, src->tr, sizeof(TraceStep) * src->n);',
                        '''    if (src->has_trace == 2)
        memcpy(dst->refs, src->refs, sizeof(TraceRef) * src->n);
    else
        memcpy(dst->tr, src->tr, sizeof(TraceStep) * src->n);''')
    source = substitute(source, '        const TraceStep *ts = &r->tr[k];',
                        '''        const TraceStep *ts = r->has_trace == 2 ? r->refs[k].features : &r->tr[k];
        int chosen = r->has_trace == 2 ? r->refs[k].chosen : ts->chosen;''')
    source = substitute(source, 'i == ts->chosen ?', 'i == chosen ?')

    # Initialize new policy coordinates before use at every live nesting level.
    # The rest of a policy vector is inaccessible until its key is interned.
    source = substitute(source, '    return s->n_keys++;', '''    const int k = s->n_keys++;
    s->zero[k] = s->top[k] = s->top_tmp[k] = 0.0;
    for (int level = 1; level <= s->P->levels; ++level) {
        s->lv_pol[level][k] = s->lv_tmp[level][k] = 0.0;
    }
    return k;''')
    source = substitute(source, '    memset(s->zero, 0, sizeof(s->zero));\n    memset(s->top, 0, sizeof(s->top));', '')
    source = substitute(source, 'memcpy(out, pol, sizeof(double) * S_MAXK)',
                        'memcpy(out, pol, sizeof(double) * s->n_keys)', 2)
    source = substitute(source, 'memcpy(policy, policy_in, sizeof(double) * S_MAXK)',
                        'memcpy(policy, policy_in, sizeof(double) * s->n_keys)')

    source = substitute(source, 'struct Search {', '''struct PrefixNode;
struct CheckpointPool;
struct Search {
    PrefixNode *prefixes;
    uint16_t prefix_count;
    CheckpointPool *snapshots;
    int snapshot_count, prefix_complete, proof_length;
    int64_t proof_score;
    uint16_t proof_path[18];''')
    source = substitute(source, 'GK_FN int stopped(Search *s) {',
                        'GK_FN int stopped(Search *s) {\n    if (s->prefix_complete) return 1;')
    start = 'GK_FN int playout(Search *s, const double *pol, int greedy) {'
    overlays = '\n'.join((HERE/name).read_text() for name in
                         ('checkpoints.h', 'prefix_playout.h', 'certificate.h'))
    source = substitute(source, start, overlays + '\n' + start +
                        '\n    if (s->prefixes) return prefix_playout(s, pol, greedy);')
    anchor = '    playout(s, zero, 1);'
    source = substitute(source, anchor, '''    s->prefixes = nullptr;
    s->proof_length = -1;
    s->prefix_complete = 0;
    s->snapshots = nullptr; s->snapshot_count = 0;
    const char *m = getenv("GKMSCLIGPU_DRINK_MACRO");
    const char *q = getenv("GKMSCLIGPU_SELECT_SEARCH");
    if (!s->rules && s->P->deadline < 0 && s->P->transitions >= 0 &&
        s->P->transitions <= 65000 && !(m && *m == '1') && !(q && *q == '1')) {
        s->prefixes = static_cast<PrefixNode*>(malloc(sizeof(PrefixNode) * (s->P->transitions + S_MAXPATH + 1)));
        if (s->prefixes) {
            s->snapshots = static_cast<CheckpointPool*>(malloc(sizeof(CheckpointPool)));
            s->prefix_count = 0;
            prefix_init(s->prefixes[0], s->root);
        }
    }
    try_certificate(s);
''' + anchor)
    return substitute(source, '    R->n_keys = s->n_keys;',
                      '    free(s->prefixes); free(s->snapshots);\n    R->n_keys = s->n_keys;')


def patch_trigger_index(source):
    source = substitute(source, 'void rebuild_tes_index(Core *c) {',
                        'void rebuild_tes_index(Core *c, int first = 0) {')
    source = substitute(source, '    for(int p=0;p<64;p++) c->phase_candidates[p]=0;',
                        '    if (!first) for(int p=0;p<64;p++) c->phase_candidates[p]=0;')
    source = substitute(source, 'for(int i=0;i<c->g.st.n_tes;i++) {',
                        'for(int i=first;i<c->g.st.n_tes;i++) {')
    return substitute(source, '    rebuild_tes_index(c);', '    rebuild_tes_index(c, S->n_tes - 1);')


def patch_trigger_expiry(source):
    # The source digest pins this block. Preserve subsequent __LINE__ values,
    # which the engine uses to identify unsupported operations.
    first = source.index('    int kept = 0;\n    for (int i = 0; i < S->n_tes;')
    last = source.index('    int ka = 0;', first)
    following_line = source.count('\n', 0, last) + 1
    source = source[:first] + '''    int kept = 0;
    while (kept < S->n_tes && S->tes[kept].remaining_turns != 0) ++kept;
    if (kept < S->n_tes) {
        for (int i = kept + 1; i < S->n_tes; ++i)
            if (S->tes[i].remaining_turns != 0) S->tes[kept++] = S->tes[i];
        S->n_tes = kept;
        rebuild_tes_index(c);
    }
''' + f'#line {following_line}\n' + source[last:]
    scan = '        for (int j = 0; j < S->n_tes; j++) if (S->tes[j].enchant_id == en)'
    return substitute(source, scan,
                      '        if (i < S->n_tes && S->tes[i].enchant_id == en) act = 1; else ' + scan.lstrip())


def compile_gcc_profile(work, target, cxx, flags, profile_dir, training):
    import fcntl

    # GCC derives counter names from the compilation directory and the object
    # basename. Keep both fixed across the two builds even if --output changes.
    profile_dir = profile_dir.resolve()
    counts = profile_dir/'counts'
    stable = profile_dir/'work'
    stable.mkdir(parents=True, exist_ok=True)
    counts.mkdir(exist_ok=True)
    with (profile_dir/'build.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        populated = any(counts.glob('*.gcda'))
        if training and populated:
            raise ValueError('Use a new GCC profile directory for a new training run')
        if not training and not populated:
            raise ValueError('No GCC counters; exercise the instrumented library first')
        for path in work.iterdir():
            shutil.copyfile(path, stable/path.name)
        if training:
            extra = [f'-fprofile-generate={counts}', '-fprofile-update=atomic']
        else:
            extra = [f'-fprofile-use={counts}', '-Werror=missing-profile', '-Werror=coverage-mismatch']
        subprocess.run([cxx, *extra, *flags, 'api.cpp', '-o', 'kernel.so'], cwd=stable, check=True)
        shutil.copy2(stable/'kernel.so', target)


def build(engine, output, cxx, generate=False, profile=None, rng_witness=False, *,
          combined=False, gcc_generate=None, gcc_use=None):
    src = engine/'GakumasCLI/native'
    manifest = json.loads((HERE/'sources.json').read_text())
    output = output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    flags = ['-O3', '-ffp-contract=off', '-std=c++17', '-Wno-unused-function',
             '-Wno-misleading-indentation', '-shared', '-fPIC', '-pthread']
    if combined:
        arch_flag = '-mcpu=native' if platform.machine().lower() in ('aarch64', 'arm64') else '-march=native'
        flags.insert(0, arch_flag)
    if generate:
        flags += ['-fprofile-instr-generate']
    if profile:
        flags += ['-fprofile-instr-use=' + str(profile.resolve()), '-Werror=profile-instr-out-of-date']
    if sys.platform == 'darwin':
        flags += ['-Wl,-install_name,@rpath/' + output.name]
    with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory(dir=output.parent) as staging:
        work = Path(tmp)
        for name, expected in manifest.items():
            data = (src/name).read_bytes()
            if hashlib.sha256(data).hexdigest() != expected:
                raise ValueError(f'{name} differs from GKMSProject {ENGINE_REVISION}')
            (work/name).write_bytes(data)
        for name, patch in [('core_search.h', patch_search), ('core_exam.h', patch_trigger_index),
                            ('core_session.h', patch_trigger_expiry)]:
            path = work/name
            path.write_text(patch(path.read_text()))
        if rng_witness:
            path = work/'api.cpp'
            source = path.read_text()
            marker = 'GK_API int gk_search_result_size(void)'
            source = substitute(source, marker, '''static thread_local MT witness_rng;
GK_API void gk_copy_search_rng(uint32_t *mt, int32_t *mti) {
    memcpy(mt, witness_rng.mt, sizeof(witness_rng.mt)); *mti = witness_rng.mti;
}
''' + marker)
            source = substitute(source, '    policy_search_native(s);',
                                '    policy_search_native(s);\n    witness_rng = s->rng;', 2)
            path.write_text(source)
        if combined:
            runpy.run_path(str(HERE/'combined.py'))['apply'](work)
        target = Path(staging)/output.name
        if gcc_generate or gcc_use:
            compile_gcc_profile(work, target, cxx, flags, gcc_generate or gcc_use, gcc_generate is not None)
        else:
            subprocess.run([cxx, *flags, 'api.cpp', '-o', str(target)], cwd=work, check=True)
        os.replace(target, output)
    print(hashlib.sha256(output.read_bytes()).hexdigest(), output)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--engine', type=Path, required=True, help='GKMSProject source at ' + ENGINE_REVISION)
    p.add_argument('--output', type=Path, required=True, help='destination shared library')
    p.add_argument('--cxx', default=os.environ.get('CXX','clang++'))
    p.add_argument('--combined', action='store_true', help='apply the FanBudget Pro fast paths and target this CPU')
    p.add_argument('--rng-witness', action='store_true', help='enable the optional test-only MT state accessor')
    profiles = p.add_mutually_exclusive_group()
    profiles.add_argument('--profile-generate', action='store_true')
    profiles.add_argument('--profile-use', type=Path, metavar='FILE')
    profiles.add_argument('--gcc-profile-generate', type=Path, metavar='DIR',
                          help='instrument with GCC for a fresh profile directory')
    profiles.add_argument('--gcc-profile-use', type=Path, metavar='DIR',
                          help='optimize with GCC using the corresponding training directory')
    args = p.parse_args()
    build(args.engine.resolve(), args.output, args.cxx, args.profile_generate, args.profile_use, args.rng_witness,
          combined=args.combined, gcc_generate=args.gcc_profile_generate, gcc_use=args.gcc_profile_use)


if __name__ == '__main__':
    main()
