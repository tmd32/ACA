/* MIT, ACA contributors. Common validation and stack operations for AC18 and AC24. */
#ifndef ACA_PHRASE_READER_H
#define ACA_PHRASE_READER_H
#include "phrase.h"

/* A packed 32-bit lookup holds a 9-bit symbol, 11-bit rank and 12-bit
   frequency. Frequency zero denotes a wholly unused row. */
static int fill_table(uint32_t *dst, const uint8_t *p, unsigned rows,
                      unsigned width, unsigned bits) {
    unsigned scale=1u<<bits;
    for (unsigned i=0;i<rows;++i,dst+=scale) {
        unsigned at=0;
        for (unsigned symbol=0;symbol<width;++symbol,p+=2) {
            unsigned freq=p[0]+((unsigned)p[1]<<8);
            if (freq>scale-at) return 0;
            for (unsigned r=0;r<freq;++r)
                dst[at++]=(freq<<20) | (r<<9) | symbol;
        }
        if (at && at!=scale) return 0;
    }
    return 1;
}

typedef struct {
    uint64_t state;
#ifdef PH_CACHE_SLOTS
    uint32_t slot;
#endif
    const uint8_t *start,*end;
} Lane;

static inline unsigned pull(Lane *lane, const uint32_t *table, unsigned bits) {
    uint64_t x=lane->state;
#ifdef PH_CACHE_SLOTS
    uint32_t entry=table[lane->slot];
#else
    uint32_t entry=table[(uint32_t)x & ((1u<<bits)-1u)];
#endif
    unsigned freq=entry>>20;
    x=freq*(x>>bits)+((entry>>9)&2047u);
    /* Each stack follows at least 40 header bytes inside the same object.
       A speculative read of the preceding word is safe even on empty stacks.
       Reject consumption there. A missing row is never a literal zero. */
    unsigned need=x<PH_STATE;
    uint64_t word=ph_u32(lane->end-4);
    lane->end-=4u*need;
    if (!freq || lane->end<lane->start) return 512;
    lane->state=(x<<(need*32)) | (word & (UINT64_C(0)-need));
#ifdef PH_CACHE_SLOTS
    lane->slot=(uint32_t)lane->state & ((1u<<bits)-1u);
#endif
    return entry&511u;
}

static inline int read_lanes(Lane *lane, const uint8_t *p, size_t len,
                             size_t n, uint32_t *remaining) {
    if (len<40) return 0;
    uint32_t limit=ph_u32(p+12);
    /* A match of at least two bytes has at most 32 remainder bits.
       Bound the byte rounding even on a 32-bit size_t. */
    if (limit>16u*n) return 0;
    size_t raw_size=((size_t)limit+7)/8;
    if (raw_size>len-40) return 0;
    const uint8_t *raw=p+16,*states=raw+raw_size,*stack=states+24;
    if ((limit&7) && (raw[raw_size-1]>>(limit&7))) return 0;
    len-=40+raw_size;
    for (unsigned j=0;j<3;++j) {
        uint32_t count=ph_u32(p+4*j);
        if (count>len/4) return 0;
        lane[j].state=ph_u64(states+8*j);
        if (lane[j].state<PH_STATE) return 0;
        lane[j].start=stack;
        stack+=4*count;
        lane[j].end=stack;
        len-=4*count;
    }
    if (len) return 0;
    *remaining=limit;
    return 1;
}

static inline int finish_lanes(const Lane *lane, unsigned used, unsigned limit) {
    for (unsigned j=0;j<3;++j)
        if (lane[j].end!=lane[j].start || lane[j].state!=PH_STATE) return 0;
    return used==limit;
}
#endif
