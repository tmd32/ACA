/* MIT. Bounded inverse for partitioned text columns. No allocations per row. */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define TABLE_MAX (8u<<20)
#define SPARSE 0x82u
#define MAX_DECIMAL INT64_C(999999999999999999)
typedef struct { const uint8_t *p; size_t n; } Field;
typedef struct Column {
    const uint8_t *p, *end;
    Field value, token, *dict;
    int32_t *history;
    unsigned history_bits;
    uint32_t escapes, used;
    int64_t last, prev, current, slope, offset;
    const struct Column *source;
    uint32_t unit;
    uint32_t count, index;
    unsigned type, arg, pad, precision, order, planes, quoted;
} Column;

static uint32_t le32(const uint8_t *p) {
    return (uint32_t)p[0] | (uint32_t)p[1]<<8 | (uint32_t)p[2]<<16 | (uint32_t)p[3]<<24;
}
static int init_col(Column *c, unsigned mode, unsigned arg, const uint8_t *p,
                    size_t len, uint32_t count, Column *base, unsigned index) {
    c->type=mode; c->arg=arg;
    c->p=p; c->end=p+len; c->count=count;
    if (mode==0) return !arg;
    if (mode==1 || mode==2) {
        c->value.p=p;
        c->value.n=mode==2?len:len/count;
        return !arg && (mode==2 || len%count==0);
    }
    if (mode==3) {
        if (len<=count) return 0;
        c->dict=(Field*)calloc(arg+1,sizeof(Field));
        if (!c->dict) return 0;
        const uint8_t *stop=p+len-count;
        for (unsigned i=0;i<=arg;++i) {
            const uint8_t *q=(const uint8_t*)memchr(p,0,(size_t)(stop-p));
            if (!q) return 0;
            c->dict[i].p=p;
            c->dict[i].n=(size_t)(q-p);
            p=q+1;
        }
        c->p=p;
        return p==stop;
    }
    c->unit=1;
    if (mode==7) {
        if (len<6) return 0;
        c->unit=le32(p);
        unsigned j=p[4], bits=p[5];
        if (!c->unit || c->unit>(1u<<30) || j>=index || base[j].type>=4 ||
            bits<4 || bits>16 || (2u<<bits)>count) return 0;
        c->source=base+j;
        c->history_bits=bits;
        /* At most half a slot per bounded field, or 6 MiB in total. */
        c->history=(int32_t*)calloc((size_t)1<<bits,sizeof(int32_t));
        if (!c->history)return 0;
        p+=6;len-=6;
    } else if (mode==5 || mode==6) {
        size_t header=mode==5?4:17;
        if (len<header) return 0;
        c->unit=le32(p);
        if (c->unit<(mode==5?2u:1u) || c->unit>(1u<<30))return 0;
        if (mode==6) {
            unsigned j=p[4];
            if (j>=index || base[j].type<4) return 0;
            c->source=base+j;
            uint32_t k=le32(p+5);
            uint64_t b=le32(p+9)|((uint64_t)le32(p+13)<<32);
            c->slope=(k>>31)?-1-(int64_t)(~k):(int64_t)k;
            c->offset=(b>>63)?-1-(int64_t)(~b):(int64_t)b;
            if (c->slope< -(1<<22) || c->slope>(1<<22) ||
                c->offset< -(INT64_C(1)<<48) || c->offset>(INT64_C(1)<<48)) return 0;
        }
        p+=header;len-=header;
    } else if (mode!=4)return 0;
    if (len<6)return 0;
    c->pad=p[0]&127; c->quoted=p[0]>>7; c->precision=p[1];
    c->order=p[2]; c->planes=p[3];
    size_t missing=p[4]+256u*p[5];
    if (c->pad+c->precision>18 || c->precision>17 ||
        (c->precision ? (arg!=44 && arg!=46) : arg!=0) ||
        c->order>2 || (mode==7 && c->order) || missing>128 || 6+missing>len)return 0;
    size_t body=len-6-missing;
    if (c->planes==SPARSE) {
        if (body<=count || body>3u*count || (body-count)%2) return 0;
        c->escapes=(uint32_t)((body-count)/2);
    } else if (!c->planes || c->planes>8 || (size_t)count*c->planes!=body) return 0;
    c->value.p=p+6; c->value.n=missing;
    c->p=p+6+missing;
    return 1;
}

static unsigned slot(Field token, unsigned bits) {
    uint32_t key=0;
    for (size_t j=token.n>16?token.n-16:0;j<token.n;++j)
        key=key*31u+token.p[j];
    return (key*UINT32_C(2654435761))>>(32-bits);
}

static int decimal(Column *c, Field *val, uint8_t *finish) {
    const uint8_t *source=c->p+c->index++;
    uint64_t code=source[0];
    if (c->planes==2) code|=(uint64_t)source[c->count]<<8;
    else if (c->planes==SPARSE) {
        if (code==255) {
            if (c->used>=c->escapes) return 0;
            const uint8_t *extra=c->p+c->count+c->used++;
            code+=extra[0]+256u*extra[c->escapes];
            if (code>65535)return 0;
        }
    } else if (c->planes>2) {
        for (unsigned i=1;i<c->planes;++i) code|=(uint64_t)source[i*c->count]<<(8*i);
    }
    if (!code) { c->current=0;*val=c->value;return 1; }
    if (code>UINT64_C(7999999999999999993)) return 0;
    int64_t v=(int64_t)(code>>1);
    if (!(code&1)) v=-v;
    if (c->order==1) v+=c->last;
    if (c->order==2) v+=2*c->last-c->prev;
    if (v>MAX_DECIMAL || v< -MAX_DECIMAL)return 0;
    c->prev=c->last;c->last=v;
    if (c->history) {
        unsigned j=slot(c->source->token,c->history_bits);
        v+=c->history[j];
        if (v< -INT32_MAX || v>INT32_MAX) return 0;
        c->history[j]=(int32_t)v;
    } else if (c->source) {
        int64_t base=c->source->current;
        if (base< -INT32_MAX || base>INT32_MAX)return 0;
        /* Fixed-point floor division, also for negative predictions. */
        int64_t scaled=base*c->slope+c->offset;
        v+=scaled<0?-((-scaled+16383)/16384):scaled/16384;
    }
    c->current=v;
    if (c->unit!=1) {
        int64_t bound=MAX_DECIMAL/c->unit;
        if (v>bound || v< -bound)return 0;
        v*=c->unit;
    } else if (v>MAX_DECIMAL || v< -MAX_DECIMAL)return 0;
    uint64_t x=(uint64_t)(v<0?-v:v);
    uint8_t *at=finish;
    if (c->quoted) *--at='"';
    for (unsigned i=0;i<c->precision;++i) {
        *--at=(uint8_t)('0'+x%10); x/=10;
    }
    if (c->precision)*--at=(uint8_t)c->arg;
    unsigned k=0;
    do {
        *--at=(uint8_t)('0'+x%10); x/=10; ++k;
    } while (x);
    if (k+c->precision>18 || (c->pad && k>c->pad)) return 0;
    while (k<c->pad) {*--at='0';++k;}
    if (v<0)*--at='-';
    if (c->quoted) *--at='"';
    val->p=at;val->n=(size_t)(finish-at);
    return 1;
}

static int row(Column *cols, unsigned width, unsigned sep, unsigned cr,
               uint8_t **dst, const uint8_t *limit) {
    uint8_t *out=*dst;
    uint8_t numeral[24];
    for (unsigned i=0;i<width;++i) {
        Column *c=&cols[i];
        Field v;
        switch (c->type) {
        case 0: {
            const uint8_t *q=(const uint8_t*)memchr(c->p,0,(size_t)(c->end-c->p));
            if (!q)return 0;
            v.p=c->p;v.n=(size_t)(q-c->p);c->p=q+1;
            break;
        }
        case 1: v=c->value;c->value.p+=v.n;break;
        case 2: v=c->value;break;
        case 3: {
            unsigned index=*c->p++;
            if (index>c->arg) return 0;
            v=c->dict[index];break;
        }
        default:
            if (!decimal(c,&v,numeral+sizeof(numeral)))return 0;
        }
        if (c->type<4) c->token=v;
        if (v.n+(sep!=0)>(size_t)(limit-out))return 0;
        if (v.n) {memcpy(out,v.p,v.n);out+=v.n;}
        if (sep) *out++=(uint8_t)sep;
    }
    if (sep) out[-1]=cr?13:10;
    if (cr) {
        if (out==limit) return 0;
        *out++=10;
    }
    *dst=out;
    return 1;
}

static int unpack_table(const uint8_t *src, size_t length, uint8_t *out, size_t size) {
    const uint8_t *end=src+length;
    const uint8_t *limit=out+size;
    unsigned sep=src[0],cr=src[1],width=src[2],parts=src[3];
    uint32_t rows=le32(src+4),bytes=le32(src+8);
    /* Zero separator concatenates literal/key and scalar spans, with no added EOL. */
    if ((sep!=0 && sep!=9 && sep!=31 && sep!=44 && sep!=59 && sep!=124) ||
        (!sep && (cr || width<5 || !(width&1))) ||
        cr>1 || width<2 || width>64 || !parts || parts>32 || !rows || rows>524288 ||
        rows*width>(3u<<20) || rows*(width+cr)>size || bytes<rows || bytes>length-12) return 0;
    const uint8_t *p=src+12,*stop=p+bytes;
    uint32_t counts[32]={0},n=0;
    /* Count all occurrences first. Fixed-width cursors then have exact bounds. */
    while (p<stop) {
        unsigned group=*p++;
        if (group==255) {
            if (stop-p<4) return 0;
            uint32_t len=le32(p);p+=4;
            if (!len || len>(size_t)(stop-p)) return 0;
            p+=len;
        } else {
            if (group>=parts || ++n>rows)return 0;
            ++counts[group];
        }
    }
    if (n!=rows)return 0;
    Column *cols=(Column*)calloc(parts*width,sizeof(Column));
    if (!cols)return 0;
    int ok=0;
    for (unsigned i=0;i<parts*width;++i) {
        if (!counts[i/width] || end-p<6)goto done;
        size_t len=le32(p+2);
        if (len>(size_t)(end-p)-6 || !init_col(&cols[i],p[0],p[1],p+6,len,counts[i/width],cols+(i/width)*width,i%width))goto done;
        p+=6+len;
    }
    if (p!=end)goto done;
    p=src+12;
    while (p<stop) {
        unsigned group=*p++;
        if (group==255) {
            uint32_t len=le32(p);p+=4;
            if (len>(size_t)(limit-out)) goto done;
            memcpy(out,p,len);out+=len;p+=len;
        } else if (!row(cols+group*width,width,sep,cr,&out,limit))goto done;
    }
    if (out!=limit)goto done;
    for (unsigned i=0;i<parts*width;++i) {
        if (!cols[i].type && cols[i].p!=cols[i].end) goto done;
        if (cols[i].used!=cols[i].escapes) goto done;
    }
    ok=1;
done:
    for(unsigned i=0;i<parts*width;++i) {
        free(cols[i].dict);
        free(cols[i].history);
    }
    free(cols);
    return ok;
}

PyObject *aca_untable(PyObject *self,PyObject *args) {
    const uint8_t *src;Py_ssize_t n,size;
    if(!PyArg_ParseTuple(args,"y#n:untable",&src,&n,&size))return NULL;
    if(!PyBytes_Check(PyTuple_GetItem(args,0)) || size<1 || size>TABLE_MAX ||
            n<=12 || n>size*2+16384) {
        PyErr_SetString(PyExc_ValueError,"Invalid table size");
        return NULL;
    }
    PyObject *result=PyBytes_FromStringAndSize(NULL,size);
    if(!result)return NULL;
    uint8_t *dst=(uint8_t*)PyBytes_AsString(result);
    int valid;
    Py_BEGIN_ALLOW_THREADS
    valid=unpack_table(src,(size_t)n,dst,(size_t)size);
    Py_END_ALLOW_THREADS
    if (!valid) {
        Py_DECREF(result);
        PyErr_SetString(PyExc_ValueError,"Invalid table data");
        return NULL;
    }
    return result;
}
