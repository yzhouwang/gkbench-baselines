"""Build a diagnostic-only deck_draw observer independently of info_after_recycle's k argument."""
from pathlib import Path
import importlib.util,os,shutil,tempfile
HERE=Path(__file__).resolve().parent
NATIVE=HERE.parent/'native'
TRACE_HEAD="""
struct TraceDraw { int n, k, sid[256], up[256]; };
static thread_local int trace_n;
static thread_local TraceDraw trace_rows[32];
static inline void trace_stock_batch(Core *c, int take) {
    const int n=zlen(c,Z_DECK);
    if(trace_n>=32 || n>256){ trace_n=33; return; }
    auto &r=trace_rows[trace_n++];
    r.n=n; r.k=take;
    for(int i=0;i<n;i++) {
        const Card &cd=c->g.cards[zget(c,Z_DECK,i)];
        r.sid[i]=cd.produce_card_id; r.up[i]=cd.current_upgrade_count;
    }
}
"""
TRACE_API="""
extern "C" {
GK_API void gk_trace_reset(){trace_n=0;}
GK_API int gk_trace_count(){return trace_n;}
GK_API void gk_trace_row(int i,int *n,int *k,int *id,int *up){
    const auto &r=trace_rows[i]; *n=r.n; *k=r.k;
    for(int j=0;j<r.n;j++){id[j]=r.sid[j]; up[j]=r.up[j];}
}
}
"""

def main():
    spec=importlib.util.spec_from_file_location('original_builder',NATIVE/'build.py')
    builder=importlib.util.module_from_spec(spec);spec.loader.exec_module(builder)
    with tempfile.TemporaryDirectory() as temp:
        h=Path(temp);builder.HERE=h
        (h/'api.h').write_text((NATIVE/'api.h').read_text()+TRACE_API)
        (h/'draw.h').write_text((NATIVE/'draw.h').read_text()+TRACE_HEAD)
        replace=builder.replace
        def patch(text,old,new):
            text=replace(text,old,new)
            if old.startswith('            deck_shuffle(c);'):
                text=replace(text,'int nd = 0;\n    while (nd < count)', 'int nd = 0; bool previous_recycle = false;\n    while (nd < count)')
                text=replace(text,'        for (int i = 0; i < take; i++) out[nd++]', '        if (previous_recycle && take > 0) trace_stock_batch(c,take);\n        previous_recycle=false;\n        for (int i = 0; i < take; i++) out[nd++]')
                text=replace(text,'            info_after_recycle(c, count - nd);','            info_after_recycle(c, count - nd); previous_recycle=true;')
            return text
        builder.replace=patch
        builder.build(Path(os.environ['GKMS_ROOT']),HERE/'libgkmscore-trace.dylib')
if __name__=='__main__':main()
