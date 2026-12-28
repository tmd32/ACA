/* MIT. ACA contributors. Bounded AC11, AC13 and AC14 row and index reconstruction.
   See aca/relational.py for the portable decoder. No SQLite runtime. */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define RAW_LIMIT (8u<<20)
#define MAX_ROWS 1000000u
#define MAX_BASES 300000u
#define INDEX 32u
#define TIGHT 64u
#define REVERSE 128u
#define MAX_COL 31u
#define MAX_MAPPING 8u
/* The largest allowed serial tag is 127 (57 bytes of payload). */
#define MAX_FIELD 57u
typedef struct { const uint8_t *p; size_t n; } Slice;
typedef struct { uint32_t id, offset; } Base;
typedef struct {
    Slice types,values;
    /* Only nonempty entries of at least two bytes are cached. Since the
       whole stream fits 24 bits of addressing, use offset:24 and tag:8. */
    uint32_t last,by_key[128];
    uint8_t recent[128],mode;
} Col;

static uint32_t le32(const uint8_t *p) {
    return p[0] | (unsigned)p[1]<<8 | (unsigned)p[2]<<16 | (unsigned)p[3]<<24;
}
static unsigned be16(const uint8_t *p) { return (unsigned)p[0]*256+p[1]; }
static int child(Slice *src,Slice *dest) {
    if (src->n<4)return 0;
    size_t n=le32(src->p);
    if (n>src->n-4)return 0;
    dest->p=src->p+4;dest->n=n;
    src->p+=4+n;src->n-=4+n;
    return 1;
}
static int take(Slice *src,uint8_t *out,size_t n) {
    if (n>src->n)return 0;
    if (n)memcpy(out,src->p,n);
    src->p+=n;src->n-=n;
    return 1;
}
static int number(Slice *src,uint32_t *ret) {
    uint32_t num=0;
    for (unsigned shift=0;shift<=28;shift+=7) {
        if (!src->n)return 0;
        unsigned c=*src->p++;src->n--;
        if ((shift==28 && c>=16) || (!c && shift))return 0;
        num|=(c&127u)<<shift;
        if (c<128) {*ret=num;return 1;}
    }
    return 0;
}
static int64_t unzig(uint32_t v) {
    return (v&1u)?-1-(int64_t)(v>>1):(int64_t)(v>>1);
}
static unsigned var(uint8_t *p,unsigned n) {
    if (n<128) {p[0]=(uint8_t)n;return 1;}
    unsigned k=n<16384u?2:n<2097152u?3:n<268435456u?4:5;
    p[k-1]=(uint8_t)(n&127u);
    for (unsigned i=k-1;i;) {
        n>>=7;p[--i]=(uint8_t)(128u|(n&127u));
    }
    return k;
}
static unsigned width(unsigned tag) {
    static const unsigned lens[12]={0,1,2,3,4,6,8,8,0,0,0,0};
    return tag>=12?(tag-12)/2:lens[tag];
}
/* A field has MAX_FIELD bytes of scratch space. A compact integer may
   tentatively write one byte even when its serial type has no payload.
   Advancing pos only for actual bytes keeps the unused byte out of output. */
static int fields(const uint8_t *start,Col *cols,unsigned k,uint8_t *types,
                  uint8_t *body,unsigned *length,int predict) {
    unsigned key=128, pos=0;
    for (unsigned j=0;j<k;j++) {
        Col *col=cols+j;
        if (!col->types.n)return 0;
        unsigned t=*col->types.p++;
        col->types.n--;
        if (col->mode) {
            /* AC14. Codes 0..253 are immediate. 254 is SQL NULL and does
               not change the predictor. 255 carries a canonical extension.
               Both zigzag and addition wrap in the unsigned 32-bit domain. */
            if (t==254) {types[j]=0;key=128;continue;}
            uint32_t code=t;
            if (t==255) {
                if (!number(&col->values,&code) || code>UINT32_MAX-254u)return 0;
                code+=254u;
            }
            uint32_t v=col->last+((code>>1)^(0u-(code&1u)));
            if (col->mode==1)col->last=v;
            if (v<128) {
                key=v;
                types[j]=(uint8_t)(v<2?8+v:1);
                body[pos]=(uint8_t)v;pos+=(v>=2);
            } else {
                key=128;
                unsigned len=v+128u<256u?1:v+32768u<65536u?2:v+8388608u<16777216u?3:4;
                types[j]=(uint8_t)len;
                if (len==4)body[pos++]=(uint8_t)(v>>24);
                if (len>=3)body[pos++]=(uint8_t)(v>>16);
                if (len>=2)body[pos++]=(uint8_t)(v>>8);
                body[pos++]=(uint8_t)v;
            }
            continue;
        }
        if (predict && t==9) {
            if (key>=128 || !col->recent[key])return 0;
            t=col->recent[key];
        }
        if (t>=128) {
            if (predict && key<128)col->recent[key]=(uint8_t)t;
            key=t-128;
            types[j]=(uint8_t)(key<2?8+key:1);
            body[pos]=(uint8_t)key;pos+=(key>=2);
            continue;
        }
        unsigned n;
        uint32_t cached;
        if (t==10 || t==11) {
            cached=t==10?col->last:key<128?col->by_key[key]:0;
            if (!cached)return 0;
            t=cached&255u;
            n=width(t);
            memcpy(body+pos,start+(cached>>8),n);
        } else {
            n=width(t);
            cached=((uint32_t)(col->values.p-start)<<8) | t;
            if (!take(&col->values,body+pos,n))return 0;
        }
        types[j]=(uint8_t)t;
        if (n>=2) {
            col->last=cached;
            if (key<128) {
                col->by_key[key]=cached;
                if (predict)col->recent[key]=11;
            }
        }
        pos+=n;
        key=128;
    }
    *length=pos;
    return 1;
}
/* Reference cells always draw from an already verified table. Write the
   varint, serial types, value prefix and rowid once in their final positions. */
static unsigned write_link(uint8_t *out,size_t room,const uint8_t *original,
                           uint32_t v,unsigned k) {
    unsigned n=original[-1]-1;
    if (k<2 || n<k-1)return 0;
    unsigned len=0;
    if (k==3)len=width(original[0])+width(original[1]);
    else for (unsigned j=0;j<k-1;++j)len+=width(original[j]);
    unsigned size=v<2?0:v<128?1:v<32768?2:v<8388608?3:4;
    unsigned payload=len+size+k+1;
    unsigned head=1+(payload>=128);
    if (head+payload>room)return 0;
    if (head==2)*out++=(uint8_t)(128u|(payload>>7));
    *out++=(uint8_t)(payload&127);
    *out++=(uint8_t)(k+1);
    if (k==3)memcpy(out,original,2);
    else memcpy(out,original,k-1);
    out[k-1]=(uint8_t)(size?size:8+v);
    out+=k;
    if (len==3)memcpy(out,original+n,3);
    else if (len)memcpy(out,original+n,len);
    if (size==3) {
        out[len]=(uint8_t)(v>>16);
        out[len+1]=(uint8_t)(v>>8);
        out[len+2]=(uint8_t)v;
    } else for (unsigned j=size;j;) {out[len+--j]=(uint8_t)v;v>>=8;}
    return head+payload;
}

/* Copy only the requested fields from a complete, earlier table cell.
   An index may repeat a column or request a different order. */
static unsigned write_mapped(uint8_t *out,size_t room,const uint8_t *original,
                             uint32_t id,unsigned k,const uint8_t *mapping) {
    unsigned n=original[-1]-1;
    unsigned offsets[MAX_COL+1];
    uint8_t packed[1+MAX_MAPPING*(1+MAX_FIELD)];
    if (n>MAX_COL || k<2 || k>MAX_MAPPING+1)return 0;
    offsets[0]=n;
    for (unsigned j=0;j<n;j++)offsets[j+1]=offsets[j]+width(original[j]);
    unsigned pos=k;
    packed[0]=(uint8_t)k;
    for (unsigned j=0;j<k-1;j++) {
        unsigned index=mapping[j];
        if (index>=n)return 0;
        packed[j+1]=original[index];
        unsigned bytes=offsets[index+1]-offsets[index];
        if (bytes)memcpy(packed+pos,original+offsets[index],bytes);
        pos+=bytes;
    }
    return write_link(out,room,packed+1,id,k);
}

/* Map two bounded integer fields to a stable, unsigned sort key.
   A missing projection can never be a valid rank or ordinal. */
typedef struct {
    uint32_t *rank, *ordered, *scratch, *low, *high;
    uint32_t count;
    int used;
} Projection;

static uint32_t project(unsigned fields, const uint8_t *types, const uint8_t *body) {
    uint32_t a,b;
    if (fields<2)return UINT32_MAX;
    switch (types[0]) {
    case 1: a=*body++;break;
    case 2: a=be16(body);body+=2;break;
    case 8: case 9: a=types[0]-8;break;
    default:return UINT32_MAX;
    }
    switch (types[1]) {
    case 1: b=*body;break;
    case 2: if (body[0])return UINT32_MAX;b=body[1];break;
    case 8: case 9: b=types[1]-8;break;
    default:return UINT32_MAX;
    }
    return (a<<8)|b;
}

/* Stable two-pass counting sort. Page number and cell slot break ties.
   Reuse the keys as the inverse map. Both passes have linear bounds. */
static void make_order(Projection *map, uint32_t bases) {
    uint32_t *low=map->low, *high=map->high;
    uint32_t a=0,b=0;
    for (uint32_t j=0;j<256;j++) {
        uint32_t v=low[j];low[j]=a;a+=v;
    }
    for (uint32_t j=0;j<65536;j++) {
        uint32_t v=high[j];high[j]=b;b+=v;
    }
    map->count=a;
    /* ordered temporarily maps each page's logical slots to row ordinals. */
    for (uint32_t j=0;j<bases;j++) {
        uint32_t id=map->ordered[j];
        uint32_t key=map->rank[id];
        if (key!=UINT32_MAX)map->scratch[low[key&255]++]=id;
    }
    for (uint32_t j=0;j<a;j++) {
        uint32_t id=map->scratch[j];
        uint32_t slot=high[map->rank[id]>>8]++;
        map->ordered[slot]=id;
        map->rank[id]=slot;
    }
}

static int decode(Slice src,uint8_t *dst,size_t raw,Col *cols,Base *bases,Projection *map,int numeric) {
    const uint8_t *start=src.p;
    unsigned log=start[0]&127u,expected=le32(start+1);
    size_t page=(size_t)1<<log,pages=raw/page;
    if (!pages || src.n<5+pages)return 0;
    const uint8_t *tags=src.p+5;
    src.p+=5+pages;src.n-=5+pages;
    Slice literal,headers,padding,perm,ids,refs;
    if (!child(&src,&literal) || !child(&src,&headers) || !child(&src,&padding) ||
        !child(&src,&perm) || !child(&src,&ids) || !child(&src,&refs))return 0;
    unsigned ordered=0,any_mapped=0;
    int predict=0,predicted=0,integers=0;
    if (map) {
        if (!refs.n || *refs.p>3)return 0;
        predict=(*refs.p&2)!=0;
        ordered=*refs.p++&1u;refs.n--;
    }
    uint8_t present[64]={0};
    for (size_t i=0;i<pages;i++) {
        if (tags[i] && !(tags[i]&31))return 0;
        present[tags[i]&63u]=1;
    }
    unsigned used=0,offset[64]={0};
    for (unsigned k=1;k<64;k++)if (present[k]) {
        offset[k]=used;
        for (unsigned j=0;j<(k&31u);j++) {
            Col *c=cols+used++;
            if (!child(&src,&c->types) || !child(&src,&c->values))return 0;
            if (numeric) {
                if (!c->types.n || *c->types.p>2)return 0;
                c->mode=*c->types.p++;c->types.n--;
                if (c->mode) {
                    if (!c->types.n)return 0;
                    integers=1;
                    continue;
                }
            }
            if (predict && !predicted && memchr(c->types.p,9,c->types.n))predicted=1;
        }
    }
    if (!used || src.n || predict!=predicted || integers!=numeric)return 0;
    int64_t id=0,ref=0;
    unsigned count=0,rows=0;
    for (unsigned ix=0;ix<=1;ix++) {
        for (size_t i=0;i<pages;i++) {
            unsigned flags=tags[i];
            uint8_t *out=dst+i*page;
            if (!flags) {
                if (!ix && !take(&literal,out,page))return 0;
                continue;
            }
            if ((unsigned)!!(flags&INDEX)!=ix)continue;
            if (!take(&headers,out,8) || out[0]!=(ix?10:13) || out[7]>60)return 0;
            unsigned n=be16(out+3),pos=be16(out+5);
            rows+=n;
            if (!n || rows>MAX_ROWS || n*2+8>pos || pos>=page ||
                (!ix && n>expected-count))return 0;
            memset(out+8,0,n*2);
            if (!take(&padding,out+8+n*2,pos-8-n*2))return 0;
            int64_t ordinal=n;
            unsigned page_start=count;
            unsigned k=flags&31;
            uint32_t interval=0;
            const uint8_t *mapping=NULL;
            int mapped_link=0;
            if (map && ix) {
                uint32_t code;
                if (!number(&refs,&code))return 0;
                if (code==1) {
                    if (k<2 || k>MAX_MAPPING+1 || refs.n<k-1)return 0;
                    mapping=refs.p;refs.p+=k-1;refs.n-=k-1;
                } else if (code>=2) {
                    interval=code-1;
                    if (k<2 || n>map->count || interval-1>map->count-n)return 0;
                    map->used=1;
                }
            }
            Col *set=cols+offset[flags&63u];
            for (unsigned j=0;j<n;j++) {
                uint32_t value;
                if (flags&REVERSE)ordinal--;
                else {
                    if (!number(&perm,&value))return 0;
                    if (interval && !value) {
                        if (!j || ref<0 || ref+1>=count)return 0;
                        ordinal=(int64_t)map->rank[(size_t)ref+1]-(interval-1);
                    } else ordinal+=unzig(value);
                }
                if (ordinal<0 || ordinal>=n || pos>=page)return 0;
                uint8_t *ptr=out+8+2*(size_t)ordinal;
                if (ptr[0] || ptr[1])return 0;
                ptr[0]=(uint8_t)(pos>>8);ptr[1]=(uint8_t)pos;
                uint8_t prefix[8],types[MAX_COL],body[MAX_COL*MAX_FIELD];
                unsigned len=0;
                value=0;
                if (ix && !interval && !number(&refs,&value))return 0;
                if (interval || value) {
                    if (interval)ref=map->ordered[interval-1+(size_t)ordinal];
                    else ref+=unzig(value-1);
                    if (ref<0 || ref>=count)return 0;
                    const Base *record=bases+(size_t)ref;
                    const uint8_t *original=dst+record->offset;
                    unsigned bytes;
                    if (mapping) {
                        bytes=write_mapped(out+pos,page-pos,original,record->id,k,mapping);
                        any_mapped=mapped_link=1;
                    } else bytes=write_link(out+pos,page-pos,original,record->id,k);
                    if (!bytes)return 0;
                    pos+=bytes;
                } else {
                    if (!fields(start,set,k,types,body,&len,predict))return 0;
                    unsigned head=var(prefix,len+k+1);
                    if (!ix) {
                        if (!number(&ids,&value))return 0;
                        id+=unzig(value);
                        if (id<0 || id>INT32_MAX)return 0;
                        head+=var(prefix+head,(unsigned)id);
                        if (ordered) {
                            uint32_t key=project(k,types,body);
                            map->ordered[page_start+(size_t)ordinal]=count;
                            map->rank[count]=key;
                            if (key!=UINT32_MAX) {
                                map->low[key&255]++;
                                map->high[key>>8]++;
                            }
                        }
                        bases[count].offset=(uint32_t)(i*page+pos+head+1);
                        bases[count++].id=(uint32_t)id;
                    }
                    if (head+1+k+len>page-pos)return 0;
                    memcpy(out+pos,prefix,head);
                    pos+=head;
                    out[pos++]=(uint8_t)(k+1);
                    memcpy(out+pos,types,k);pos+=k;
                    memcpy(out+pos,body,len);pos+=len;
                }
                if (!(flags&TIGHT)) {
                    if (!number(&padding,&value) || value>page-pos ||
                        !take(&padding,out+pos,value))return 0;
                    pos+=value;
                }
            }
            if (pos!=page || (mapping && !mapped_link))return 0;
        }
        if (!ix && count!=expected)return 0;
        if (!ix && ordered)make_order(map,count);
    }
    if (map && (map->used!=(int)ordered || (!ordered && !any_mapped && !predict)))return 0;
    if (!take(&literal,dst+pages*page,raw%page))return 0;
    if (literal.n || headers.n || padding.n || perm.n || ids.n || refs.n)return 0;
    for (unsigned i=0;i<used;i++)if (cols[i].types.n || cols[i].values.n)return 0;
    return 1;
}
static PyObject *unpack_rows(PyObject *args,int version) {
    const uint8_t *src;
    Py_ssize_t n;
    int size;
    if (!PyArg_ParseTuple(args,"y#i",&src,&n,&size))return NULL;
    int numeric=version==2;
    unsigned mask=numeric?127u:255u;
    if (!PyBytes_Check(PyTuple_GetItem(args,0)) || size<1 || (unsigned)size>RAW_LIMIT ||
        n<5 || n>2*RAW_LIMIT || n>2*size+65536 || (src[0]&mask)<9 || (src[0]&mask)>16 ||
        le32(src+1)>MAX_BASES) {
        PyErr_SetString(PyExc_ValueError,"invalid page model bounds");
        return NULL;
    }
    int ranked=numeric?!!(src[0]&128):version;
    Col *cols=(Col *)calloc(MAX_COL*(MAX_COL+1),sizeof(Col));
    Base *bases=(Base *)malloc((1u+le32(src+1))*sizeof(Base));
    /* 3 arrays of at most MAX_BASES entries and 2 histograms, < 4 MiB. */
    Projection map={0};
    if (ranked) {
        size_t count=le32(src+1);
        map.rank=(uint32_t *)calloc(3*count+256+65536,sizeof(uint32_t));
        if (map.rank) {
            map.ordered=map.rank+count;
            map.scratch=map.ordered+count;
            map.low=map.scratch+count;
            map.high=map.low+256;
        }
    }
    if (!cols || !bases || (ranked && !map.rank)) {
        free(cols);free(bases);free(map.rank);return PyErr_NoMemory();
    }
    PyObject *ret=PyBytes_FromStringAndSize(NULL,size);
    if (!ret){free(cols);free(bases);free(map.rank);return NULL;}
    Slice input={src,(size_t)n};
    uint8_t *out=(uint8_t*)PyBytes_AsString(ret);
    int ok;
    Py_BEGIN_ALLOW_THREADS
    ok=decode(input,out,(size_t)size,cols,bases,ranked?&map:NULL,numeric);
    free(cols);free(bases);free(map.rank);
    Py_END_ALLOW_THREADS
    if (!ok) {
        Py_DECREF(ret);
        PyErr_SetString(PyExc_ValueError,"invalid page model");
        return NULL;
    }
    return ret;
}

PyObject *aca_unrows(PyObject *self,PyObject *args) {
    return unpack_rows(args,0);
}
PyObject *aca_unranked(PyObject *self,PyObject *args) {
    return unpack_rows(args,1);
}
PyObject *aca_unintegers(PyObject *self,PyObject *args) {
    return unpack_rows(args,2);
}
