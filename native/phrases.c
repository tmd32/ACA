/* MIT, ACA contributors. Checked AC18 inverse. The model is archive data,
   never executable code. All references stay within this group's word stream. */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <stdlib.h>
#include <string.h>
#include "phrase.h"

#define PH_CACHE_SLOTS
#include "phrase_reader.h"

static int restore(uint8_t *dst, size_t n, const uint8_t *map,
                   const uint8_t *p, size_t len, unsigned bits,
                   const uint32_t *events, const uint32_t *offsets, WordPipe *pipe) {
    Lane lane[3];
    uint32_t limit;
    if (!read_lanes(lane,p,len,n,&limit)) return 0;
    /* Each lane keeps the index for its next lookup. Its next row
       depends on the intervening history, but this index does not. */
    for (unsigned i=0;i<3;i++)
        lane[i].slot=(uint32_t)lane[i].state & ((1u<<(i<2?bits:PH_OFFSET_BITS))-1u);
    const uint8_t *raw=p+16;
    uint32_t used=0;
    uint16_t tail;
    unsigned key=0,distance=0;
    size_t at=0;
    /* Keep the hot entropy loop free of locks. A match may overrun the
       soft boundary, so publish only its completed output and advance from
       there. All match bounds use the actual hard group limit. */
    do {
        const size_t step=128u<<10;
        size_t stop=pipe && n-at>step ? at+step : n;
        while (at<stop) {
            /* Process a pair before publishing the next prefix. A final
               odd event uses only lane zero. The middle check also ensures
               that both invocations begin with at < n. */
#define PH_LANE 0
#include "phrase_step.h"
            if (at==n)break;
#define PH_LANE 1
#include "phrase_step.h"
        }
        if (at<n) aca_pipe_send(pipe,at);
    } while (at<n);
    return finish_lanes(lane,used,limit);
}

static int unphrase(uint8_t *dst, size_t n, unsigned bits,
                    const uint8_t *model, const uint8_t *payload, size_t len, WordPipe *pipe) {
    if (n<5 || n>PH_MAX_BYTES || bits<9 || bits>11 || len>(128u<<20)) return 0;
    size_t first=256u<<bits;
    uint32_t *table=(uint32_t*)calloc(first+(PH_LENGTHS<<PH_OFFSET_BITS),sizeof(uint32_t));
    if (!table) return 0;
    const uint8_t *counts=model+65536;
    int ok=fill_table(table,counts,256,PH_EVENTS,bits) &&
           fill_table(table+first,counts+2u*256u*PH_EVENTS,PH_LENGTHS,
                      PH_DISTANCES,PH_OFFSET_BITS) &&
           restore(dst,n,model,payload,len,bits,table,table+first,pipe);
    free(table);
    return ok;
}

PyObject *aca_unphrases(PyObject *self, PyObject *args) {
    const uint8_t *table,*p;
    Py_ssize_t size,len;
    int n,bits;
    if (!PyArg_ParseTuple(args,"y#y#ii",&table,&size,&p,&len,&n,&bits)) return NULL;
    if (!PyBytes_Check(PyTuple_GetItem(args,0)) || !PyBytes_Check(PyTuple_GetItem(args,1)) ||
        size!=PH_TABLE_BYTES || len<40 || len>(128<<20) ||
        n<5 || n>(int)PH_MAX_BYTES || bits<9 || bits>11) {
        PyErr_SetString(PyExc_ValueError,"Invalid AC18 bounds");
        return NULL;
    }
    PyObject *out=PyBytes_FromStringAndSize(NULL,n);
    if (!out) return NULL;
    uint8_t *dst=(uint8_t*)PyBytes_AsString(out);
    int ok;
    Py_BEGIN_ALLOW_THREADS
    ok=unphrase(dst,(size_t)n,(unsigned)bits,table,p,(size_t)len,NULL);
    Py_END_ALLOW_THREADS
    if (!ok) {
        Py_DECREF(out);
        PyErr_SetString(PyExc_ValueError,"Invalid AC18 phrase stream");
        return NULL;
    }
    return out;
}

#ifdef ACA_FRAME_CODECS
#define ZSTD_STATIC_LINKING_ONLY
#include "_vendor/zstd/zstd.h"

int aca_phrase_frame(uint8_t *dst, size_t n, const uint8_t *src, size_t len, WordPipe *pipe) {
    if (len<=9+40 || n>PH_MAX_BYTES || ph_u32(src)!=n) return 0;
    unsigned bits=src[4];
    size_t packed=ph_u32(src+5);
    if (!packed || packed>(256u<<10) || packed>len-9-40 || bits<9 || bits>11)
        return 0;
    src+=9;
    ZSTD_frameHeader info;
    if (ZSTD_getFrameHeader(&info,src,packed)!=0 || info.frameType!=ZSTD_frame ||
        info.dictID || info.windowSize>(256u<<10) ||
        info.frameContentSize!=PH_TABLE_BYTES || ZSTD_findFrameCompressedSize(src,packed)!=packed)
        return 0;
    uint8_t *model=(uint8_t*)malloc(PH_TABLE_BYTES);
    if (!model) return 0;
    size_t wrote=ZSTD_decompress(model,PH_TABLE_BYTES,src,packed);
    int ok=wrote==PH_TABLE_BYTES && unphrase(dst,n,bits,model,src+packed,len-9-packed,pipe);
    free(model);
    return ok;
}
#endif
