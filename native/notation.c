/* MIT. AC11 decimal runs and indentation. No locale or floating-point conversions. */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define MAX_ITEMS (6u << 20)
#define TILE 1024u
#include "number_cursor.h"

static int valid_mark(unsigned v) {return !v || v==9 || v==13 || v==30 || v==31;}
static int digit(unsigned v) {return v-'0'<=9u;}

static uint32_t read32(const uint8_t *p) {
    return (uint32_t)p[0]|(uint32_t)p[1]<<8|(uint32_t)p[2]<<16|(uint32_t)p[3]<<24;
}

/* No replacement increases the length. Count leading zeros as separate tokens. */
PyObject *aca_number_scan(PyObject *self, PyObject *args) {
    const uint8_t *src;
    Py_ssize_t length;
    int mark,numbers;
    if (!PyArg_ParseTuple(args,"y#ip",&src,&length,&mark,&numbers)) return NULL;
    if (!PyBytes_Check(PyTuple_GetItem(args,0)) || length<1 || length>(128<<20) ||
        !valid_mark((unsigned)mark)) {
        PyErr_SetString(PyExc_ValueError,"invalid numeric scan input");
        return NULL;
    }
    size_t n=(size_t)length,out=0,count=0,moved=0;
    uint8_t *body=(uint8_t*)malloc(n);
    uint8_t *values=(uint8_t*)malloc(numbers ? 4*(n<MAX_ITEMS?n:MAX_ITEMS) : 1);
    if (!body || !values) {free(body);free(values);return PyErr_NoMemory();}
    int prev=0,fail=0;
    Py_BEGIN_ALLOW_THREADS
    for (size_t i=0;i<n;) {
        unsigned c=src[i++];
        if (mark && c==(unsigned)mark) {fail=2;break;}
        if (mark && c=='\n') {
            size_t j=i;
            while (j<n && src[j]==' ' && j-i<253) ++j;
            int v=(int)((j-i)/4),delta=v-prev;
            if (v && (j-i)%4==0 && delta>=-9 && delta<=9) {
                body[out++]=(uint8_t)mark;
                body[out++]=(uint8_t)(45+delta+(delta>=3?10:0));
                i=j;prev=v;++moved;
                continue;
            }
        }
        if (numbers && digit(c)) {
            if (count==MAX_ITEMS) {fail=1;break;}
            uint32_t v=c-'0';
            if (v) for (int j=1;j<9 && i<n && digit(src[i]);++j)
                v=v*10u+(src[i++]-'0');
            for (unsigned j=0;j<4;++j) values[4*count+j]=(uint8_t)(v>>(8*j));
            ++count;
            c='0';
        }
        body[out++]=(uint8_t)c;
    }
    Py_END_ALLOW_THREADS
    PyObject *ret=NULL;
    if (!fail) ret=Py_BuildValue("y#y#n",body,(Py_ssize_t)out,values,(Py_ssize_t)(count*4),
                                 (Py_ssize_t)moved);
    free(values);free(body);
    if (fail==1) Py_RETURN_NONE;
    if (fail==2) PyErr_SetString(PyExc_ValueError,"numeric marker in input");
    return ret;
}

PyObject *aca_number_lanes(PyObject *self, PyObject *args) {
    const uint8_t *src;
    Py_ssize_t length;
    if (!PyArg_ParseTuple(args,"y#",&src,&length)) return NULL;
    if (!PyBytes_Check(PyTuple_GetItem(args,0)) || length<4 || length>4*TILE || length%4) {
        PyErr_SetString(PyExc_ValueError,"invalid numeric tile");
        return NULL;
    }
    size_t n=(size_t)length/4;
    PyObject *out=PyBytes_FromStringAndSize(NULL,4*length);
    if (!out) return NULL;
    uint8_t *dst=(uint8_t*)PyBytes_AsString(out);
    for (unsigned k=0;k<4;++k) {
        unsigned stride=k?1u<<(k-1):0;
        for (size_t i=0;i<n;++i) {
            uint32_t v=read32(src+4*i);
            if (stride) {
                uint32_t prior=i>=stride ? read32(src+4*(i-stride)):0;
                uint32_t z=v-prior;
                v=(z<<1)^(0u-(z>>31));
            }
            for (unsigned j=0;j<4;++j) dst[i+j*n]=(uint8_t)(v>>(8*j));
        }
        dst+=length;
    }
    return out;
}

#ifdef ACA_FRAME_CODECS
#define ZSTD_STATIC_LINKING_ONLY
#include "_vendor/zstd/zstd.h"

int aca_number_header(const uint8_t *src,size_t n,size_t size,size_t *middle,
                      size_t *source,size_t *count,size_t *length,unsigned *mark) {
    if (n<=17 || n>size) return 0;
    *middle=read32(src);
    *source=read32(src+4);
    *count=read32(src+8);
    *length=read32(src+12);
    *mark=src[16];
    return *middle>4 && *middle<*source && *source<=size && *count<=MAX_ITEMS &&
           *count<=*middle && !!*count==!!*length && *length<n-17 &&
           valid_mark(*mark) && (!*mark || *source==size) && (*mark || *count);
}

static int render(uint8_t *dst,size_t size,size_t middle,const uint8_t *column,
                  size_t count,unsigned mark) {
    NumberCursor numbers={column,count};
    size_t out=0,i=0;
    int previous=0;
    const uint8_t *end=dst+size,*p=end-middle;
    while (p<end) {
        const uint8_t *q;
        if (!mark || !count) {
            q=(const uint8_t*)memchr(p,mark?(int)mark:'0',(size_t)(end-p));
            if (!q)q=end;
        } else {
            q=p;
            while (q<end && *q!=mark && *q!='0')++q;
        }
        size_t span=(size_t)(q-p);
        if (span>size-out) return 0;
        memmove(dst+out,p,span);
        out+=span;
        p=q;
        if (p==end) break;
        if (*p++==mark && mark) {
            if (p==end) return 0;
            int x=*p++;
            if (!((x>=36 && x<=47) || (x>=58 && x<=64))) return 0;
            previous+=x-(x>47?55:45);
            if (previous<1 || previous>63) return 0;
            size_t spaces=(size_t)previous*4;
            if (spaces+1>size-out || dst+out+spaces+1>p)return 0;
            dst[out++]='\n';
            memset(dst+out,' ',spaces);
            out+=spaces;
        } else {
            size_t len=put_number(&numbers,dst+out,(size_t)(p-(dst+out)));
            if (!len)return 0;
            ++i;
            out+=len;
        }
    }
    return i==count && out==size;
}

uint8_t *aca_number_column(const uint8_t *src,size_t length,size_t count) {
    ZSTD_frameHeader h;
    size_t cap=4*count+(count+TILE-1)/TILE;
    if (ZSTD_getFrameHeader(&h,src,length)!=0 || h.frameType!=ZSTD_frame ||
        h.frameContentSize!=cap || h.windowSize>(1u<<25) ||
        ZSTD_findFrameCompressedSize(src,length)!=length) return 0;
    uint8_t *column=(uint8_t*)malloc(cap);
    if (!column) return 0;
    size_t n=ZSTD_decompress(column,cap,src,length);
    if (ZSTD_isError(n) || n!=cap) {free(column);return NULL;}
    return column;
}
int aca_unnotation(uint8_t *dst,size_t size,size_t middle,size_t count,unsigned mark,
                   const uint8_t *column) {
    return render(dst,size,middle,column,count,mark);
}
#endif
