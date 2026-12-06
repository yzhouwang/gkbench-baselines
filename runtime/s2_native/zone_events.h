// The hand, grave and lost piles are observed by move phases 29, 30 and 31.
GK_FN int observed_pile(int z) {
    return z == Z_HAND ? 0 : z == Z_GRAVE ? 1 : z == Z_LOST ? 2 : -1;
}

GK_FN uint64_t moved_slot(int slot) { return uint64_t(1) << (slot & 63); }

GK_FN void record_zone_entry(Core *c, int z, int slot) {
    const int k = observed_pile(z);
    if (k < 0) return;
    const uint64_t bit = moved_slot(slot);
    // A manually imported zone may contain the same physical slot twice. Keep
    // the original ordered scan on that zone until a clear or import resets it.
    if (c->move_zone_members[k] & bit) c->move_zone_scan |= 1u << k;
    c->move_zone_members[k] |= bit;
}

GK_FN void record_zone_exit(Core *c, int z, int slot) {
    const int k = observed_pile(z);
    if (k >= 0) c->move_zone_members[k] &= ~moved_slot(slot);
}

GK_FN void clear_observed_pile(Core *c, int z) {
    const int k = observed_pile(z);
    c->g.zone_n[z] = 0;
    c->move_zone_members[k] = 0;
    c->move_zone_scan &= ~(1u << k);
}

GK_FN void import_observed_piles(Core *c) {
    c->move_zone_scan = 0;
    for (int k = 0; k < 3; ++k) {
        const int z = k == 0 ? Z_HAND : k == 1 ? Z_GRAVE : Z_LOST;
        c->move_zone_members[k] = 0;
        for (int i = 0; i < zlen(c, z); ++i) record_zone_entry(c, z, zget(c, z, i));
    }
}
