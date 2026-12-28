/* MIT, ACA contributors. AC24 translated copies over an adaptive alphabet. */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <stdlib.h>
#include "shifts.h"
#include "phrase_reader.h"

#include "x86.h"
#if defined(ACA_X86) && !defined(ACA_NO_SHIFT_SIMD)
#define SH_VECTOR
#define SH_INLINE ACA_VECTOR_INLINE("avx2,bmi2,popcnt")
#define SH_TARGET ACA_VECTOR_FN("avx2,bmi2,popcnt")
#endif

typedef struct {
    uint64_t slots[256],prefix[256][SH_SLOTS];
    uint8_t values[256],order[256][SH_SLOTS];
#ifdef SH_VECTOR
    uint8_t base[256][SH_SLOTS],bit[256][SH_SLOTS];
#endif
} Recent;

static int init_slots(Recent *p, const uint8_t *data) {
    unsigned n=SH_SLOTS;
    memset(p->slots,0,sizeof(p->slots));
    for (unsigned i=0;i<SH_SLOTS;++i) {
        unsigned x=*data++;
        if (p->slots[x]) return 0;
        p->slots[x]=UINT64_C(1)<<i;
        p->values[i]=(uint8_t)x;
    }
    for (unsigned i=0;i<256;++i) if (!p->slots[i]) p->values[n++]=(uint8_t)i;
    for (unsigned r=0;r<256;++r) {
        uint64_t mask=0;
        for (unsigned i=0;i<SH_SLOTS;++i) {
            unsigned x=*data++;
            if (x>=SH_SLOTS || ((mask>>x)&1u)) return 0;
            p->prefix[r][i]=mask;
            p->order[r][i]=p->values[x];
#ifdef SH_VECTOR
            p->base[r][i]=(uint8_t)(x>>3);
            p->bit[r][i]=(uint8_t)(1u<<(x&7u));
#endif
            mask|=UINT64_C(1)<<x;
        }
    }
    return 1;
}

/* Stable partition of a context's permutation. The previous 32-byte
   interval and the current prefix supply the first part of the list. */
static inline unsigned select_scalar(const Recent *p, unsigned r,
                                     uint64_t hot, unsigned index) {
    if (index>=SH_SLOTS) return p->values[index];
    unsigned count=sh_popcount(hot);
    if (index>=count) { index-=count; hot=~hot; }
    unsigned at=0;
    for (unsigned step=SH_SLOTS/2;step;step>>=1) {
        unsigned k=at+step;
        if (sh_popcount(p->prefix[r][k]&hot)<=index) at=k;
    }
    return p->order[r][at];
}

#define SH_READER static int restore_scalar
#define SH_LITERAL select_scalar
#include "shift_loop.h"

#ifdef SH_VECTOR
/* Apply the row permutation to the 64 membership bits in two shuffles.
   For each byte, compare its selected bit with zero. This gives the cold
   mask in row order. The k-th selected bit always exists by bijectivity. */
SH_INLINE unsigned select_vector(const Recent *p, unsigned r,
                                 uint64_t hot, unsigned index) {
    if (index>=SH_SLOTS) return p->values[index];
#if defined(_MSC_VER)
    unsigned count=(unsigned)__popcnt64(hot);
#else
    unsigned count=(unsigned)__builtin_popcountll(hot);
#endif
    __m256i v=_mm256_set1_epi64x((long long)hot);
    const uint8_t *o=p->base[r],*b=p->bit[r];
    __m256i lo=_mm256_shuffle_epi8(v,_mm256_loadu_si256((const __m256i*)o));
    __m256i hi=_mm256_shuffle_epi8(v,_mm256_loadu_si256((const __m256i*)(o+32)));
    lo=_mm256_and_si256(lo,_mm256_loadu_si256((const __m256i*)b));
    hi=_mm256_and_si256(hi,_mm256_loadu_si256((const __m256i*)(b+32)));
    uint32_t a=(uint32_t)_mm256_movemask_epi8(_mm256_cmpeq_epi8(lo,_mm256_setzero_si256()));
    uint32_t c=(uint32_t)_mm256_movemask_epi8(_mm256_cmpeq_epi8(hi,_mm256_setzero_si256()));
    uint64_t cold_mask=a|((uint64_t)c<<32);
    unsigned cold=index>=count;
    index-=cold*count;
    uint64_t group=cold_mask^((uint64_t)cold-1u);
    uint64_t want=_pdep_u64(UINT64_C(1)<<index,group);
#if defined(_MSC_VER)
    unsigned long j;
    _BitScanForward64(&j,want);
#else
    unsigned j=(unsigned)__builtin_ctzll(want);
#endif
    return p->order[r][j];
}

#define SH_READER SH_TARGET int restore_vector
#define SH_LITERAL select_vector
#define SH_LANES
#include "shift_loop.h"
#endif

static int decode(uint8_t *dst, size_t n, int history, const uint8_t *model,
                  const uint8_t *body, size_t len) {
    size_t rows=256u+sh_rows(history)+SH_DELTA;
    uint32_t *table=(uint32_t*)calloc(rows<<SH_BITS,sizeof(uint32_t));
    Recent *cache=(Recent*)malloc(sizeof(*cache));
    const uint8_t *counts=model+65536;
    unsigned end=256u+sh_rows(history);
    int ok=0;
    if (!table || !cache) goto done;
    if (!init_slots(cache,counts+2u*sh_cells(history)) ||
        !fill_table(table,counts,256,PH_EVENTS,SH_BITS) ||
        !fill_table(table+(256u<<SH_BITS),counts+2u*SH_EVENTS,sh_rows(history),
                    SH_DIST,SH_BITS) ||
        !fill_table(table+(end<<SH_BITS),counts+2u*(SH_EVENTS+sh_distance_cells(history)),
                    SH_DELTA,256,SH_BITS)) goto done;
#ifdef SH_VECTOR
    if (aca_avx2(1))
        ok=restore_vector(dst,n,history,model,body,len,table,cache);
    else
#endif
        ok=restore_scalar(dst,n,history,model,body,len,table,cache);
done:
    free(cache);
    free(table);
    return ok;
}

/* One bounded window. Store all five modulo differences and the last
   origin for each key. Zero is never inserted, so an empty slot is unique.
   Step by triangular numbers over 2^15 slots. At most half are occupied. */
PyObject *aca_shift_hits(PyObject *self, PyObject *args) {
    const uint8_t *src;
    Py_ssize_t length;
    if (!PyArg_ParseTuple(args,"y#",&src,&length)) return NULL;
    if (!PyBytes_Check(PyTuple_GetItem(args,0)) || length>16384)
        return PyErr_Format(PyExc_ValueError,"Invalid AC24 sample window");
    if (length<6) return PyLong_FromLong(0);
    uint64_t *seen=(uint64_t*)calloc(32768,sizeof(uint64_t));
    if (!seen) return PyErr_NoMemory();
    unsigned hits=0;
    uint64_t key=0;
    Py_BEGIN_ALLOW_THREADS
    for (unsigned i=1;i<(unsigned)length;i++) {
        key=((key<<8)|(uint8_t)(src[i]-src[i-1]))&UINT64_C(0xffffffffff);
        if (i<5 || !key) continue;
        unsigned at=(unsigned)((key*UINT64_C(0x9e3779b97f4a7c15))>>49);
        unsigned step=1;
        while (seen[at] && (seen[at]>>8)!=key) {
            at=(at+step++)&32767u;
        }
        uint8_t origin=src[i-5];
        /* Ignore interleaved numeric planes with a constant high or low byte. */
        hits+=seen[at] && (uint8_t)seen[at]!=origin &&
            (src[i-5]!=src[i-3] || src[i-3]!=src[i-1]) &&
            (src[i-4]!=src[i-2] || src[i-2]!=src[i]);
        seen[at]=(key<<8)|origin;
    }
    Py_END_ALLOW_THREADS
    free(seen);
    return PyLong_FromUnsignedLong(hits);
}

PyObject *aca_unshifts(PyObject *self, PyObject *args) {
    const uint8_t *model,*payload;
    Py_ssize_t size,length;
    int n,history;
    if (!PyArg_ParseTuple(args,"y#y#ii",&model,&size,&payload,&length,&n,&history)) return NULL;
    if (!PyBytes_Check(PyTuple_GetItem(args,0)) || !PyBytes_Check(PyTuple_GetItem(args,1)) ||
        (unsigned)history>1 || size!=sh_model_size(history) ||
        length<40 || length>(128<<20) || n<5 || n>(int)PH_MAX_BYTES) {
        PyErr_SetString(PyExc_ValueError,"Invalid AC24 bounds");
        return NULL;
    }
    PyObject *out=PyBytes_FromStringAndSize(NULL,n);
    if (!out) return NULL;
    uint8_t *dst=(uint8_t*)PyBytes_AsString(out);
    int ok;
    Py_BEGIN_ALLOW_THREADS
    ok=decode(dst,(size_t)n,history,model,payload,(size_t)length);
    Py_END_ALLOW_THREADS
    if (!ok) {
        Py_DECREF(out);
        PyErr_SetString(PyExc_ValueError,"Invalid AC24 stream");
        return NULL;
    }
    return out;
}
