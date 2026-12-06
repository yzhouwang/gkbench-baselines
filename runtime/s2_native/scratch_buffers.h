
struct ScratchBuffers {
    Search *search = nullptr;
    PrefixNode *prefix = nullptr;
    size_t prefix_capacity = 0;
    CheckpointPool *pool = nullptr;
    bool in_use = false;

    ~ScratchBuffers() { free(pool); free(prefix); free(search); }

    Search *get_search() {
        if (search) { arena_count(1); return search; }
        search = static_cast<Search *>(malloc(sizeof(Search)));
        arena_count(search ? 0 : 7);
        return search;
    }

    PrefixNode *get_prefix(size_t count) {
        if (prefix && count <= prefix_capacity) { arena_count(3); return prefix; }
        // The previous call is finished; none of its nodes need copying.
        free(prefix);
        prefix = static_cast<PrefixNode *>(malloc(sizeof(PrefixNode) * count));
        prefix_capacity = prefix ? count : 0;
        arena_count(prefix ? 2 : 7);
        return prefix;
    }

    CheckpointPool *get_pool() {
        if (pool) { arena_count(5); return pool; }
        pool = static_cast<CheckpointPool *>(malloc(sizeof(CheckpointPool)));
        arena_count(pool ? 4 : 7);
        return pool;
    }
};

static thread_local ScratchBuffers worker_buffers;

struct ScratchLease {
    ScratchBuffers temporary;
    ScratchBuffers &buffers;
    // At most one search, a 10k-transition prefix array and one pool are
    // retained per worker. Larger and reentrant calls own temporary storage.
    explicit ScratchLease(int64_t transitions)
        : buffers((!worker_buffers.in_use && transitions <= 10000) ? worker_buffers : temporary) {
        buffers.in_use = true;
        if (&buffers == &temporary) arena_count(6);
    }
    ScratchLease(const ScratchLease &) = delete;
    ScratchLease &operator=(const ScratchLease &) = delete;
    ~ScratchLease() { buffers.in_use = false; }
};
