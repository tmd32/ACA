/* MIT, ACA contributors. Instantiated once for each interleaved AC18
   event stack. The two paths share the same model, limits and history. */
{
    unsigned symbol=pull(&lane[PH_LANE],events+((unsigned)map[key]<<bits),bits);
    if (symbol<256) {
        dst[at++]=(uint8_t)symbol;
        key=((key&255u)<<8) | symbol;
    } else {
        if (symbol>=PH_EVENTS) return 0;
        unsigned group=symbol-256;
        unsigned d=pull(&lane[2],offsets+(group<<PH_OFFSET_BITS),PH_OFFSET_BITS);
        if (d>=PH_DISTANCES) return 0;
        unsigned lb=group>>2, db=d ? d-1 : 0;
        if (lb+db>limit-used) return 0;
        /* Three 64-bit states directly follow this bitstream, so a final
           unaligned read can span its boundary without consuming extra bits. */
        uint32_t low=(uint32_t)(ph_u64(raw+(used>>3))>>(used&7));
        used+=lb+db;
        unsigned length=ph_length(group)+(low&((1u<<lb)-1u));
        if (d) {
            if (length==2) return 0;
            distance=(1u<<db) | ((low>>lb)&((1u<<db)-1u));
        }
        if (!distance || distance>at || length>PH_MAX_MATCH || length>n-at)
            return 0;
        uint8_t *out=dst+at;
        const uint8_t *from=out-distance;
        /* Read the next context from the source before a non-overlapping
           copy. For overlapping copies the tail may not have existed yet. */
        if (length<=16 && distance>=16 && n-at>=16) {
            memcpy(&tail,from+length-2,2);
            memcpy(out,from,16);
        } else if (length<=32 && distance>=32 && n-at>=32) {
            memcpy(&tail,from+length-2,2);
            memcpy(out,from,32);
        } else if (distance>=length) {
            memcpy(&tail,from+length-2,2);
            memcpy(out,from,length);
        } else {
            for (unsigned j=0;j<length;++j) out[j]=from[j];
            memcpy(&tail,out+length-2,2);
        }
        at+=length;
        const uint8_t *history=(const uint8_t*)&tail;
        key=((unsigned)history[0]<<8) | history[1];
    }
}
#undef PH_LANE
