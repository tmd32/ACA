/* AC20. Reversible prediction and four interleaved 16-bit-renormalized
   rANS states. Model fitting and the outer frame live in aca/surfaces.py.
   All state belongs to one call, including while the GIL is released. */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <stdint.h>
#include <limits.h>
#include "x86.h"
#include <stdlib.h>
#include <string.h>
#if defined(_MSC_VER)
#include <intrin.h>
#define INLINE static __forceinline
#elif defined(__GNUC__)
#define INLINE static inline __attribute__((always_inline))
#else
#define INLINE static inline
#endif

#if !defined(ACA_NO_SIMD) && (defined(__SSE2__) || defined(_M_X64))
#define AC20_SSE2
#include <emmintrin.h>
#endif

#define MAX_BYTES (64u << 20)
#define MAX_WIDTH 4096u
#define BE 1u
#define OFFSET 2u
#define CENTER 4u
#define CTX 20u
#define SYM 137u
#define B 12
#define SUM (1u << B)
#define BATCH 8u
#define LANES 4u
#define NORM 65536u
#define TOTAL (CTX * SYM)
#define MSIZE (2 * TOTAL)
#define HEAD (LANES * 4 + 4)

#if defined(__GNUC__)
typedef uint16_t Sample __attribute__((__may_alias__));
#else
typedef uint16_t Sample;
#endif

typedef struct {
    unsigned w, flags;
    int c[10];
} Plane;

INLINE unsigned lg(unsigned x) {
#ifdef _MSC_VER
    unsigned long i;
    _BitScanReverse(&i, x | 1u);
    return (unsigned)i;
#elif defined(__GNUC__) && UINT_MAX == 4294967295u
    return 31u - (unsigned)__builtin_clz(x | 1u);
#else
    unsigned n=0;
    while (x>1) { ++n; x>>=1; }
    return n;
#endif
}

INLINE uint16_t load16(const uint8_t *p) {
    return (uint16_t)(p[0]+(p[1]<<8));
}
INLINE uint32_t load32(const uint8_t *p) {
    return load16(p)+((uint32_t)load16(p+2)<<16);
}
INLINE void put16(uint8_t *p, unsigned x) {
    p[0]=(uint8_t)x; p[1]=(uint8_t)(x>>8);
}
INLINE void put32(uint8_t *p, unsigned x) {
    put16(p,x); put16(p+2,x>>16);
}
INLINE int signed16(unsigned x) {
#ifdef AC20_SSE2
    return (int16_t)(uint16_t)x;
#else
    return (int)((x & 65535u)^32768u)-32768;
#endif
}
INLINE unsigned zig(int x) {
    unsigned d=(unsigned)x & 65535u;
    return ((d<<1)^(0u-(d>>15))) & 65535u;
}
INLINE int unzig(unsigned q) {
    return (int)(q>>1)^-(int)(q&1u);
}

/* Left, above, above right, above left, left two, above two, then
   four more taps in the two earlier rows. The coefficient sum is 64.
   Shifting the unsigned sum and reducing modulo 2^16 implements
   floor division even for negative inputs, without signed shifts. */
INLINE int estimate(const Sample *p, const Plane *m) {
    const int *c=m->c;
    const Sample *t=p-m->w, *v=t-m->w;
    return 32+c[0]*signed16(p[-1])+c[1]*signed16(t[0])
             +c[2]*signed16(t[1])+c[3]*signed16(t[-1])
             +c[4]*signed16(p[-2])+c[5]*signed16(v[0])
             +c[6]*signed16(t[-2])+c[7]*signed16(t[2])
             +c[8]*signed16(v[-1])+c[9]*signed16(v[1]);
}

static void predict(const Sample *a, Sample *q, unsigned n, const Plane *m) {
    unsigned w=m->w, stop=2*w<n ? 2*w : n;
    int left=0;
    for (unsigned i=0;i<stop;i++) {
        q[i]=(uint16_t)zig(a[i]-left);
        left=a[i];
    }
    for (unsigned i=stop;i<n;i+=w) {
        unsigned count=w<n-i ? w : n-i;
        for (unsigned x=0;x<count;x++) {
            unsigned j=i+x;
            int d;
            if (x<2 || x+2>=w) {
                d=(int)a[j]-a[j-w];
            } else {
                unsigned p=(unsigned)estimate(a+j,m);
                d=(int)a[j]-(int)(p>>6);
                /* Give the nearer adjacent integer the cheaper sign. */
                if (p&32u) d=-d;
            }
            q[j]=(uint16_t)zig(d);
        }
    }
}

INLINE uint16_t finish(unsigned p, unsigned code) {
    int d=unzig(code);
    return (uint16_t)((p>>6)+((p&32u) ? -d : d));
}
INLINE void one(Sample *z, unsigned base, unsigned x, const Plane *m) {
    unsigned i=base+x, w=m->w;
    if (x<2 || x+2>=w)
        z[i]=(uint16_t)(z[i-w]+unzig(z[i]));
    else
        z[i]=finish((unsigned)estimate(z+i,m),z[i]);
}

#ifdef AC20_SSE2
/* Four columns per call. Only the left two taps remain serial. */
INLINE __m128i pair(int a, int b) {
    return _mm_set1_epi32((int)(((unsigned)b<<16)|((unsigned)a&65535u)));
}
INLINE __m128i dot2(const Sample *a, const Sample *b, __m128i p) {
    __m128i x=_mm_loadl_epi64((const __m128i*)a);
    __m128i y=_mm_loadl_epi64((const __m128i*)b);
    return _mm_madd_epi16(_mm_unpacklo_epi16(x,y),p);
}
INLINE void rows(const Sample *s, unsigned w, int *out,
                 __m128i p0, __m128i p1, __m128i p2, __m128i p3) {
    const Sample *t=s-w, *v=t-w;
    __m128i a=dot2(t-2,t-1,p0);
    __m128i b=dot2(t,t+1,p1);
    __m128i c=dot2(t+2,v-1,p2);
    __m128i d=dot2(v,v+1,p3);
    __m128i p=_mm_add_epi32(_mm_add_epi32(a,b),_mm_add_epi32(c,d));
    _mm_storeu_si128((__m128i*)out,_mm_add_epi32(p,_mm_set1_epi32(32)));
}
INLINE void step(Sample *s, int top, int a, int b, int *l, int *ll) {
    unsigned p=(unsigned)(top+a*(*l)+b*(*ll));
    *ll=*l;
    *s=finish(p,*s);
    *l=signed16(*s);
}

static unsigned sweep(Sample *z, unsigned n, unsigned pos, const Plane *m) {
    unsigned w=m->w;
    const int *c=m->c;
    __m128i p0=pair(c[6],c[3]),p1=pair(c[1],c[2]);
    __m128i p2=pair(c[7],c[8]),p3=pair(c[5],c[9]);
    /* A lead of six columns keeps every four-wide read in the second
       row behind the rightmost reconstructed sample in the first. */
    for (;pos+2*w<=n;pos+=2*w) {
        for (unsigned j=0;j<8;j++) one(z,pos,j,m);
        for (unsigned j=0;j<2;j++) one(z,pos+w,j,m);
        Sample *u=z+pos+6, *v=z+pos+w;
        int ua=signed16(u[0]),va=signed16(v[0]);
        int ul=signed16(u[1]),vl=signed16(v[1]);
        unsigned x=2;
        for (;x+4<=w-8;x+=4) {
            int t[4],b[4];
            rows(u+x,w,t,p0,p1,p2,p3);
            rows(v+x,w,b,p0,p1,p2,p3);
            step(u+x+0,t[0],c[0],c[4],&ul,&ua);
            step(v+x+0,b[0],c[0],c[4],&vl,&va);
            step(u+x+1,t[1],c[0],c[4],&ul,&ua);
            step(v+x+1,b[1],c[0],c[4],&vl,&va);
            step(u+x+2,t[2],c[0],c[4],&ul,&ua);
            step(v+x+2,b[2],c[0],c[4],&vl,&va);
            step(u+x+3,t[3],c[0],c[4],&ul,&ua);
            step(v+x+3,b[3],c[0],c[4],&vl,&va);
        }
        for (unsigned j=x+6;j<w;j++) one(z,pos,j,m);
        for (unsigned j=x;j<w;j++) one(z,pos+w,j,m);
    }
    return pos;
}
#endif

#if defined(AC20_SSE2) && defined(ACA_X86) && !defined(ACA_NO_WAVE)
#define AC20_WAVE
#include "surface_wave.h"
#endif

static void inverse(Sample *z, unsigned n, const Plane *m) {
    unsigned w=m->w, pos=2*w<n ? 2*w : n;
    uint16_t left=0;
    for (unsigned i=0;i<pos;i++)
        left=z[i]=(uint16_t)(left+unzig(z[i]));
#ifdef AC20_SSE2
#ifdef AC20_WAVE
    if (w>=64 && n-pos>=8*w && aca_avx2(0)) pos=diagonal8(z,n,pos,m);
#endif
    pos=sweep(z,n,pos,m);
#endif
    for (;pos<n;pos+=w) {
        unsigned count=w<n-pos ? w : n-pos;
        for (unsigned x=0;x<count;x++) one(z,pos,x,m);
    }
}

/* One context per batch of eight samples. Each sum is at most
   8*65535, so the index is in [0,19], including malformed inputs. */
typedef struct {
    unsigned prev, last, pos;
    unsigned top[(MAX_WIDTH+BATCH/2)/BATCH];
    unsigned above[(MAX_WIDTH+BATCH/2)/BATCH];
} History;
INLINE unsigned context(unsigned prev, unsigned top, unsigned last, unsigned above) {
    return lg(1u+top+((prev+last)>>2)+(above>>1));
}
INLINE void advance(History *h, unsigned sum, unsigned cols) {
    unsigned q=h->pos;
    h->last=h->above[q]=h->top[q];
    h->prev=h->top[q]=sum;
    h->pos=(q+1==cols) ? 0 : q+1;
}
INLINE unsigned symbol(unsigned v) {
    return v<128 ? v : 121+lg(v);
}
typedef struct { unsigned start, freq; } Code;

static void normalize(unsigned *counts, Code *table, uint8_t *model){
    for(unsigned c=0;c<CTX;c++){
        unsigned *hist=counts+c*SYM;
        unsigned n=0;
        for(unsigned i=0;i<SYM;i++)n+=hist[i];
        unsigned mass=SUM,total=n,threshold=0;
        /* Single slots go to the least common symbols. Share remaining
           slots proportionally with carried rounding error. */
        for(unsigned t=0;t<SYM;t++){
            unsigned edge=total/mass;
            if(edge<=threshold)break;
            unsigned used=0;
            for(unsigned i=0;i<SYM;i++){
                if(hist[i]>threshold && hist[i]<=edge){
                    used++;
                    total-=hist[i];
                }
            }
            threshold=edge;
            mass-=used;
            if(!used)break;
        }
        unsigned base=0,rem=total>>1;
        for(unsigned i=0;i<SYM;i++){
            unsigned f=0;
            if(hist[i]>threshold){
                uint64_t top=(uint64_t)hist[i]*mass+rem;
                f=(unsigned)(top/total);
                rem=(unsigned)(top%total);
            }else if(hist[i])f=1;
            unsigned j=c*SYM+i;
            table[j].start=base;
            table[j].freq=f;
            base+=f;
            put16(model+2*j,f);
        }
    }
}

static Py_ssize_t emit(uint8_t *out, const Sample *q, unsigned n, unsigned w) {
    unsigned cols=(w+BATCH/2)/BATCH;
    unsigned blocks=(n+BATCH-1)/BATCH;
    uint8_t *rows=(uint8_t*)malloc(blocks);
    unsigned *counts=(unsigned*)calloc(TOTAL,sizeof(unsigned));
    Code *table=(Code*)malloc(TOTAL*sizeof(Code));
    Py_ssize_t result=-1;
    History h={0};
    if (!rows || !counts || !table) goto done;
    uint8_t *body=out+MSIZE, *extra=body+HEAD;
    uint32_t bits=0;
    unsigned used=0;
    for (unsigned j=0;j<blocks;j++) {
        unsigned c=context(h.prev,h.top[h.pos],h.last,h.above[h.pos]), sum=0;
        rows[j]=(uint8_t)c;
        unsigned stop=(j+1)*BATCH;
        if (stop>n) stop=n;
        for (unsigned i=j*BATCH;i<stop;i++) {
            unsigned v=q[i], s=symbol(v);
            sum+=v;
            counts[c*SYM+s]++;
            if (s>=128) {
                unsigned b=s-121;
                bits|=(v-(1u<<b))<<used;
                used+=b;
                while (used>=8) {
                    *extra++=(uint8_t)bits;
                    bits>>=8;
                    used-=8;
                }
            }
        }
        advance(&h,sum,cols);
    }
    if (used) *extra++=(uint8_t)bits;
    normalize(counts,table,out);
    put32(body,(uint32_t)(extra-(body+HEAD)));
    /* The low bits take at most ceil(15*n/8) bytes. Renormalization
       emits at most 2*n bytes, so these regions never overlap. */
    uint32_t states[LANES];
    for (unsigned j=0;j<LANES;j++) states[j]=NORM;
    uint8_t *end=body+HEAD+4*n, *p=end;
    for (unsigned i=n;i-->0;) {
        Code code=table[rows[i/BATCH]*SYM+symbol(q[i])];
        unsigned lane=i%LANES;
        uint32_t x=states[lane];
        if ((x>>(32-B))>=code.freq) {
            p-=2;
            put16(p,x);
            x>>=16;
        }
        states[lane]=(x/code.freq)*SUM+(x%code.freq)+code.start;
    }
    for (unsigned j=0;j<LANES;j++) put32(body+4+4*j,states[j]);
    memmove(extra,p,(size_t)(end-p));
    result=(Py_ssize_t)((extra-out)+(end-p));
done:
    free(rows); free(counts); free(table);
    return result;
}

/* A cell packs the symbol, frequency minus one and the local offset
   in 8, 12 and 12 bits. An unused context decodes to an invalid symbol. */
static int make_table(const uint8_t *data, uint32_t *table) {
    for (unsigned c=0;c<CTX;c++) {
        uint32_t *row=table+c*SUM;
        unsigned start=0;
        for (unsigned j=0;j<SYM;j++) {
            unsigned f=load16(data);
            data+=2;
            if (f>SUM-start) return 0;
            for (unsigned a=0;a<f;a++)
                row[start++]=j+((f-1)<<8)+(a<<20);
        }
        if (!start) memset(row,0xff,SUM*sizeof(uint32_t));
        else if (start!=SUM) return 0;
    }
    return 1;
}
INLINE uint32_t next(uint32_t x, uint32_t cell) {
    unsigned freq=1+((cell>>8)&(SUM-1));
    return (x>>B)*freq+(cell>>20);
}
/* Called only with room for all four possible reloads. */
INLINE void four(const uint32_t *row, uint32_t *states,
                 const uint8_t **cur, unsigned *syms) {
    uint32_t a=states[0],b=states[1],c=states[2],d=states[3];
    uint32_t t=row[a&(SUM-1)],u=row[b&(SUM-1)],v=row[c&(SUM-1)],w=row[d&(SUM-1)];
    const uint8_t *p=*cur;
    a=next(a,t); b=next(b,u); c=next(c,v); d=next(d,w);
    if (a<NORM) { a=(a<<16)+load16(p); p+=2; }
    if (b<NORM) { b=(b<<16)+load16(p); p+=2; }
    if (c<NORM) { c=(c<<16)+load16(p); p+=2; }
    if (d<NORM) { d=(d<<16)+load16(p); p+=2; }
    states[0]=a; states[1]=b; states[2]=c; states[3]=d;
    syms[0]=t&255; syms[1]=u&255; syms[2]=v&255; syms[3]=w&255;
    *cur=p;
}

INLINE int widen(unsigned *word, const uint8_t **cur, const uint8_t *bound,
                 uint32_t *bits, unsigned *used) {
    unsigned s=*word;
    if (s>=SYM) return 0;
    unsigned b=s-121;
    while (*used<b) {
        if (*cur==bound) return 0;
        *bits|=(unsigned)*(*cur)++<<*used;
        *used+=8;
    }
    *word=(1u<<b)+(*bits&((1u<<b)-1));
    *used-=b;
    *bits>>=b;
    return 1;
}

static int read_codes(Sample *z, unsigned n, unsigned w, const uint32_t *table,
                      const uint8_t *src, size_t length) {
    unsigned cols=(w+BATCH/2)/BATCH;
    if (length<HEAD) return 0;
    unsigned low=load32(src);
    if (low>length-HEAD || ((length-HEAD-low)&1)) return 0;
    const uint8_t *extra=src+HEAD, *bound=extra+low, *p=bound, *end=src+length;
    uint32_t states[LANES],bits=0;
    for (unsigned j=0;j<LANES;j++) {
        states[j]=load32(src+4+4*j);
        if (states[j]<NORM) return 0;
    }
    unsigned ring[(MAX_WIDTH+BATCH/2)/BATCH]={0};
    unsigned prior[(MAX_WIDTH+BATCH/2)/BATCH]={0};
    unsigned pos=0,prev=0,last=0;
    unsigned used=0;
    for (unsigned i=0;i<n;i+=BATCH) {
        unsigned upper=ring[pos],before=prior[pos];
        unsigned ctx=context(prev,upper,last,before);
        const uint32_t *row=table+ctx*SUM;
        unsigned syms[BATCH], sum=0;
        unsigned count=BATCH<=n-i ? BATCH : n-i;
        if (count==BATCH && end-p>=16) {
            four(row,states,&p,syms);
            four(row,states,&p,syms+LANES);
            if ((syms[0]|syms[1]|syms[2]|syms[3]|
                 syms[4]|syms[5]|syms[6]|syms[7])>=128) {
                for (unsigned j=0;j<BATCH;j++) {
                    if (syms[j]>=128 && !widen(&syms[j],&extra,bound,&bits,&used)) return 0;
                }
            }
            for (unsigned j=0;j<BATCH;j++) {
                z[i+j]=(uint16_t)syms[j];
                sum+=syms[j];
            }
        } else {
            for (unsigned j=0;j<count;j++) {
                unsigned l=j%LANES;
                uint32_t x=states[l],cell=row[x&(SUM-1)];
                x=next(x,cell);
                if (x<NORM) {
                    if (end-p<2) return 0;
                    x=(x<<16)+load16(p);
                    p+=2;
                }
                states[l]=x;
                unsigned s=cell&255;
                if (s>=128 && !widen(&s,&extra,bound,&bits,&used)) return 0;
                z[i+j]=(uint16_t)s;
                sum+=s;
            }
        }
        last=prior[pos]=upper;
        prev=ring[pos]=sum;
        if (++pos==cols) pos=0;
    }
    for (unsigned j=0;j<LANES;j++)
        if (states[j]!=NORM) return 0;
    return p==end && extra==bound && bits==0;
}

/* The compressed frequency table is checked and unpacked in Python.
   This layer independently bounds every offset used to access the frame. */
#define PARAMS 13
#define HEADER (PARAMS+2)
static int model(const uint8_t *src, Plane *m) {
    m->w=load16(src);
    m->flags=src[2];
    if (m->w<16 || m->w>MAX_WIDTH || m->flags>7) return 0;
    int sum=0;
    for (unsigned j=0;j<10;j++) {
        m->c[j]=(int)(src[3+j]^128u)-128;
        sum+=m->c[j];
    }
    return sum==64;
}

PyObject *aca_encode_surface(PyObject *self, PyObject *args) {
    const uint8_t *src, *params;
    Py_ssize_t size, len;
    if (!PyArg_ParseTuple(args,"y#y#",&src,&size,&params,&len)) return NULL;
    Plane m;
    if (!PyBytes_Check(PyTuple_GetItem(args,0)) || !PyBytes_Check(PyTuple_GetItem(args,1)) ||
        size<4 || size>MAX_BYTES || len!=PARAMS || !model(params,&m))
        return PyErr_Format(PyExc_ValueError,"Invalid AC20 encoding parameters");
    unsigned start=(m.flags&OFFSET)!=0;
    unsigned n=((unsigned)size-start)/2;
    unsigned flip=(m.flags&CENTER) ? 32768u : 0;
    Sample *a=(Sample*)malloc(n*sizeof(uint16_t));
    Sample *q=(Sample*)malloc(n*sizeof(uint16_t));
    uint8_t *out=(uint8_t*)malloc(MSIZE+HEAD+4*n);
    if (!a || !q || !out) {
        free(a); free(q); free(out);
        return PyErr_NoMemory();
    }
    Py_ssize_t length;
    Py_BEGIN_ALLOW_THREADS
    const uint8_t *p=src+start;
    for (unsigned i=0;i<n;i++) {
        const uint8_t *t=p+2*i;
        unsigned v=(m.flags&BE) ? t[1]+(t[0]<<8) : load16(t);
        a[i]=(uint16_t)(v^flip);
    }
    predict(a,q,n,&m);
    length=emit(out,q,n,m.w);
    Py_END_ALLOW_THREADS
    free(a); free(q);
    PyObject *result=length<0 ? PyErr_NoMemory()
        : PyBytes_FromStringAndSize((const char*)out,length);
    free(out);
    return result;
}

PyObject *aca_unsurface(PyObject *self, PyObject *args) {
    const uint8_t *src,*weights;
    Py_ssize_t length,bytes;
    int size;
    if (!PyArg_ParseTuple(args,"y#y#i",&src,&length,&weights,&bytes,&size)) return NULL;
    Plane m;
    if (!PyBytes_Check(PyTuple_GetItem(args,0)) || !PyBytes_Check(PyTuple_GetItem(args,1)) ||
        size<4 || (unsigned)size>MAX_BYTES || bytes!=MSIZE || length<HEADER ||
        !model(src,&m))
        return PyErr_Format(PyExc_ValueError,"Invalid AC20 frame header");
    unsigned start=(m.flags&OFFSET)!=0;
    unsigned n=((unsigned)size-start)/2, tail=((unsigned)size-start)&1;
    unsigned flip=(m.flags&CENTER) ? 32768u : 0;
    unsigned packed=load16(src+PARAMS);
    unsigned at=HEADER+start+tail+packed;
    if (!packed || packed>MSIZE+256 || length<at+HEAD || length>at+HEAD+4*n)
        return PyErr_Format(PyExc_ValueError,"Invalid AC20 frame length");
    PyObject *result=PyBytes_FromStringAndSize(NULL,size);
    if (!result) return NULL;
    uint8_t *out=(uint8_t*)PyBytes_AsString(result);
    /* CPython exposes a new, private byte buffer. Access aligned
       little-endian words there on x86. Keep an independent buffer
       for odd phases, unusual alignment and other architectures. */
    int in_place=0;
#if defined(AC20_SSE2) && (defined(_MSC_VER) || defined(__GNUC__))
    in_place=!start && !((uintptr_t)out&1u);
#endif
    Sample *z=in_place ? (Sample*)out : (Sample*)malloc(n*sizeof(uint16_t));
    uint32_t *table=(uint32_t*)malloc(CTX*SUM*sizeof(uint32_t));
    if (!z || !table) {
        if (!in_place) free(z);
        free(table); Py_DECREF(result);
        return PyErr_NoMemory();
    }
    int ok;
    Py_BEGIN_ALLOW_THREADS
    ok=make_table(weights,table)
       && read_codes(z,n,m.w,table,src+at,(size_t)length-at);
    if (ok) {
        inverse(z,n,&m);
        if (start) out[0]=src[HEADER];
        if (tail) out[size-1]=src[HEADER+start];
        uint8_t *p=out+start;
        if (in_place) {
            if (m.flags&BE) {
                for (unsigned i=0;i<n;i++) {
                    unsigned v=z[i]^flip;
                    z[i]=(uint16_t)((v>>8)|(v<<8));
                }
            } else if (flip) {
                for (unsigned i=0;i<n;i++) z[i]^=32768;
            }
        } else if (m.flags&BE) {
            for (unsigned i=0;i<n;i++,p+=2) {
                unsigned v=z[i]^flip;
                p[0]=(uint8_t)(v>>8); p[1]=(uint8_t)v;
            }
        } else {
            for (unsigned i=0;i<n;i++,p+=2) put16(p,z[i]^flip);
        }
    }
    Py_END_ALLOW_THREADS
    if (!in_place) free(z);
    free(table);
    if (!ok) {
        Py_DECREF(result);
        return PyErr_Format(PyExc_ValueError,"Invalid AC20 residual stream");
    }
    return result;
}
