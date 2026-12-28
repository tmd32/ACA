/* MIT, ACA contributors. AC24 adds translated byte copies and a recent
   alphabet to the three bounded AC18 stacks. No external table is needed. */
#ifndef ACA_SHIFTS_H
#define ACA_SHIFTS_H
#include "phrase.h"

#define SH_BITS 11u
#define SH_SLOTS 64u
#define SH_BLOCK 32u
#define SH_DIST (2u * PH_DISTANCES)
#define SH_DELTA 4u
#define SH_EVENTS (256u * PH_EVENTS)
#define SH_MAX_ROWS (8u * PH_LENGTHS)
#define SH_MAX_EXTRA (SH_MAX_ROWS * SH_DIST + SH_DELTA * 256u)
#define SH_MAX_CELLS (SH_EVENTS + SH_MAX_EXTRA)
#define SH_ORDER_BYTES ((1u + 256u) * SH_SLOTS)

static inline unsigned sh_rows(int history) {
    return PH_LENGTHS * (history ? 8u : 2u);
}

static inline unsigned sh_distance_cells(int history) {
    return sh_rows(history) * SH_DIST;
}

static inline unsigned sh_cells(int history) {
    return SH_EVENTS + sh_distance_cells(history) + SH_DELTA * 256u;
}

static inline unsigned sh_model_size(int history) {
    return 65536u + 2u * sh_cells(history) + SH_ORDER_BYTES;
}

/* The optional history has four buckets for the previous copy distance.
   A literal preserves that distance but changes the low bit of the row. */
static inline unsigned sh_row(int history, unsigned group,
                              unsigned previous, unsigned after_copy) {
    unsigned c = (previous > 16) + (previous > 256) + (previous > 4096);
    return (history ? 8u * group + 2u * c : 2u * group) + after_copy;
}

static inline unsigned sh_class(unsigned off) {
    return (off > 0) + (off > 8) + (off > 14);
}

static inline unsigned sh_popcount(uint64_t v) {
    v -= (v >> 1) & UINT64_C(0x5555555555555555);
    v = (v & UINT64_C(0x3333333333333333)) + ((v >> 2) & UINT64_C(0x3333333333333333));
    v = (v + (v >> 4)) & UINT64_C(0x0f0f0f0f0f0f0f0f);
    return (unsigned)((v * UINT64_C(0x0101010101010101)) >> 56);
}
#endif
