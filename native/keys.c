/* MIT. ACA contributors. AC11 scalar key streams. */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define MB (1u << 20)
typedef struct {
    const uint8_t *s;
    size_t n;
} Range;
typedef struct {
    Range prefix;
    uint8_t col, quote, used;
} Key;

static uint32_t le32(const uint8_t *p) {
    return p[0] | (unsigned)p[1]<<8 | (unsigned)p[2]<<16 | (unsigned)p[3]<<24;
}
static int pull(Range *r,size_t n,Range *out) {
    if (n>r->n) return 0;
    out->s=r->s;
    out->n=n;
    r->s+=n;
    r->n-=n;
    return 1;
}
/* The window persists across scalar delimiters. The length field's high
   bit identifies the encoding. No page selector may contain a zero byte. */
static int widen(const uint8_t *p, const uint8_t *end, unsigned *page,
                 uint8_t *out, size_t cap, size_t *written) {
    size_t n=0;
    unsigned prev=*page;
    while (p<end) {
        unsigned v=*p++;
        if (v>=32 && v<128) {
            if (n==cap)return 0;
            out[n++]=(uint8_t)v;
            continue;
        }
        if (v<32) {
            unsigned next=v;
            if (v==31) {
                if (end-p<3)return 0;
                next=(p[0]-1u)*255u+p[1]-1u;
                if (next<256)return 0;
                p+=2;
            } else if (v==30) {
                if (end-p<2 || *p<30)return 0;
                next=*p++;
            }
            if (next==prev || next>0x21ff || (next>=0x1b0 && next<0x1c0) ||
                p==end || *p<128)return 0;
            prev=next;
            v=*p++;
        }
        if (!prev)return 0;
        unsigned cp=(prev<<7)+(v&127);
        if (cp<0x800) {
            if (cap-n<2)return 0;
            out[n++]=(uint8_t)(0xc0|(cp>>6));
        } else {
            if (cp<0x10000) {
                if (cap-n<3)return 0;
                out[n++]=(uint8_t)(0xe0|(cp>>12));
            } else {
                if (cap-n<4)return 0;
                out[n++]=(uint8_t)(0xf0|(cp>>18));
                out[n++]=(uint8_t)(0x80|((cp>>12)&63));
            }
            out[n++]=(uint8_t)(0x80|((cp>>6)&63));
        }
        out[n++]=(uint8_t)(0x80|(cp&63));
    }
    *written=n;
    *page=prev;
    return 1;
}
static int decode(Range src,uint8_t *out,size_t cap) {
    Range fields, part, columns[255];
    Key keys[256]={0};
    unsigned pages[255];
    if (!pull(&src,6,&part))return 0;
    unsigned total=part.s[0],count=part.s[1];
    size_t n=le32(part.s+2);
    if (!count || count>total || n<2 || n>2*cap)return 0;
    for (unsigned i=1;i<=total;i++){
        if (!pull(&src,4,&part))return 0;
        Key *k=&keys[i];
        k->col=part.s[0];
        k->quote=part.s[1];
        unsigned len=part.s[2]+256u*part.s[3];
        if (k->col>=count || k->quote>1 || !len || len>512 ||
            !pull(&src,len,&k->prefix)) return 0;
    }
    if (!pull(&src,n,&fields))return 0;
    for (unsigned i=0;i<count;i++) {
        if (!pull(&src,4,&part))return 0;
        unsigned len=le32(part.s);
        pages[i]=(len>>31)?0:~0u;
        len&=0x7fffffff;
        if (!len || !pull(&src,len,&columns[i]))return 0;
    }
    if (src.n)return 0;
    size_t remain=cap;
    unsigned used=0;
    while (fields.n) {
        const uint8_t *end=(const uint8_t *)memchr(fields.s,0,fields.n);
        size_t len=end?(size_t)(end-fields.s):fields.n;
        if (len>remain)return 0;
        memcpy(out,fields.s,len);
        out+=len; remain-=len;
        if (!end)break;
        if (!remain || fields.n-len<2)return 0;
        unsigned id=end[1];
        fields.s=end+2; fields.n-=len+2;
        if (!id) {
            *out++=0;
            --remain;
            continue;
        }
        if (id>total || ++used>2000000)return 0;
        Key *key=&keys[id];
        key->used=1;
        Range *col=&columns[key->col];
        if (!col->n)return 0;
        const uint8_t *stop=(const uint8_t *)memchr(col->s,0,col->n);
        if (!stop)return 0;
        size_t size=(size_t)(stop-col->s);
        size_t fixed=key->prefix.n+key->quote, amount=size;
        if (fixed>remain)return 0;
        memcpy(out,key->prefix.s,key->prefix.n);
        if (pages[key->col]==~0u) {
            if (size>remain-fixed)return 0;
            memcpy(out+key->prefix.n,col->s,size);
        } else if (!widen(col->s,stop,&pages[key->col],out+key->prefix.n,
                           remain-fixed,&amount))return 0;
        size_t wrote=fixed+amount;
        if (key->quote)out[wrote-1]='"';
        col->s=stop+1; col->n-=size+1;
        out+=wrote; remain-=wrote;
    }
    if (remain)return 0;
    for (unsigned i=1;i<=total;i++)if (!keys[i].used)return 0;
    for (unsigned i=0;i<count;i++)if (columns[i].n)return 0;
    return 1;
}
PyObject *aca_unkeys(PyObject *self,PyObject *args) {
    const uint8_t *src;
    Py_ssize_t n;
    int size;
    if (!PyArg_ParseTuple(args,"y#i",&src,&n,&size))return NULL;
    if (!PyBytes_Check(PyTuple_GetItem(args,0)) || size<1 || size>(64<<20) ||
        n<6 || n>128*MB || n>2*size+256*(512+8)) {
        PyErr_SetString(PyExc_ValueError,"invalid key stream size");
        return NULL;
    }
    PyObject *ret=PyBytes_FromStringAndSize(NULL,size);
    if (!ret)return NULL;
    Range input={src,(size_t)n};
    uint8_t *out=(uint8_t*)PyBytes_AsString(ret);
    int ok;
    Py_BEGIN_ALLOW_THREADS
    ok=decode(input,out,(size_t)size);
    Py_END_ALLOW_THREADS
    if (!ok) {
        Py_DECREF(ret);
        PyErr_SetString(PyExc_ValueError,"invalid key streams");
        return NULL;
    }
    return ret;
}

/* Encoder only. Sample the same five windows as distant._landmarks. */
PyObject *aca_landmarks(PyObject *self,PyObject *args) {
    const uint8_t *src;
    Py_ssize_t length;
    if (!PyArg_ParseTuple(args,"y#",&src,&length))return NULL;
    if (!PyBytes_Check(PyTuple_GetItem(args,0)) || length<8 || length>MB) {
        PyErr_SetString(PyExc_ValueError,"invalid landmark inputs");
        return NULL;
    }
    const size_t n=(size_t)length, window=4096;
    uint64_t best[16];
    memset(best,255,sizeof(best));
    Py_BEGIN_ALLOW_THREADS
    unsigned windows=n<=5*window?1:5;
    for (unsigned j=0;j<windows;j++) {
        size_t start=windows==1?0:(n-window)*j/4;
        size_t end=windows==1?n:start+window;
        uint64_t v=0;
        for (size_t i=start;i<start+7;i++)v=(v<<8)|src[i];
        for (size_t i=start+7;i<end;i++) {
            v=(v<<8)|src[i];
            if (!((v^(v>>8))&UINT64_C(0x00ffffffffffffff)))continue;
            uint64_t h=(v^(v>>29))*UINT64_C(0x9e3779b185ebca87);
            unsigned slot=(unsigned)(h>>60);
            if (h<best[slot])best[slot]=h;
        }
    }
    Py_END_ALLOW_THREADS
    uint8_t out[128];
    for (unsigned i=0;i<16;i++)for (unsigned j=0;j<8;j++)
        out[8*i+j]=(uint8_t)(best[i]>>(j*8));
    return PyBytes_FromStringAndSize((const char *)out,128);
}

/* The intermediate word stream is at the tail of the eventual result.
   Copy just the field table, then move literals left. Check every replacement
   against both the remaining input and the output limit before writing. */
typedef struct {
    uint16_t prefix,tail;
    uint32_t offset,pos,limit;
} Element;
int aca_untagged(uint8_t *base,size_t raw,size_t length) {
    if (length<2 || length>=raw || raw>128*MB)return 0;
    const uint8_t *input=base+raw-length;
    unsigned mark=input[0],count=input[1];
    if (!count || count>60)return 0;
    Element entries[60];
    size_t pos=2;
    for (unsigned i=0;i<count;i++) {
        if (length-pos<8)return 0;
        Element *q=entries+i;
        const uint8_t *p=input+pos;
        q->prefix=(uint16_t)(p[0]+p[1]*256u);
        q->tail=(uint16_t)(p[2]+p[3]*256u);
        uint32_t n=le32(p+4);
        pos+=8;
        if (!q->prefix || q->prefix>360 || !q->tail || q->tail>68 || !n ||
            n>8*MB || n+q->prefix+q->tail>length-pos)return 0;
        q->offset=(uint32_t)pos;
        pos+=q->prefix+q->tail;
        q->pos=(uint32_t)pos;
        pos+=n;
        if (pos>8*MB)return 0;
        q->limit=(uint32_t)pos;
    }
    uint8_t *meta=(uint8_t *)malloc(pos);
    if (!meta)return 0;
    memcpy(meta,input,pos);
    const uint8_t *p=input+pos,*end=base+raw;
    uint8_t *out=base;
    int ok=0;
    while (p<end) {
        const uint8_t *next=(const uint8_t *)memchr(p,mark,(size_t)(end-p));
        size_t n=(size_t)((next?next:end)-p);
        if (n)memmove(out,p,n);
        p+=n;out+=n;
        if (!next)break;
        if (end-p<2 || p[1]<35 || (unsigned)p[1]-35>=count)goto done;
        Element *q=entries+(p[1]-35);
        p+=2;
        const uint8_t *sep=(const uint8_t *)memchr(meta+q->pos,mark,q->limit-q->pos);
        if (!sep)goto done;
        size_t v=(size_t)(sep-(meta+q->pos));
        if (q->prefix+v+q->tail>(size_t)(p-out))goto done;
        const uint8_t *pair=meta+q->offset;
        memcpy(out,pair,q->prefix);
        memcpy(out+q->prefix,meta+q->pos,v);
        memcpy(out+q->prefix+v,pair+q->prefix,q->tail);
        out+=q->prefix+v+q->tail;
        q->pos+=(uint32_t)v+1;
    }
    if (out!=end)goto done;
    for (unsigned i=0;i<count;i++)if (entries[i].pos!=entries[i].limit)goto done;
    ok=1;
done:
    free(meta);
    return ok;
}
