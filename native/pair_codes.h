/* MIT, ACA contributors. Checked pair expansion for AC18 and AC19. */
#ifndef ACA_PAIR_CODES_H
#define ACA_PAIR_CODES_H
#include "phrase.h"
#include <stdlib.h>

typedef struct { uint8_t bytes[4],size; } Unit;

/* Ordinary pairs use both of the next bytes. A single followed by a lead
   consumes only one. A lead followed by any byte forms a two-byte code,
   except for 255 which always takes two more bytes. */
#if (defined(__SSE2__) || defined(_M_X64) || (defined(_M_IX86_FP) && _M_IX86_FP>=2)) && !defined(ACA_PORTABLE_MASK)
#include <emmintrin.h>
static inline unsigned high_codes(const uint8_t *p, unsigned cutoff) {
    __m128i v=_mm_loadl_epi64((const __m128i*)p);
    __m128i h=_mm_max_epu8(v,_mm_set1_epi8((char)cutoff));
    return (unsigned)_mm_movemask_epi8(_mm_cmpeq_epi8(v,h));
}
#else
static inline unsigned high_codes(const uint8_t *p, unsigned cutoff) {
    /* Set one bit per leading code byte, with no carry between lanes. */
    uint64_t x=ph_u64(p);
    unsigned bias=(cutoff>=128 ? 256u : 128u)-cutoff;
    uint64_t y=(x&UINT64_C(0x7f7f7f7f7f7f7f7f))+bias*UINT64_C(0x0101010101010101);
    uint64_t mask=(cutoff>=128 ? (x&y) : (x|y))&UINT64_C(0x8080808080808080);
    return (unsigned)((mask*UINT64_C(0x0002040810204081))>>56);
}
#endif

static inline void store_code(uint8_t *dst, uint64_t value, unsigned width) {
#if defined(_WIN32) || (defined(__BYTE_ORDER__) && defined(__ORDER_LITTLE_ENDIAN__) && \
                       __BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__)
    memcpy(dst,&value,width);
#else
    for (unsigned j=0;j<width;++j) dst[j]=(uint8_t)(value>>(8*j));
#endif
}

/* The eighth byte can only be a UTF-8 continuation (>=128). Shorter pairs
   store their length there. A zero entry marks an invalid or absent code. */
static inline uint64_t packed_code(uint64_t bytes, unsigned length) {
    return bytes | (length==8 ? 0 : (uint64_t)length<<56);
}
static inline unsigned code_size(uint64_t value) {
    unsigned size=(unsigned)(value>>56);
    return size<8 ? size : 8;
}
static inline uint64_t lookup_pair(const uint64_t *pairs,const uint8_t *p) {
    return pairs[p[0]+((unsigned)p[1]<<8)];
}

static uint64_t *build_pairs(const Unit *table, unsigned count, unsigned single,
                             unsigned triple) {
    uint64_t *pairs=(uint64_t*)calloc(count>triple ? 131072 : 65536,sizeof(uint64_t));
    if (!pairs) return NULL;
    unsigned limit=count<single ? count : single;
    unsigned last=count<triple ? count : triple;
    for (unsigned b=0;b<limit;++b) {
        uint64_t tail=ph_u32(table[b].bytes);
        unsigned nb=table[b].size;
        uint64_t *row=pairs+(b<<8);
        for (unsigned a=0;a<limit;++a) {
            uint64_t head=ph_u32(table[a].bytes);
            unsigned na=table[a].size;
            row[a]=packed_code(head|(tail<<(8*na)),na+nb);
        }
    }
    for (unsigned a=0;a<limit;++a) {
        uint64_t v=packed_code(ph_u32(table[a].bytes),table[a].size);
        for (unsigned b=single;b<256;++b) pairs[a+(b<<8)]=v;
    }
    for (unsigned i=single;i<last;++i) {
        unsigned a=single+(i-single)/256,b=(i-single)&255u;
        pairs[a+(b<<8)]=packed_code(ph_u32(table[i].bytes),table[i].size);
    }
    for (unsigned i=triple;i<count;++i)
        pairs[65536+i-triple]=packed_code(ph_u32(table[i].bytes),table[i].size);
    return pairs;
}

/* The four positions depend only on which of the next eight codes are
   leads. This makes the four pair-table lookups independent. */
static void build_steps(uint32_t *steps,int paired) {
    for (unsigned mask=0;mask<256;++mask) {
        unsigned pos=0;
        uint32_t offsets=0;
        for (unsigned j=0;j<4;++j) {
            unsigned extra=(mask>>pos)&1u;
            if (paired) extra|=1u^((mask>>(pos+1))&1u);
            pos+=1+extra;
            offsets|=(uint32_t)pos<<(8*j);
        }
        steps[mask]=offsets;
    }
}

static inline int take_four(const uint64_t *pairs, const uint32_t *steps,
                            const uint8_t **src,uint8_t *dst,size_t *at,unsigned cutoff) {
    const uint8_t *p=*src;
    uint32_t m=steps[high_codes(p,cutoff)];
    uint64_t a=lookup_pair(pairs,p);
    uint64_t b=lookup_pair(pairs,p+(m&255));
    uint64_t c=lookup_pair(pairs,p+((m>>8)&255));
    uint64_t d=lookup_pair(pairs,p+((m>>16)&255));
    unsigned na=code_size(a),nb=code_size(b),nc=code_size(c),nd=code_size(d);
    if (na*nb*nc*nd==0) return 0;
    store_code(dst+*at,a,8); *at+=na;
    store_code(dst+*at,b,8); *at+=nb;
    store_code(dst+*at,c,8); *at+=nc;
    store_code(dst+*at,d,8); *at+=nd;
    *src=p+(m>>24);
    return 1;
}
#endif
