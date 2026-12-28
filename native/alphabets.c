/* MIT, ACA contributors. AC20 sorted gaps; the rank stream remains AC18/AC19. */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <stdlib.h>
#include "phrase.h"

#define SCALAR 0u
#define SINGLE 240u
#define DOUBLE (SINGLE+15u*256u)
#define MAX_UNITS (65536u-255u)
#define BAND 512u
#define PLAIN 4u

static unsigned singles(unsigned count, unsigned layout) {
    if (layout==SCALAR) return SINGLE;
    unsigned k=(65536-count)/255;
    return k>256 ? 256 : k;
}

static unsigned le16(const uint8_t *p) {
    return p[0]+((unsigned)p[1]<<8);
}

/* Map only within a single code width. Both buffers advance by exactly
   the same amount even if a caller supplies a bad permutation. */
static int remap(uint8_t *out, const uint8_t *src, size_t n, unsigned tail,
                 unsigned layout, const uint8_t *map, unsigned count) {
    unsigned k=singles(count,layout);
    n-=tail;
    for (size_t i=0;i<n;) {
        unsigned a=src[i],b;
        if (a<k) {
            if (a>=count || (b=le16(map+2*a))>=k || b>=count) return 0;
            out[i++]=(uint8_t)b;
        } else if (layout==SCALAR && a==255) {
            if (n-i<3) return 0;
            a=DOUBLE+le16(src+i+1);
            if (a>=count || (b=le16(map+2*a))<DOUBLE || b>=count) return 0;
            b-=DOUBLE;
            out[i++]=255; out[i++]=(uint8_t)b; out[i++]=(uint8_t)(b>>8);
        } else {
            if (n-i<2) return 0;
            a=k+((a-k)<<8)+src[i+1];
            if (a>=count || (b=le16(map+2*a))<k || b>=count ||
                (layout==SCALAR && b>=DOUBLE)) return 0;
            b-=k;
            out[i++]=(uint8_t)(k+(b>>8)); out[i++]=(uint8_t)b;
        }
    }
    if (tail) out[n]=src[n];
    return 1;
}

PyObject *aca_remap_ranks(PyObject *self, PyObject *args) {
    const uint8_t *src,*map;
    Py_ssize_t size,m;
    int start,tail,layout;
    if (!PyArg_ParseTuple(args,"y#iiiy#",&src,&size,&start,&tail,&layout,&map,&m))
        return NULL;
    if (!PyBytes_Check(PyTuple_GetItem(args,0)) || !PyBytes_Check(PyTuple_GetItem(args,4)) ||
        !size || size>PH_MAX_BYTES || (unsigned)layout>2 || (unsigned)tail>1 ||
        (!layout && tail) || start<0 || start>=size-tail ||
        m<2 || (m&1) || m>2*(layout?MAX_UNITS:65535u)) {
        PyErr_SetString(PyExc_ValueError,"Invalid rank permutation bounds"); return NULL;
    }
    PyObject *result=PyBytes_FromStringAndSize(NULL,size-start);
    if (!result) return NULL;
    uint8_t *dst=(uint8_t*)PyBytes_AsString(result);
    int ok;
    Py_BEGIN_ALLOW_THREADS
    ok=remap(dst,src+start,(size_t)(size-start),(unsigned)tail,(unsigned)layout,
             map,(unsigned)(m/2));
    Py_END_ALLOW_THREADS
    if (!ok) {
        Py_DECREF(result); PyErr_SetString(PyExc_ValueError,"Invalid rank mapping");
        return NULL;
    }
    return result;
}

#ifdef ACA_FRAME_CODECS
#define ZSTD_STATIC_LINKING_ONLY
#include "_vendor/zstd/zstd.h"

#include "rank_reader.h"

static unsigned utf8_bytes(uint8_t *p, unsigned v) {
    if (v<128) { p[0]=(uint8_t)v; return 1; }
    unsigned n=v<2048 ? 2 : v<65536 ? 3 : 4;
    for (unsigned i=n-1;i;--i) {
        p[i]=(uint8_t)(128+(v&63)); v>>=6;
    }
    p[0]=(uint8_t)((n==2 ? 192 : n==3 ? 224 : 240)+v);
    return n;
}

static size_t recover(uint8_t *out, const uint8_t *gaps, size_t n,
                      unsigned count, unsigned layout) {
    unsigned k=singles(count,layout);
    size_t head=layout ? 2 : 6, pos=head, at=0;
    out[0]=(uint8_t)count; out[1]=(uint8_t)(count>>8);
    unsigned stop=0,next=0;
    for (unsigned i=0;i<count;++i) {
        if (i==stop) {
            unsigned end=i<k ? k : (!layout && i<DOUBLE ? DOUBLE : count);
            stop=i+BAND<end ? i+BAND : end;
            next=0;
        }
        unsigned gap=0;
        for (unsigned shift=0;;shift+=7) {
            if (at==n || shift>14) return 0;
            unsigned x=gaps[at++];
            gap|=(x&127)<<shift;
            if (x<128) {
                if (!x && shift) return 0;
                break;
            }
        }
        unsigned value=next+gap;
        if (!layout) {
            if (value>=0x110000 || (value>=0xd800 && value<0xe000)) return 0;
            unsigned width=utf8_bytes(out+pos,value);
            if (width<1u+(i>=SINGLE)+(i>=DOUBLE)) return 0;
            pos+=width;
        } else {
            if (value>=65536) return 0;
            out[pos+(layout==2)]=(uint8_t)value;
            out[pos+(layout==1)]=(uint8_t)(value>>8);
            pos+=2;
        }
        next=value+1;
    }
    if (!layout) {
        for (unsigned i=0;i<4;++i) out[2+i]=(uint8_t)((pos-head)>>(8*i));
    }
    return at==n ? pos : 0;
}

/* The rank buffer has size-amount leading bytes reserved for the
   recovered table. This holds for both the in-place and pipelined paths. */
int aca_restore_alphabet(uint8_t *dst,size_t size,size_t amount,
                         const uint8_t *prefix,size_t length,
                         uint8_t *ranks,WordPipe *pipe) {
    if (length<=7 || amount>=size || size>PH_MAX_BYTES) return 0;
    unsigned count=le16(prefix+1), layout=prefix[0]&~PLAIN;
    const uint8_t *gaps=prefix+7;
    size_t n=length-7;
    if (!count || layout>2 || (layout && count>MAX_UNITS) ||
        n>262144 || n!=ph_u32(prefix+3)) return 0;
    uint8_t *decoded=NULL;
    if (!(prefix[0]&PLAIN)) {
        ZSTD_frameHeader h;
        if (ZSTD_getFrameHeader(&h,gaps,n)!=0 || h.frameType!=ZSTD_frame ||
            h.windowSize>262144 || h.dictID || h.frameContentSize<count ||
            h.frameContentSize>3u*count || ZSTD_findFrameCompressedSize(gaps,n)!=n)
            return 0;
        decoded=(uint8_t*)malloc((size_t)h.frameContentSize);
        if (!decoded) return 0;
        size_t bytes=ZSTD_decompress(decoded,(size_t)h.frameContentSize,gaps,n);
        if (bytes!=h.frameContentSize) { free(decoded); return 0; }
        gaps=decoded; n=bytes;
    } else if (n<count || n>3u*count) return 0;
    uint8_t *header=(uint8_t*)malloc(6+4u*count);
    size_t head=header ? recover(header,gaps,n,count,layout) : 0;
    free(decoded);
    if (!head || head>=size-amount) { free(header); return 0; }
    uint8_t *tokens=ranks-head;
    memcpy(tokens,header,head);
    free(header);
    RankInput input={tokens,amount+head,head,pipe};
    return layout ? aca_restore_units16(dst,size,input,pipe==NULL)
                  : aca_restore_utf8(dst,size,input,pipe==NULL);
}
#endif
