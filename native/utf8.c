/* MIT, ACA contributors. Group-local UTF-8 scalars for AC18.
   No locale APIs or Unicode normalization. The byte spelling is preserved. */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
#include "phrase.h"
#include "rank_reader.h"

#define MAX_INPUT (64u<<20)
#define MAX_SCALARS 65535u
#define SINGLE 240u
#define DOUBLE (SINGLE+(255u-SINGLE)*256u)
#define SCALARS 0x110000u

/* Return 0 on an overlong sequence, a surrogate, or an incomplete scalar. */
static inline unsigned scalar(const uint8_t *s, size_t room, uint32_t *value) {
    if (!room) return 0;
    unsigned x=s[0],width;
    if (x<128) {*value=x; return 1;}
    if (x<194 || x>244) return 0;
    if (x<224) {width=2; x&=31;}
    else if (x<240) {width=3; x&=15;}
    else {width=4; x&=7;}
    if (room<width) return 0;
    for (unsigned i=1;i<width;++i) {
        if ((s[i]&192)!=128) return 0;
        x=(x<<6)+(s[i]&63);
    }
    if ((width==3 && x<0x800) || (width==4 && x<0x10000) ||
        (x>=0xd800 && x<=0xdfff) || x>=SCALARS) return 0;
    *value=x;
    return width;
}

typedef struct {
    uint32_t key,count;
    uint8_t text[4],size,assigned;
} Letter;

static int preferred(const void *a, const void *b) {
    const Letter *x=(const Letter*)a, *y=(const Letter*)b;
    if (x->count!=y->count) return x->count>y->count ? -1 : 1;
    return (int)x->key-(int)y->key;
}

static Py_ssize_t encode(const uint8_t *src, size_t n, uint8_t *out) {
    uint32_t *index=(uint32_t*)calloc(SCALARS,sizeof(uint32_t));
    Letter *alphabet=(Letter*)calloc(MAX_SCALARS,sizeof(Letter));
    Py_ssize_t status=0;
    if (!index || !alphabet) {status=-1; goto finish;}
    unsigned count=0;
    for (size_t pos=0;pos<n;) {
        uint32_t key;
        unsigned width=scalar(src+pos,n-pos,&key);
        if (!width) goto finish;
        if (!index[key]) {
            if (count>=MAX_SCALARS) goto finish;
            Letter *letter=&alphabet[count];
            letter->key=key; letter->size=(uint8_t)width;
            memcpy(letter->text,src+pos,width);
            index[key]=++count;
        }
        ++alphabet[index[key]-1].count;
        pos+=width;
    }
    qsort(alphabet,count,sizeof(Letter),preferred);
    unsigned id=0;
    size_t head=6,body=0;
    for (unsigned pass=1;pass<=3 && id<count;++pass) {
        unsigned slots=(pass==1 ? SINGLE : pass==2 ? DOUBLE : MAX_SCALARS)-id;
        unsigned required=0;
        for (unsigned j=0;j<count;++j)
            if (!alphabet[j].assigned && alphabet[j].size<=pass) ++required;
        if (pass<3 && required>slots) goto finish;
        unsigned spare=slots-required;
        for (unsigned j=0;j<count;++j) {
            Letter *w=&alphabet[j];
            if (w->assigned) continue;
            if (pass<3 && w->size>pass) {
                if (!spare) continue;
                --spare;
            }
            if (w->size>n-head) goto finish;
            memcpy(out+head,w->text,w->size); head+=w->size;
            body+=(size_t)pass*w->count;
            index[w->key]=id++;
            w->assigned=1;
        }
    }
    if (head+body>=n || id!=count) goto finish;
    out[0]=(uint8_t)count; out[1]=(uint8_t)(count>>8);
    for (unsigned j=0;j<4;++j) out[2+j]=(uint8_t)((head-6)>>(8*j));
    size_t at=head;
    for (size_t pos=0;pos<n;) {
        uint32_t key;
        unsigned width=scalar(src+pos,n-pos,&key);
        if (!width) goto finish;
        pos+=width;
        unsigned i=index[key];
        if (i<SINGLE) {
            out[at++]=(uint8_t)i;
        } else if (i<DOUBLE) {
            i-=SINGLE;
            out[at++]=(uint8_t)(SINGLE+(i>>8)); out[at++]=(uint8_t)i;
        } else {
            i-=DOUBLE;
            out[at++]=255; out[at++]=(uint8_t)i; out[at++]=(uint8_t)(i>>8);
        }
    }
    if (at==head+body) status=(Py_ssize_t)at;
finish:
    free(index); free(alphabet);
    return status;
}

PyObject *aca_encode_utf8(PyObject *self, PyObject *args) {
    const uint8_t *src;
    Py_ssize_t n;
    if (!PyArg_ParseTuple(args,"y#",&src,&n)) return NULL;
    if (!PyBytes_Check(PyTuple_GetItem(args,0)) || n<8192 || n>MAX_INPUT) {
        PyErr_SetString(PyExc_ValueError,"Invalid UTF-8 group size");
        return NULL;
    }
    uint8_t *dst=(uint8_t*)malloc((size_t)n);
    if (!dst) return PyErr_NoMemory();
    Py_ssize_t used;
    Py_BEGIN_ALLOW_THREADS
    used=encode(src,(size_t)n,dst);
    Py_END_ALLOW_THREADS
    PyObject *result=used>0 ? PyBytes_FromStringAndSize((char*)dst,used) : NULL;
    free(dst);
    if (used<0) return PyErr_NoMemory();
    if (!used) Py_RETURN_NONE;
    return result;
}

#include "pair_codes.h"

static inline int take_wide(const uint64_t *pairs,const uint8_t **src,
                            uint8_t *dst,size_t *at) {
    uint32_t raw=ph_u32(*src);
    unsigned a=raw&255,b=(raw>>8)&255;
    unsigned index=a==255 ? 65536+((raw>>8)&65535) : raw&65535;
    uint64_t v=pairs[index];
    unsigned n=code_size(v);
    if (!n) return 0;
    store_code(dst+*at,v,8);
    *at+=n;
    *src+=1+((a>=SINGLE)|(b<SINGLE))+(a==255);
    return 1;
}

/* Small groups skip construction of the pair table. For a triple, leave
   the next code to the scalar loop. Never form an index outside 0..4079. */
static inline uint64_t short_code(const uint64_t *codes,const uint8_t *p) {
    unsigned a=p[0];
    if (a==255) return 0;
    return codes[a<SINGLE ? a : SINGLE+256*(a-SINGLE)+p[1]];
}

static inline int take_small(const uint64_t *codes,const uint32_t *steps,
                             const uint8_t **src,uint8_t *dst,size_t *at) {
    const uint8_t *p=*src;
    uint32_t m=steps[high_codes(p,SINGLE)];
    uint64_t a=short_code(codes,p);
    uint64_t b=short_code(codes,p+(m&255));
    uint64_t c=short_code(codes,p+((m>>8)&255));
    uint64_t d=short_code(codes,p+((m>>16)&255));
    unsigned na=code_size(a),nb=code_size(b),nc=code_size(c),nd=code_size(d);
    if (na*nb*nc*nd==0) return 0;
    store_code(dst+*at,a,4); *at+=na;
    store_code(dst+*at,b,4); *at+=nb;
    store_code(dst+*at,c,4); *at+=nc;
    store_code(dst+*at,d,4); *at+=nd;
    *src=p+(m>>24);
    return 1;
}

/* Codes are never wider than their referenced UTF-8 characters. In-place
   expansion starts at the tail of the output and cannot overtake unread data. */
int aca_restore_utf8(uint8_t *dst,size_t size,RankInput input,int overlap) {
    const uint8_t *src=input.src;
    size_t amount=input.amount;
    if (amount<=6 || amount>=size || size>MAX_INPUT || !aca_rank_end(&input,6))
        return 0;
    unsigned count=src[0]+((unsigned)src[1]<<8);
    size_t bytes=ph_u32(src+2);
    if (!count || bytes<count || bytes>4u*count || bytes>=amount-6 ||
        !aca_rank_end(&input,6+bytes)) return 0;
    Unit *table=(Unit*)calloc(count,sizeof(Unit));
    if (!table) return 0;
    const uint8_t *p=src+6,*stop=p+bytes,*end=src+amount;
    uint64_t *pairs=NULL;
    int ok=0;
    size_t at=0;
    for (unsigned i=0;i<count;++i) {
        uint32_t key;
        unsigned length=scalar(p,(size_t)(stop-p),&key);
        if (length<1u+(i>=SINGLE)+(i>=DOUBLE)) goto finish;
        memcpy(table[i].bytes,p,length);
        table[i].size=(uint8_t)length;
        p+=length;
    }
    if (p!=stop) goto finish;
    int small=size<(256u<<10) && count<=DOUBLE;
    uint32_t steps[256];
    if (small) {
        pairs=(uint64_t*)calloc(DOUBLE,sizeof(uint64_t));
        if (pairs) {
            for (unsigned i=0;i<count;++i)
                pairs[i]=packed_code(ph_u32(table[i].bytes),table[i].size);
        }
    } else {
        pairs=build_pairs(table,count,SINGLE,DOUBLE);
    }
    if (pairs && count<=DOUBLE) build_steps(steps,!small);
    /* One wide iteration can inspect 25 bytes, including any final
       scalar when a speculative group failed. A separate visible bound
       leaves the end checks on incomplete symbols unchanged. */
    const uint8_t *visible=end;
    do {
        if (input.pipe) {
            size_t need=end-p<32 ? amount : (size_t)(p-src)+32;
            visible=aca_rank_end(&input,need);
            if (!visible)goto finish;
            if (visible<end)visible-=31;
        }
        while (p<visible) {
            /* Only enter a fast loop if all fixed-width reads and stores fit.
               On invalid input a failing step leaves the remaining bytes to the
               checked scalar inverse. Triple groups can use up to 3*7+4 bytes. */
            if (pairs && count>DOUBLE) {
    #define WIDE() take_wide(pairs,&p,dst,&at)
                if (end-p>=25 && size-at>=64 && (!overlap || dst+at+64<=p) &&
                    WIDE() && WIDE() && WIDE() && WIDE() &&
                    WIDE() && WIDE() && WIDE() && WIDE()) continue;
    #undef WIDE
            } else if (pairs && end-p>=8) {
                if (small) {
                    if (size-at>=16 && (!overlap || dst+at+16<=p) &&
                        take_small(pairs,steps,&p,dst,&at)) continue;
                } else if (size-at>=32 && (!overlap || dst+at+32<=p) &&
                           take_four(pairs,steps,&p,dst,&at,SINGLE)) continue;
            }
            unsigned i=*p++;
            if (i==255) {
                if (end-p<2) goto finish;
                i=DOUBLE+p[0]+256u*p[1]; p+=2;
            } else if (i>=SINGLE) {
                if (p>=end) goto finish;
                i=SINGLE+256*(i-SINGLE)+*p++;
            }
            if (i>=count) goto finish;
            unsigned length=table[i].size;
            if (length>size-at || (overlap && dst+at+length>p)) goto finish;
            memcpy(dst+at,table[i].bytes,length);
            at+=length;
        }
    } while (p<end);
    ok=at==size;
finish:
    free(pairs); free(table);
    return ok;
}

PyObject *aca_unutf8(PyObject *self, PyObject *args) {
    const uint8_t *src;
    Py_ssize_t n;
    int size;
    if (!PyArg_ParseTuple(args,"y#i",&src,&n,&size)) return NULL;
    if (!PyBytes_Check(PyTuple_GetItem(args,0)) || n<=6 || n>=size ||
        size<1 || size>(int)MAX_INPUT) {
        PyErr_SetString(PyExc_ValueError,"Invalid UTF-8 token bounds");
        return NULL;
    }
    PyObject *out=PyBytes_FromStringAndSize(NULL,size);
    if (!out) return NULL;
    uint8_t *dst=(uint8_t*)PyBytes_AsString(out);
    int ok;
    Py_BEGIN_ALLOW_THREADS
    RankInput input={src,(size_t)n,0,NULL};
    ok=aca_restore_utf8(dst,(size_t)size,input,0);
    Py_END_ALLOW_THREADS
    if (!ok) {
        Py_DECREF(out);
        PyErr_SetString(PyExc_ValueError,"Invalid UTF-8 tokens");
        return NULL;
    }
    return out;
}
