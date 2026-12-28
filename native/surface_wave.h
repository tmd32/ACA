/* MIT, ACA contributors. AC20 reconstruction on x86 with AVX2.
   Included after the scalar predictor and only for vector-enabled builds. */
#ifndef ACA_SURFACE_WAVE_H
#define ACA_SURFACE_WAVE_H
#define WAVE_INLINE ACA_VECTOR_INLINE("avx2")

/* A row r in this wave advances along column x + 3*(7-r).
   Along diagonals the nearest dependency is one column in the past. */
WAVE_INLINE __m128i upper8(__m128i x, unsigned top) {
    return _mm_insert_epi16(_mm_slli_si128(x,2),(int)top,0);
}
WAVE_INLINE __m128i gather8(const Sample *s, unsigned d) {
    return _mm_setr_epi16(s[0],s[d],s[d*2],s[d*3],s[d*4],s[d*5],s[d*6],s[d*7]);
}
WAVE_INLINE __m256i times8(__m128i a,__m128i b,__m256i pair) {
    __m128i lo=_mm_unpacklo_epi16(a,b),hi=_mm_unpackhi_epi16(a,b);
    return _mm256_madd_epi16(_mm256_set_m128i(hi,lo),pair);
}
WAVE_INLINE __m256i weights8(int a,int b) {
    return _mm256_set1_epi32((int)(((unsigned)b<<16)|((unsigned)a&65535u)));
}
WAVE_INLINE void transpose8(__m128i *q) {
    __m128i a=_mm_unpacklo_epi16(q[0],q[1]),b=_mm_unpackhi_epi16(q[0],q[1]);
    __m128i c=_mm_unpacklo_epi16(q[2],q[3]),d=_mm_unpackhi_epi16(q[2],q[3]);
    __m128i e=_mm_unpacklo_epi16(q[4],q[5]),f=_mm_unpackhi_epi16(q[4],q[5]);
    __m128i g=_mm_unpacklo_epi16(q[6],q[7]),h=_mm_unpackhi_epi16(q[6],q[7]);
    __m128i y0=_mm_unpacklo_epi32(a,c),y1=_mm_unpackhi_epi32(a,c);
    __m128i y2=_mm_unpacklo_epi32(b,d),y3=_mm_unpackhi_epi32(b,d);
    __m128i y4=_mm_unpacklo_epi32(e,g),y5=_mm_unpackhi_epi32(e,g);
    __m128i y6=_mm_unpacklo_epi32(f,h),y7=_mm_unpackhi_epi32(f,h);
    q[0]=_mm_unpacklo_epi64(y0,y4); q[1]=_mm_unpackhi_epi64(y0,y4);
    q[2]=_mm_unpacklo_epi64(y1,y5); q[3]=_mm_unpackhi_epi64(y1,y5);
    q[4]=_mm_unpacklo_epi64(y2,y6); q[5]=_mm_unpackhi_epi64(y2,y6);
    q[6]=_mm_unpacklo_epi64(y3,y7); q[7]=_mm_unpackhi_epi64(y3,y7);
}
/* Prefixes and tails use the scalar edge rules. At the start of each
   interior iteration lane 0 is 21 columns ahead of lane 7. The row above
   is three columns ahead. Thus taps from that row in columns -2..+2 are
   available from one to five previous steps. The row two up uses the
   preceding five to seven steps. Lane zero gets the completed row above
   the stripe directly from memory. Only complete eight-row stripes enter. */
ACA_VECTOR_FN("avx2") unsigned diagonal8(Sample *z,unsigned n,unsigned pos,const Plane *m) {
    unsigned w=m->w;
    if (w<64) return pos;
    unsigned d=w-3;
    const int *c=m->c;
    __m256i f0=weights8(c[0],c[7]),f1=weights8(c[4],c[2]);
    __m256i f2=weights8(c[1],c[3]),f3=weights8(c[6],c[9]);
    __m256i f4=weights8(c[5],c[8]);
    for (;pos+8*w<=n;pos+=8*w) {
        for (unsigned j=0;j<8;j++) {
            for (unsigned k=0;k<28-3*j;k++) one(z,pos+j*w,k,m);
        }
        Sample *s=z+pos+28;
        unsigned x=7;
        __m128i y1=gather8(s-1,d), y2=gather8(s-2,d);
        __m128i a1=upper8(y1,*(s-w+2)),a2=upper8(y2,*(s-w+1));
        __m128i a3=upper8(gather8(s-3,d),*(s-w));
        __m128i a4=upper8(gather8(s-4,d),*(s-w-1));
        __m128i a5=upper8(gather8(s-5,d),*(s-w-2));
        __m128i b6=upper8(upper8(gather8(s-6,d),*(s-w-3)),*(s-2*w));
        __m128i b7=upper8(upper8(gather8(s-7,d),*(s-w-4)),*(s-2*w-1));
        for (;x+8<=w-23;x+=8) {
            /* The first row stops before the last two boundary samples.
               The transpose changes eight contiguous loads to diagonal lanes. */
            __m128i r[8];
            for (unsigned j=0;j<8;j++) r[j]=_mm_loadu_si128((const __m128i*)(s+d*j));
            transpose8(r);
            for (unsigned j=0;j<8;j++) {
                __m128i b5=upper8(a5,*(s-2*w+1));
                __m256i e=times8(b6,b7,f4),g=times8(a5,b5,f3);
                __m256i h=times8(a3,a4,f2),i=times8(y2,a2,f1);
                __m256i total=_mm256_add_epi32(_mm256_add_epi32(e,g),_mm256_add_epi32(h,i));
                total=_mm256_add_epi32(total,_mm256_set1_epi32(32));
                __m256i p=_mm256_add_epi32(total,times8(y1,a1,f0));
                __m128i sign=_mm_srai_epi16(_mm_slli_epi16(r[j],15),15);
                __m128i unz=_mm_xor_si128(_mm_srli_epi16(r[j],1),sign);
                /* Bit five of the predictor controls the residual sign.
                   Keep the sign operand nonzero, including for a zero prediction.
                   The final modulo reduction precedes the narrowing operation. */
                __m256i orient=_mm256_or_si256(_mm256_slli_epi32(p,26),_mm256_set1_epi32(1));
                __m256i diff=_mm256_sign_epi32(_mm256_cvtepi16_epi32(unz),orient);
                __m256i value=_mm256_add_epi32(_mm256_srli_epi32(p,6),diff);
                value=_mm256_and_si256(value,_mm256_set1_epi32(65535));
                r[j]=_mm_packus_epi32(_mm256_castsi256_si128(value),_mm256_extracti128_si256(value,1));
                y2=y1; y1=r[j]; b7=b6; b6=b5;
                a5=a4; a4=a3; a3=a2; a2=a1; a1=upper8(y1,*(s-w+3));
                ++s;
            }
            transpose8(r);
            for (unsigned j=0;j<8;j++) _mm_storeu_si128((__m128i*)(s-8+d*j),r[j]);
        }
        for (unsigned j=0;j<8;j++) {
            for (unsigned k=x+21-3*j;k<w;k++) one(z,pos+j*w,k,m);
        }
    }
    return pos;
}
#undef WAVE_INLINE
#endif
