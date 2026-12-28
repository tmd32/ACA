/* MIT, ACA contributors. Bounded byte reconstruction for AC10 templates, AC15 dictionaries, AC16 decimals and AC17 grids. */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define LANES 4096
#define MAX_RAW (64u << 20)
typedef struct { const uint8_t *p; size_t n; } Slice;
typedef struct {
    Slice prefix, sizes, body;
    unsigned mode;
    uint64_t previous;
    Slice *words;
    uint8_t *cache;
    const uint8_t *high;
    unsigned count;
    struct Decimal *grid;
} Column;
typedef struct {
    unsigned first, count, used, fused;
    Slice tail;
} Pattern;

static unsigned le32(const uint8_t *p) {
    return p[0] | (unsigned)p[1]<<8 | (unsigned)p[2]<<16 | (unsigned)p[3]<<24;
}
static int take(Slice *src,size_t n,Slice *dst) {
    if (n>src->n) return 0;
    dst->p=src->p;
    dst->n=n;
    src->p+=n;
    src->n-=n;
    return 1;
}
static int literal(Slice *src,Slice *dst) {
    Slice count;
    return take(src,2,&count) && take(src,count.p[0]+256u*count.p[1],dst);
}
/* A dictionary occupies at most 4 MiB of references per group on a 64-bit host.
   Slice pointers alias the immutable input for the entire call. */
#define MAX_WORDS 262144u
static int dictionary(Column *c,unsigned *budget) {
    Slice h;
    if (!take(&c->sizes,6,&h)) return 0;
    unsigned n=h.p[0]+256u*h.p[1], rows=le32(h.p+2);
    if (!n || n>*budget || rows<n || rows>2000000 ||
        (c->mode==138)!=(n<=256) || rows>c->body.n) return 0;
    size_t extra=c->body.n-rows;
    if (c->mode==138 && extra) return 0;
    if (c->mode==139 && extra!=rows) return 0;
    if (c->mode==140 && (extra%2 || extra/2>rows)) return 0;
    *budget-=n;
    c->count=n;
    c->words=(Slice*)malloc(n*sizeof(Slice));
    if (!c->words) return 0;
    for (unsigned i=0;i<n;i++) {
        unsigned len=0;
        for (unsigned shift=0;;shift+=7) {
            if (!c->sizes.n) return 0;
            unsigned b=*c->sizes.p++;
            c->sizes.n--;
            if (!b || (shift==14 && b>3)) return 0;
            len|=(b&127u)<<shift;
            if (b<128) break;
        }
        c->words[i].n=len;
    }
    for (unsigned i=0;i<n;i++)
        if (!take(&c->sizes,c->words[i].n,&c->words[i])) return 0;
    if (c->sizes.n) return 0;
    c->body.n=rows;
    c->high=c->body.p+rows;
    if (c->mode==140) {
        c->sizes.p=c->high;
        c->sizes.n=extra/2;
        c->high+=extra/2;
    }
    return 1;
}
#include "decimal.h"

static int lane(Slice *src,Column *dst,unsigned *budget,unsigned *features,int level) {
    Slice h;
    if (!take(src,9,&h)) return 0;
    unsigned m=dst->mode=h.p[0], a=le32(h.p+1), b=le32(h.p+5);
    if (!take(src,a,&dst->sizes) || !take(src,b,&dst->body)) return 0;
    if (m==141 || m==142) {
        if (level<2 || (m==142 && level<3)) return 0;
        *features |= 1u<<(m-141);
        return decimal_lane(dst);
    }
    if (m>=138) return m<=140 && budget && dictionary(dst,budget);
    return !(m && a) && m!=128;
}
static int append(uint8_t *out,size_t *pos,size_t size,Slice part) {
    if (part.n>size-*pos) return 0;
    if (part.n<=3) {
        uint8_t *p=out+*pos;
        if (part.n>=1) p[0]=part.p[0];
        if (part.n>=2) p[1]=part.p[1];
        if (part.n>2) p[2]=part.p[2];
    } else if (part.n>=8 && part.n<=16) {
        memcpy(out+*pos,part.p,8);
        memcpy(out+*pos+part.n-8,part.p+part.n-8,8);
    } else if (part.n>16 && part.n<=32) {
        memcpy(out+*pos,part.p,16);
        memcpy(out+*pos+part.n-16,part.p+part.n-16,16);
    } else if (part.n>=4 && part.n<8) {
        memcpy(out+*pos,part.p,4);
        memcpy(out+*pos+part.n-4,part.p+part.n-4,4);
    } else if (part.n) memcpy(out+*pos,part.p,part.n);
    *pos+=part.n;
    return 1;
}
static inline int token(uint8_t *out,size_t *pos,size_t size,Column *col) {
    if (!col->body.n) return 0;
    unsigned i=*col->body.p++;
    col->body.n--;
    if (col->mode==139) i+=256u * *col->high++;
    else if (col->mode==140) {
        if (col->sizes.n) {
            unsigned marker=i==255;
            i+=(*col->sizes.p + 256u * *col->high)*marker;
            col->sizes.p+=marker;
            col->sizes.n-=marker;
            col->high+=marker;
        } else if (i==255) return 0;
    }
    if (i>=col->count) return 0;
    Slice word=col->words[i];
    /* The fused slab ends in 32 bytes of initialized padding. Overlapping
       destination writes are safe while 32 output bytes remain. Later
       fields replace the excess, and success requires an exact final size. */
    if (col->cache && word.n<=32 && size-*pos>=32) {
        memcpy(out+*pos,word.p,32);
        *pos+=word.n;
        return 1;
    }
    return append(out,pos,size,word);
}
static int emit(uint8_t *out,size_t *pos,size_t size,Column *col) {
    if (col->grid) return emit_decimal(out,pos,size,col);
    if (col->mode>=138) return token(out,pos,size,col);
    if (col->mode==137) {
        uint32_t code=0;
        for (unsigned shift=0;;shift+=7) {
            if (shift>28 || !col->body.n) return 0;
            unsigned v=*col->body.p++;
            col->body.n--;
            if (shift==28 && v>=16) return 0;
            code|=(v&127u)<<shift;
            if (v<128)break;
        }
        uint32_t value=(uint32_t)col->previous+((code>>1)^(0u-(code&1u)));
        col->previous=value;
        uint8_t digits[10];
        unsigned len=0;
        do {
            digits[len++]=(uint8_t)('0'+value%10);
            value/=10;
        } while (value);
        if (len>size-*pos)return 0;
        while (len)out[(*pos)++]=digits[--len];
        return 1;
    }
    unsigned n=col->mode & 127u;
    if (!n) {
        unsigned shift=0;
        for (;;) {
            if (shift>21 || !col->sizes.n) return 0;
            unsigned v=*col->sizes.p++;
            col->sizes.n--;
            n|=(v&127u)<<shift;
            if (v<128) break;
            shift+=7;
        }
    }
    Slice value;
    if (n>size-*pos || !take(&col->body,n,&value)) return 0;
    if (col->mode & 128u) {
        /* Only the low n bytes participate. Unsigned wrap includes n=8. */
        uint64_t delta=0;
        for (unsigned j=0;j<n;j++) delta=(delta<<8)|value.p[j];
        uint64_t v=col->previous+=delta;
        for (unsigned j=n;j;j--) {
            out[*pos+j-1]=(uint8_t)v;
            v>>=8;
        }
    } else if (n) memcpy(out+*pos,value.p,n);
    *pos+=n;
    return 1;
}

/* Cache a literal and its value together when a dictionary is heavily reused.
   The allocation cap is per group and independent of the declared row count. */
static void fuse(Column *c,Slice *tail,size_t *room) {
    if (!c->words || c->body.n<c->count*3u) return;
    size_t extra=c->prefix.n+tail->n;
    if (!extra || extra>*room/c->count) return;
    size_t needed=extra*c->count;
    for (unsigned j=0;j<c->count;j++) {
        if (c->words[j].n>*room-needed) return;
        needed+=c->words[j].n;
    }
    if (*room-needed<32) return;
    uint8_t *p=(uint8_t*)malloc(needed+32);
    if (!p) return;
    c->cache=p;
    *room-=needed+32;
    memset(p+needed,0,32);
    for (unsigned j=0;j<c->count;j++) {
        Slice *word=&c->words[j];
        if (c->prefix.n) memcpy(p,c->prefix.p,c->prefix.n);
        if (word->n) memcpy(p+c->prefix.n,word->p,word->n);
        if (tail->n) memcpy(p+c->prefix.n+word->n,tail->p,tail->n);
        word->p=p;
        word->n+=extra;
        p+=word->n;
    }
    c->prefix.n=tail->n=0;
}

typedef struct { uint32_t start,length; } RowSpan;
typedef struct {
    RowSpan *spans;
    unsigned count,used;
    DecimalVector references;
} History;

/* Index ordinary rows only. The event stream bounds the allocation before
   any reference can be read. Reordered and reversed runs use the same path. */
static int row_history(Slice *src, Slice sequence, History *history) {
    Slice h,body;
    if (!take(src,9,&h) || !take(src,le32(h.p+5),&body)) return 0;
    unsigned count=le32(h.p),mode=h.p[4],seen=0,n=0;
    for (size_t i=0;i<sequence.n;i++) {
        unsigned k=sequence.p[i];
        if (k==255) seen++;
        else if (k) n++;
    }
    if (seen!=count || seen+n>2000000u) return 0;
    if (!count) return !mode && !body.n;
    if (!n || !decimal_vector(&history->references,mode,body,count)) return 0;
    history->count=n;
    history->spans=(RowSpan*)malloc(n*sizeof(RowSpan));
    return history->spans!=NULL;
}
static int copy_row(uint8_t *out,size_t *pos,size_t size,History *history) {
    int64_t id;
    if (!decimal_next(&history->references,&id) || id<0 || id>=history->used) return 0;
    RowSpan span=history->spans[(size_t)id];
    if (span.length>size-*pos) return 0;
    memcpy(out+*pos,out+span.start,span.length);
    *pos+=span.length;
    return 1;
}

static int decode(Slice src,uint8_t *out,size_t size,Column *columns,int values,History *history) {
    unsigned budget=MAX_WORDS, features=0;
    size_t room=2u<<20;
    Slice head, seq;
    Pattern patterns[256]={0};
    if (!take(&src,6,&head)) return 0;
    if (values==3) {
        if (head.p[0]!='G' || head.p[1]==255) return 0;
    } else if (head.p[0]!='J' && (values || head.p[0]!='R')) return 0;
    unsigned tables=head.p[1], length=le32(head.p+2);
    if (!tables || !length || length>size || length>4000001 ||
        !take(&src,length,&seq)) return 0;
    if (values==3 && !row_history(&src,seq,history)) return 0;
    if (!lane(&src,&columns[0],NULL,NULL,0)) return 0;
    unsigned total=1;
    for (unsigned i=1;i<=tables;i++) {
        Slice count;
        if (!take(&src,1,&count))return 0;
        unsigned n=count.p[0];
        if (!n || n>128 || total+n>LANES)return 0;
        patterns[i].first=total;
        patterns[i].count=n;
        for (unsigned j=0;j<n;j++) {
            Column *c=&columns[total++];
            if (!literal(&src,&c->prefix) || !lane(&src,c,values ? &budget : NULL,
                &features,values))return 0;
        }
        if (!literal(&src,&patterns[i].tail))return 0;
        if (values) {
            Slice empty={0};
            patterns[i].fused=1;
            for (unsigned j=0;j<n;j++) {
                Column *c=&columns[patterns[i].first+j];
                fuse(c,j+1<n ? &empty : &patterns[i].tail,&room);
                if (!c->cache) patterns[i].fused=0;
            }
            if (n==2 && columns[total-2].grid && columns[total-1].grid)
                patterns[i].fused=2;
        }
    }
    if (src.n || (values==1 && budget==MAX_WORDS) || (values==2 && !(features&1)) ||
        (values==3 && !history->spans && !(features&2))) return 0;
    size_t pos=0;
    for (unsigned i=0;i<length;i++) {
        unsigned k=seq.p[i];
        size_t before=pos;
        if (k==255 && history->spans) {
            if (!copy_row(out,&pos,size,history)) return 0;
            continue;
        }
        if (k>tables)return 0;
        if (!k) {
            if (!emit(out,&pos,size,columns))return 0;
        } else {
            Pattern *p=&patterns[k];
            p->used=1;
            if (p->fused==2) {
                Column *c=&columns[p->first];
                if (!append(out,&pos,size,c[0].prefix) || !emit_decimal(out,&pos,size,&c[0]) ||
                    !append(out,&pos,size,c[1].prefix) || !emit_decimal(out,&pos,size,&c[1])) return 0;
            } else if (p->fused) {
                for (unsigned j=0;j<p->count;j++)
                    if (!token(out,&pos,size,&columns[p->first+j])) return 0;
            } else for (unsigned j=0;j<p->count;j++) {
                Column *c=&columns[p->first+j];
                if (c->prefix.n && !append(out,&pos,size,c->prefix))return 0;
                if (!emit(out,&pos,size,c))return 0;
            }
            if (!append(out,&pos,size,p->tail))return 0;
            if (history->spans) {
                if (history->used>=history->count) return 0;
                RowSpan *item=&history->spans[history->used++];
                item->start=(uint32_t)before;
                item->length=(uint32_t)(pos-before);
            }
        }
        if (pos==before)return 0;
    }
    if (pos!=size || history->references.left || history->references.extra.n ||
        history->count!=history->used) return 0;
    for (unsigned j=1;j<=tables;j++) if (!patterns[j].used)return 0;
    for (unsigned i=0;i<total;i++) {
        if (columns[i].sizes.n || columns[i].body.n) return 0;
        if (columns[i].grid && !decimal_done(columns[i].grid)) return 0;
    }
    return 1;
}

static PyObject *restore(PyObject *args, int values) {
    const uint8_t *src;
    Py_ssize_t n;
    int size;
    if (!PyArg_ParseTuple(args,"y#i",&src,&n,&size))return NULL;
    if (!PyBytes_Check(PyTuple_GetItem(args,0)) || size<1 || (unsigned)size>MAX_RAW ||
        n<6 || n>2*MAX_RAW || n>2*size+65536) {
        PyErr_SetString(PyExc_ValueError,"invalid template bounds");
        return NULL;
    }
    Column *columns=(Column*)calloc(LANES,sizeof(Column));
    if (!columns)return PyErr_NoMemory();
    PyObject *ret=PyBytes_FromStringAndSize(NULL,size);
    if (!ret) {free(columns);return NULL;}
    uint8_t *out=(uint8_t*)PyBytes_AsString(ret);
    Slice input={src,(size_t)n};
    int ok;
    Py_BEGIN_ALLOW_THREADS
    History history={0};
    ok=decode(input,out,(size_t)size,columns,values,&history);
    free(history.spans);
    if (values) {
        for (unsigned i=1;i<LANES;i++) {
            if (columns[i].grid) free(columns[i].grid);
            if (columns[i].words) free(columns[i].words);
            if (columns[i].cache) free(columns[i].cache);
        }
    }
    free(columns);
    Py_END_ALLOW_THREADS
    if (!ok) {
        Py_DECREF(ret);
        PyErr_SetString(PyExc_ValueError,"invalid template stream");
        return NULL;
    }
    return ret;
}

PyObject *aca_untemplate(PyObject *self, PyObject *args) {
    return restore(args,0);
}

PyObject *aca_unvalues(PyObject *self, PyObject *args) {
    return restore(args,1);
}

PyObject *aca_undecimals(PyObject *self, PyObject *args) {
    return restore(args,2);
}

PyObject *aca_ungrids(PyObject *self, PyObject *args) {
    return restore(args,3);
}
