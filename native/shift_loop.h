/* MIT, ACA contributors. Instantiate the same checked loop for the
   scalar path and the optional vector selectors and copy steps. */
SH_READER(uint8_t *dst, size_t n, int history, const uint8_t *map,
          const uint8_t *p, size_t len, const uint32_t *events, const Recent *cache) {
    const uint32_t *offsets=events+(256u<<SH_BITS);
    const uint32_t *deltas=offsets+(sh_rows(history)<<SH_BITS);
    Lane lane[3];
    uint32_t limit;
    if (!read_lanes(lane,p,len,n,&limit)) return 0;
    const uint8_t *raw=p+16;
    unsigned used=0,key=0,turn=0,distance=0,after_copy=0;
    size_t at=0,mark=0;
    uint64_t prior=0,now=0;
    while (at<n) {
        unsigned r=map[key];
        unsigned symbol=pull(&lane[turn],events+(r<<SH_BITS),SH_BITS);
        turn^=1;
        if (symbol<256) {
            /* mark follows the previous literal. Copies do not consult the
               rank set, so wait until a literal actually needs it. Only the
               previous full interval and the current prefix can contribute.
               A literal exactly at an interval end also requires rotation. */
            size_t boundary=at&~(size_t)(SH_BLOCK-1);
            if (boundary>=mark) {
                if (boundary-mark>=SH_BLOCK) { now=0; mark=boundary-SH_BLOCK; }
                for (;mark<boundary;mark++) now|=cache->slots[dst[mark]];
                prior=now; now=0;
            }
            for (;mark<at;mark++) now|=cache->slots[dst[mark]];
            unsigned v=SH_LITERAL(cache,r,prior|now,symbol);
            dst[at++]=(uint8_t)v;
            now|=cache->slots[v]; mark=at;
            key=((key&255u)<<8)|v;
            after_copy=0;
            continue;
        }
        if (symbol>=PH_EVENTS) return 0;
        unsigned g=symbol-256;
        unsigned row=sh_row(history,g,distance,after_copy);
        unsigned d=pull(&lane[2],offsets+(row<<SH_BITS),SH_BITS);
        if (d>=SH_DIST) return 0;
        unsigned shift=0;
        if (d>=PH_DISTANCES) {
            d-=PH_DISTANCES;
            shift=pull(&lane[2],deltas+(sh_class(d)<<SH_BITS),SH_BITS);
            if (!shift || shift>=256) return 0;
        }
        unsigned lb=g>>2,db=d ? d-1 : 0;
        if (lb+db>limit-used) return 0;
        /* The states follow the remainder bytes. A fixed eight-byte
           read cannot run off this object even on the final token. */
        uint32_t low=(uint32_t)(ph_u64(raw+(used>>3))>>(used&7));
        used+=lb+db;
        unsigned length=ph_length(g)+(low&((1u<<lb)-1u));
        if (d) {
            if (length==2) return 0;
            distance=(1u<<db)|((low>>lb)&((1u<<db)-1u));
        }
        if (!distance || distance>at || length>PH_MAX_MATCH || length>n-at) return 0;
        size_t i=at;
        size_t stop=at+length;
#ifdef SH_LANES
        /* A distance of eight permits an overlapping copy in 8-byte
           steps. Even the final load and store stay inside the group. */
        if (distance>=8) {
            const __m128i inc=_mm_set1_epi8((char)shift);
            for (;i+8<=stop;i+=8) {
                __m128i v=_mm_loadl_epi64((const __m128i*)(dst+i-distance));
                v=_mm_add_epi8(v,inc);
                _mm_storel_epi64((__m128i*)(dst+i),v);
            }
        }
#endif
        for (;i<stop;i++) dst[i]=(uint8_t)(dst[i-distance]+shift);
        at=stop;
        key=((unsigned)dst[at-2]<<8)|dst[at-1];
        after_copy=1;
    }
    return finish_lanes(lane,used,limit);
}
#undef SH_READER
#undef SH_LITERAL
#undef SH_LANES
