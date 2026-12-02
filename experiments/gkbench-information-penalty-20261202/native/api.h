// Set a thread-local, read-only weight table. The caller owns the buffer and
// holds it through the last search. Begin on an exclusively owned world.
extern "C" {
GK_API void gk_info_begin(void *core, const double *weights, int n, double scale) {
    Core *c = static_cast<Core *>(core);
    c->info_sum = 0.; c->info_events = 0;
    info_weights = weights; info_weight_count = n; info_scale = scale;
    info_best_sum = 0.; info_best_events = 0;
}
GK_API void gk_info_state(const void *core, double *sum, int *count) {
    const Core *c = static_cast<const Core *>(core);
    *sum = c->info_sum; *count = c->info_events;
}
GK_API void gk_info_best(double *sum, int *count) {
    *sum = info_best_sum; *count = info_best_events;
}
GK_API void gk_info_clear() {
    info_weights = nullptr; info_scale = 0.; info_weight_count = 0;
}
}
