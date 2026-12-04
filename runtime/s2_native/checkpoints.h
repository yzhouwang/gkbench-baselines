// Each checkpoint keeps exactly the same byte ranges that core_copy would copy.
// The flat arena and descriptors together fit in the former 16-Core allocation.
struct CheckpointSpan { uint32_t offset, bytes; };
struct CheckpointRecord {
    uint32_t start, count;
    CheckpointSpan keep[CORE_MAX_SPANS + 1];
};
enum { CHECKPOINTS = 128 };
struct CheckpointPool {
    uint32_t next;
    CheckpointRecord records[CHECKPOINTS];
    unsigned char data[sizeof(Core) * 16 - sizeof(CheckpointRecord) * CHECKPOINTS - 8];
};
static_assert(sizeof(CheckpointPool) <= sizeof(Core) * 16, "checkpoint arena exceeds existing budget");

static inline int save_checkpoint(CheckpointPool *pool, int index, const Core *src) {
    if (index == 0) pool->next = 0;
    if (pool->next == sizeof(pool->data)) return 0;
    CheckpointRecord &record = pool->records[index];
    CoreSpan tails[CORE_MAX_SPANS];
    const int count = core_tails(src, tails, 0);
    uint32_t at = 0, used = 0;
    record.start = pool->next;
    record.count = 0;
    for (int i = 0; i <= count; ++i) {
        const uint32_t end = i == count ? sizeof(Core) : tails[i].a;
        if (end > at) {
            const uint32_t size = end - at;
            record.keep[record.count++] = {at, size};
            used += size;
        }
        if (i < count) at = tails[i].b;
    }
    if (used > sizeof(pool->data) - pool->next) {
        pool->next = sizeof(pool->data);
        return 0;
    }
    unsigned char *dest = pool->data + record.start;
    for (uint32_t i = 0; i < record.count; ++i) {
        const auto span = record.keep[i];
        memcpy(dest, reinterpret_cast<const unsigned char*>(src) + span.offset, span.bytes);
        dest += span.bytes;
    }
    pool->next += used;
    return 1;
}

static inline void restore_checkpoint(Core *dest, const CheckpointPool *pool, int index) {
    const CheckpointRecord &record = pool->records[index];
    const unsigned char *src = pool->data + record.start;
    for (uint32_t i = 0; i < record.count; ++i) {
        const auto span = record.keep[i];
        memcpy(reinterpret_cast<unsigned char*>(dest) + span.offset, src, span.bytes);
        src += span.bytes;
    }
}
