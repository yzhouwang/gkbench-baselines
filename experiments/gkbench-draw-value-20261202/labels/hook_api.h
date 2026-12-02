
extern "C" {
GK_API void draw_begin(void *c,int mode,int i,int j) {
    draw_target=static_cast<Core*>(c);draw_mode=mode;draw_i=i;draw_j=j;draw_obs={};
}
GK_API void draw_finish(DrawWitness *out) {*out=draw_obs;draw_target=nullptr;}
}
