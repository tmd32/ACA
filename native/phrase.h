/* MIT, ACA contributors. AC18 bounded word-stream coding. */
#ifndef ACA_PHRASE_H
#define ACA_PHRASE_H
#include <stdint.h>
#include <stddef.h>
#include "word_pipe.h"
#include <string.h>

#define PH_MAX_BYTES (64u << 20)
#define PH_MAX_MATCH 512u
#define PH_LENGTHS 29u
#define PH_EVENTS (256u + PH_LENGTHS)
#define PH_DISTANCES 27u
#define PH_OFFSET_BITS 10u
#define PH_CELLS (256u * PH_EVENTS + PH_LENGTHS * PH_DISTANCES)
#define PH_TABLE_BYTES (65536u + 2u * PH_CELLS)
#define PH_STATE (UINT64_C(1) << 32)

/* Keep serialized words unaligned and little-endian on every platform. */
#if defined(_WIN32) || (defined(__BYTE_ORDER__) && defined(__ORDER_LITTLE_ENDIAN__) && \
                       __BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__)
static inline uint32_t ph_u32(const uint8_t *p) {
    uint32_t x;
    memcpy(&x,p,sizeof(x));
    return x;
}
static inline uint64_t ph_u64(const uint8_t *p) {
    uint64_t x;
    memcpy(&x,p,sizeof(x));
    return x;
}
#else
static inline uint32_t ph_u32(const uint8_t *p) {
    return (uint32_t)p[0] | (uint32_t)p[1]<<8 |
           (uint32_t)p[2]<<16 | (uint32_t)p[3]<<24;
}
static inline uint64_t ph_u64(const uint8_t *p) {
    return ph_u32(p) | (uint64_t)ph_u32(p+4)<<32;
}
#endif

static inline unsigned ph_length(unsigned group) {
    return ((4u + (group & 3u)) << (group >> 2)) - 2u;
}

#ifdef ACA_FRAME_CODECS
int aca_phrase_frame(uint8_t *, size_t, const uint8_t *, size_t, WordPipe *);
#endif
#endif
