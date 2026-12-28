/* MIT, ACA contributors. Lossless coding of 16-bit units, including the
   bytes of UTF-16 and arbitrary nontext data. There is no text decoding. */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include "pair_codes.h"
#include "rank_reader.h"

#define U16_LIMIT (64u<<20)
#define MAX_SYMBOLS (65536u-255u)

static inline unsigned read_unit(const uint8_t *p) {
    return p[0]+((unsigned)p[1]<<8);
}

/* K one-byte codes leave (256-K)*256 two-byte codes. */
static unsigned singles(unsigned count) {
    unsigned k=(65536-count)/255;
    return k>256 ? 256 : k;
}

typedef struct { uint32_t value, frequency; } Symbol;

static int by_frequency(const void *a, const void *b) {
    const Symbol *x=(const Symbol*)a,*y=(const Symbol*)b;
    if (x->frequency!=y->frequency) return x->frequency>y->frequency ? -1 : 1;
    return (int)x->value-(int)y->value;
}

static Py_ssize_t encode(const uint8_t *src,size_t n,uint8_t *dst) {
    uint32_t *code=(uint32_t*)calloc(65536,sizeof(uint32_t));
    Symbol *sorted=(Symbol*)malloc(65536*sizeof(Symbol));
    Py_ssize_t result=0;
    if (!code || !sorted) {result=-1;goto done;}
    for (size_t i=0;i+1<n;i+=2) ++code[read_unit(src+i)];
    unsigned count=0;
    for (unsigned i=0;i<65536;++i) {
        if (!code[i]) continue;
        sorted[count].value=i;
        sorted[count++].frequency=code[i];
    }
    if (!count || count>MAX_SYMBOLS) goto done;
    qsort(sorted,count,sizeof(Symbol),by_frequency);
    unsigned k=singles(count);
    size_t total=2+2*count+n;
    for (unsigned i=0;i<k && i<count;++i) total-=sorted[i].frequency;
    if (total>=n) goto done;

    dst[0]=(uint8_t)count; dst[1]=(uint8_t)(count>>8);
    size_t pos=2;
    for (unsigned i=0;i<count;++i) {
        unsigned v=sorted[i].value;
        dst[pos++]=(uint8_t)v;
        dst[pos++]=(uint8_t)(v>>8);
        code[v]=i;
    }
    for (size_t i=0;i+1<n;i+=2) {
        unsigned rank=code[read_unit(src+i)];
        if (rank<k) dst[pos++]=(uint8_t)rank;
        else {
            rank-=k;
            dst[pos++]=(uint8_t)(k+(rank>>8));
            dst[pos++]=(uint8_t)rank;
        }
    }
    if (n&1) dst[pos++]=src[n-1];
    if (pos==total) result=(Py_ssize_t)pos;
done:
    free(code); free(sorted);
    return result;
}

PyObject *aca_encode_units16(PyObject *self,PyObject *args) {
    const uint8_t *src;
    Py_ssize_t size;
    if (!PyArg_ParseTuple(args,"y#",&src,&size)) return NULL;
    if (!PyBytes_Check(PyTuple_GetItem(args,0)) || size<2 || size>U16_LIMIT) {
        PyErr_SetString(PyExc_ValueError,"Invalid 16-bit input length");
        return NULL;
    }
    uint8_t *buf=(uint8_t*)malloc((size_t)size);
    if (!buf) return PyErr_NoMemory();
    Py_ssize_t n;
    Py_BEGIN_ALLOW_THREADS
    n=encode(src,(size_t)size,buf);
    Py_END_ALLOW_THREADS
    PyObject *out=n>0 ? PyBytes_FromStringAndSize((char*)buf,n) : NULL;
    free(buf);
    if (n<0) return PyErr_NoMemory();
    if (!n) Py_RETURN_NONE;
    return out;
}

/* With at most 256 values the body is one byte per unit. The table is
   copied before the first write. Bad ranks only index zero-filled slots,
   and cause failure before the output can be returned. */
static int compact(uint8_t *dst,size_t n,const uint8_t *p,size_t length,
                   const uint8_t *alphabet,unsigned count,const RankInput *input) {
    if (length!=n/2) return 0;
    uint16_t symbols[256]={0};
    memcpy(symbols,alphabet,2*count);
    unsigned bad=0;
    for (size_t j=0;j<length;) {
        size_t stop=length;
        if (input->pipe) {
            const uint8_t *ready=aca_rank_end(input,(size_t)(p-input->src)+j+1);
            if (!ready)return 0;
            if (ready<p+length)stop=(size_t)(ready-p);
        }
        for (;j<stop;++j) {
            unsigned rank=p[j];
            bad|=rank>=count;
            memcpy(dst+2*j,symbols+rank,2);
        }
    }
    return !bad;
}

/* Positions for four lookups among the next eight input bytes. A pair of
   short codes emits four bytes. A long code emits two. A short code just
   before a long code emits two and consumes just the first input byte.
   The starting positions of all four reads and writes are known from the
   lead mask. No unaligned integer dereferences are needed. */
typedef struct { uint8_t i1,i2,i3,o1,o2,o3,consumed,produced; } PairStep;

static void pair_steps(PairStep steps[256]) {
    for (unsigned mask=0;mask<256;++mask) {
        uint8_t in[4],out[4];
        unsigned i=0,o=0;
        for (unsigned j=0;j<4;++j) {
            unsigned high=(mask>>i)&1u;
            unsigned two=1u^(high|((mask>>(i+1))&1u));
            i+=1+(high|two);
            o+=2+2*two;
            in[j]=(uint8_t)i;
            out[j]=(uint8_t)o;
        }
        steps[mask]=(PairStep){in[0],in[1],in[2],out[0],out[1],out[2],in[3],out[3]};
    }
}

/* Index by the first input byte in the high position. For two-byte
   codes the rank is the resulting index minus 255*K. Consequently one
   unsigned bound checks both the rank and the last incomplete row. */
static inline unsigned index16(const uint8_t *p) {
    return ((unsigned)p[0]<<8)+p[1];
}

static uint32_t *pair_table(const uint8_t *alphabet,unsigned k,unsigned limit) {
    uint32_t *map=(uint32_t*)malloc(65536*sizeof(uint32_t));
    if (!map) return NULL;
    uint32_t second[256]={0};
    for (unsigned i=0;i<k;++i) second[i]=(uint32_t)read_unit(alphabet+2*i)<<16;
    for (unsigned a=0;a<k;++a) {
        uint32_t first=second[a]>>16;
        for (unsigned b=0;b<256;++b) map[(a<<8)+b]=first|second[b];
    }
    for (unsigned i=k*256;i<65536;++i)
        map[i]=i<limit ? read_unit(alphabet+2*(i-255*k)) : 0;
    return map;
}

static int expand_pairs(uint8_t *dst,size_t n,const uint8_t *p,const uint8_t *end,
                        const uint32_t *map,unsigned k,unsigned limit,int overlap,
                        const RankInput *input) {
    PairStep steps[256];
    pair_steps(steps);
    unsigned bad=0;
    int sparse=((size_t)(end-p)-n/2)*32<n/2;
    uint8_t *q=dst,*stop=dst+n;
    const uint8_t *visible=end;
    do {
        if (input->pipe) {
            size_t need=end-p<8 ? input->amount : (size_t)(p-input->src)+8;
            visible=aca_rank_end(input,need);
            if (!visible)return 0;
            if (visible>end)visible=end;
        }
        while (visible-p>=8 && stop-q>=16 && (!overlap || q+16<=p)) {
            unsigned mask=high_codes(p,k);
            if (sparse && !mask) {
                store_code(q,map[index16(p)],4);
                store_code(q+4,map[index16(p+2)],4);
                store_code(q+8,map[index16(p+4)],4);
                store_code(q+12,map[index16(p+6)],4);
                q+=16; p+=8;
                continue;
            }
            const PairStep *r=steps+mask;
            unsigned a=index16(p),b=index16(p+r->i1),c=index16(p+r->i2),d=index16(p+r->i3);
            bad|=(a>=limit)|(b>=limit)|(c>=limit)|(d>=limit);
            store_code(q,map[a],4);
            store_code(q+r->o1,map[b],4);
            store_code(q+r->o2,map[c],4);
            store_code(q+r->o3,map[d],4);
            q+=r->produced;
            p+=r->consumed;
        }
    } while (visible<end && stop-q>=16);
    /* A short output tail may still need the last producer block. */
    if (visible<end && !aca_rank_end(input,input->amount)) return 0;
    if (bad) return 0;
    while (p<end) {
        unsigned a=(unsigned)*p++<<8;
        if (a>=k*256) {
            if (p>=end) return 0;
            a+=*p++;
        }
        if (a>=limit || stop-q<2 || (overlap && q+2>p)) return 0;
        store_code(q,map[a],2);
        q+=2;
    }
    return q==stop;
}

int aca_restore_units16(uint8_t *dst,size_t n,RankInput input,int overlap) {
    const uint8_t *src=input.src;
    size_t amount=input.amount;
    if (amount<5 || amount>=n || n>U16_LIMIT || !aca_rank_end(&input,2))
        return 0;
    unsigned count=read_unit(src);
    size_t bytes=2+2u*count;
    unsigned tail=n&1u;
    if (!count || count>MAX_SYMBOLS || bytes+tail+n/2>amount ||
        !aca_rank_end(&input,bytes)) return 0;
    const uint8_t *p=src+bytes,*end=src+amount-tail;
    n-=tail;
    int ok;
    if (count<=256) {
        ok=compact(dst,n,p,(size_t)(end-p),src+2,count,&input);
    } else {
        unsigned k=singles(count);
        unsigned limit=count+255*k;
        uint32_t *map=pair_table(src+2,k,limit);
        if (!map) return 0;
        ok=expand_pairs(dst,n,p,end,map,k,limit,overlap,&input);
        free(map);
    }
    /* The last odd byte is not a rank. The producer may still be
       writing it when the final complete pair becomes available. */
    if (ok && tail) {
        if (!aca_rank_end(&input,amount))return 0;
        dst[n]=*end;
    }
    return ok;
}

PyObject *aca_ununits16(PyObject *self,PyObject *args) {
    const uint8_t *p;
    Py_ssize_t n;
    int size;
    if (!PyArg_ParseTuple(args,"y#i",&p,&n,&size)) return NULL;
    if (!PyBytes_Check(PyTuple_GetItem(args,0)) || n<5 || n>=size ||
        size<=0 || size>(int)U16_LIMIT) {
        PyErr_SetString(PyExc_ValueError,"Invalid 16-bit body length");
        return NULL;
    }
    PyObject *out=PyBytes_FromStringAndSize(NULL,size);
    if (!out) return NULL;
    uint8_t *dst=(uint8_t*)PyBytes_AsString(out);
    int ok;
    Py_BEGIN_ALLOW_THREADS
    RankInput input={p,(size_t)n,0,NULL};
    ok=aca_restore_units16(dst,(size_t)size,input,0);
    Py_END_ALLOW_THREADS
    if (!ok) {
        Py_DECREF(out);
        PyErr_SetString(PyExc_ValueError,"Invalid 16-bit units");
        return NULL;
    }
    return out;
}
