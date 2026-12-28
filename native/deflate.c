/* AC23. Reversible separation of DEFLATE tokens. All bit ranges refer
   to the compressed input. An inner file is never expanded or opened. */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#ifdef _MSC_VER
#include <intrin.h>
#define INLINE static __forceinline
#else
#define INLINE static inline
#endif

#define MAX_INPUT (64u << 20)
#define MAX_LAYOUT (128u << 20)
#define MAX_ROWS 32768u
#define MIN_BITS 256u
#define ROW 16u
#define TREE 160u

typedef struct { uint32_t v, n; } Code;
static const uint8_t l_bits[29] = {
    0,0,0,0,0,0,0,0,1,1,1,1,2,2,2,2,3,3,3,3,4,4,4,4,5,5,5,5,0
};
static const uint8_t l_base[29] = {
    0,1,2,3,4,5,6,7,8,10,12,14,16,20,24,28,32,40,48,56,64,80,96,112,128,160,192,224,255
};
static const uint8_t d_bits[30] = {
    0,0,0,0,1,1,2,2,3,3,4,4,5,5,6,6,7,7,8,8,9,9,10,10,11,11,12,12,13,13
};
static const uint16_t d_base[30] = {
    0,1,2,3,4,6,8,12,16,24,32,48,64,96,128,192,256,384,512,768,
    1024,1536,2048,3072,4096,6144,8192,12288,16384,24576
};
INLINE uint32_t read32(const uint8_t *p) {
    return p[0] | (uint32_t)p[1]<<8 | (uint32_t)p[2]<<16 | (uint32_t)p[3]<<24;
}
INLINE void write32(uint8_t *p, uint32_t x) {
    p[0]=(uint8_t)x;
    p[1]=(uint8_t)(x>>8);
    p[2]=(uint8_t)(x>>16);
    p[3]=(uint8_t)(x>>24);
}
INLINE unsigned reverse16(unsigned x) {
    x=((x>>1)&0x5555u) | ((x&0x5555u)<<1);
    x=((x>>2)&0x3333u) | ((x&0x3333u)<<2);
    x=((x>>4)&0x0f0fu) | ((x&0x0f0fu)<<4);
    return (x>>8) | ((x&255u)<<8);
}
/* 'length' is produced from nibbles or a validated dynamic header. */
static int canonical(Code *dst, const uint8_t *length, unsigned symbols) {
    unsigned count[16]={0}, first[16]={0};
    for (unsigned i=0;i<symbols;i++) count[length[i]]++;
    count[0]=0;
    for (unsigned k=1;k<=15;k++) {
        first[k]=(first[k-1]+count[k-1])<<1;
        if (first[k]+count[k]>(1u<<k)) return 0;
    }
    for (unsigned i=0;i<symbols;i++) {
        unsigned n=length[i];
        dst[i].n=n;
        dst[i].v=n ? reverse16(first[n]++)>>(16-n) : 0;
    }
    return 1;
}

typedef struct {
    uint8_t *p;
    uint64_t bits;
    unsigned live, left;
} Writer;

/* Accumulate at most 56 bits. While 64 or more body bits remain the
   carry is at most 7 bits. A full-width write stays within this body.
   Later codes overwrite its unused high bytes. Near an edge write only
   complete bytes and keep the last partial byte in the carry. */
INLINE int burst(Writer *w, uint64_t value, unsigned n) {
    if (!n || n>w->left) return 0;
    uint64_t bits=w->bits | (value<<w->live);
    unsigned total=w->live+n;
    unsigned used=total>>3;
    if (w->left>=64) {
#if defined(_WIN32) || (defined(__BYTE_ORDER__) && __BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__)
        memcpy(w->p,&bits,sizeof(bits));
#else
        write32(w->p,(uint32_t)bits);
        write32(w->p+4,(uint32_t)(bits>>32));
#endif
        w->p+=used;
        bits>>=8*used;
    } else {
        for (unsigned i=0;i<used;i++) {
            *w->p++=(uint8_t)bits;
            bits>>=8;
        }
    }
    w->live=total&7;
    w->bits=bits;
    w->left-=n;
    return 1;
}
INLINE int literals_out(Writer *w, const Code *ll, const uint8_t *p, size_t n) {
    while (n>=3) {
        Code a=ll[p[0]], b=ll[p[1]], c=ll[p[2]];
        if (!a.n || !b.n || !c.n) return 0;
        /* Three codes occupy at most 45 bits. */
        uint64_t bits=a.v | (b.v<<a.n) | ((uint64_t)c.v<<(a.n+b.n));
        if (!burst(w,bits,a.n+b.n+c.n)) return 0;
        p+=3;
        n-=3;
    }
    for (size_t j=0;j<n;j++) {
        Code a=ll[p[j]];
        if (!burst(w,a.v,a.n)) return 0;
    }
    return 1;
}
INLINE unsigned distance_extra(unsigned v) {
#ifdef _MSC_VER
    unsigned long index;
    _BitScanReverse(&index,v|2u);
    return (unsigned)index-1;
#else
    return 30u-(unsigned)__builtin_clz(v|2u);
#endif
}
static int gap(const uint8_t *src, size_t size, size_t *pos, uint8_t *out,
               unsigned a, unsigned b) {
    unsigned first=a>>3;
    unsigned len=((b+7)>>3)-first;
    if (len>size-*pos) return 0;
    const uint8_t *p=src+*pos;
    if ((a&7) && (p[0]&((1u<<(a&7))-1))) return 0;
    if ((b&7) && (p[len-1]>>(b&7))) return 0;
    if (len) memcpy(out+first,p,len);
    *pos+=len;
    return 1;
}

/* Build a direct table for all legal lengths and both encodings of 258.
   Each entry includes the low-order payload that follows its Huffman code. */
static void lengths(Code *dest, const Code *ll) {
    for (unsigned k=0;k<29;k++) {
        Code code=ll[257+k];
        unsigned e=l_bits[k], n=code.n ? code.n+e : 0;
        for (unsigned j=0;j<(1u<<e);j++) {
            unsigned index=l_base[k]+j;
            if (k==27 && j==31) index=256;
            dest[index].v=code.v | (j<<code.n);
            dest[index].n=n;
        }
    }
}

static int restore(const uint8_t *src, size_t len, uint8_t *out, unsigned size) {
    if (len<4) return 0;
    unsigned count=read32(src);
    if (!count || count>MAX_ROWS) return 0;
    size_t pos=4+count*(ROW+TREE);
    if (pos>len) return 0;
    unsigned at=0;
    size_t literals=0, pairs=0;
    /* First validate every interval and all lane boundaries. The aggregate
       literal + 2*match count is bounded by 8*size (even on 32-bit hosts). */
    for (unsigned i=0;i<count;i++) {
        const uint8_t *row=src+4+i*ROW;
        unsigned start=read32(row), end=read32(row+4);
        unsigned n=read32(row+8), m=read32(row+12);
        if (start<at || end>8*size || start>end || end-start<MIN_BITS ||
            (uint64_t)n+2ull*m>=end-start || !gap(src,len,&pos,out,at,start)) return 0;
        literals+=n;
        pairs+=m;
        at=end;
    }
    if (!gap(src,len,&pos,out,at,8*size)) return 0;
    if (literals>len-pos || pairs>(len-pos-literals)/4) return 0;
    size_t runs=pos+literals, lane=len-3*pairs, used=0;
    if (lane-runs>pairs+literals/255) return 0;
    const uint8_t *ls=src+lane, *low=ls+pairs, *high=low+pairs;
    uint8_t widths[320];
    Code ll[288], dd[32], lookup[257];
    for (unsigned i=0;i<count;i++) {
        const uint8_t *row=src+4+i*ROW, *tree=src+4+count*ROW+i*TREE;
        unsigned start=read32(row), end=read32(row+4);
        size_t stop=pos+read32(row+8);
        unsigned m=read32(row+12);
        for (unsigned j=0;j<TREE;j++) {
            widths[j*2]=tree[j]&15;
            widths[j*2+1]=tree[j]>>4;
        }
        if (!widths[256] || !canonical(ll,widths,288) || !canonical(dd,widths+288,32)) return 0;
        lengths(lookup,ll);
        Writer w;
        w.p=out+(start>>3);
        w.live=start&7;
        w.bits=w.live ? *w.p : 0;
        w.left=end-start;
        for (unsigned j=0;j<m;j++,used++) {
            unsigned run;
            do {
                if (runs==lane) return 0;
                run=src[runs++];
                if (run>stop-pos) return 0;
                if (run && !literals_out(&w,ll,src+pos,run)) return 0;
                pos+=run;
            } while (run==255);
            unsigned v=low[used] | ((unsigned)high[used]<<8), k=ls[used];
            if (v&32768) {
                if (k!=255) return 0;
                k=256;
                v&=32767;
            }
            unsigned e=distance_extra(v), sym=(e<<1)+(v>>e);
            Code d=dd[sym], a=lookup[k];
            if (!d.n || !a.n) return 0;
            /* Combined length and distance occupy at most 20 + 28 bits. */
            uint64_t b=d.v | ((v-d_base[sym])<<d.n);
            if (!burst(&w,a.v | (b<<a.n),a.n+d.n+e)) return 0;
        }
        if (!literals_out(&w,ll,src+pos,stop-pos)) return 0;
        pos=stop;
        if (!burst(&w,ll[256].v,ll[256].n) || w.left) return 0;
        if (w.live) *w.p|=(uint8_t)w.bits;
    }
    return runs==lane;
}

PyObject *aca_undeflate(PyObject *self, PyObject *args) {
    PyObject *data, *result;
    Py_ssize_t size;
    if (!PyArg_ParseTuple(args,"On:undeflate",&data,&size)) return NULL;
    if (!PyBytes_Check(data) || size<1 || size>MAX_INPUT) goto invalid;
    Py_ssize_t len=PyBytes_Size(data);
    if (len<8 || len>MAX_LAYOUT || len>3*size) goto invalid;
    const uint8_t *src=(const uint8_t *)PyBytes_AsString(data);
    if (!src) return NULL;
    result=PyBytes_FromStringAndSize(NULL,size);
    if (!result) return NULL;
    uint8_t *out=(uint8_t *)PyBytes_AsString(result);
    int ok;
    Py_BEGIN_ALLOW_THREADS
    ok=restore(src,(size_t)len,out,(unsigned)size);
    Py_END_ALLOW_THREADS
    if (ok) return result;
    Py_DECREF(result);
invalid:
    PyErr_SetString(PyExc_ValueError,"Invalid DEFLATE token stream");
    return NULL;
}

/* Encoder. Discover complete blocks first, then decode their token symbols
   into exact-size lanes. Even a short candidate with an extreme expansion
   ratio needs no dictionary or expanded payload. */
typedef struct {
    const uint8_t *src;
    unsigned pos, limit;
    int failed;
} Reader;
typedef struct {
    unsigned mask;
    uint16_t code[1u<<15];
} Tree;
typedef struct {
    Tree lit, dist;
    uint8_t lengths[320];
} Tables;
typedef struct {
    unsigned start, end, n, m, runs;
    uint8_t packed[TREE];
} BlockInfo;
typedef struct {
    uint8_t *lit, *runs, *lens, *lo, *hi;
    unsigned n, m, r;
} Lanes;
typedef struct {
    BlockInfo *rows;
    size_t count, capacity, pos, literals, matches, runs, gaps;
} Catalog;

INLINE unsigned peek(const Reader *r) {
    unsigned i=r->pos>>3;
    const uint8_t *p=r->src+i;
    unsigned remain=((r->limit+7)>>3)-i, v=0;
    if (remain>=3) v=p[0] | (unsigned)p[1]<<8 | (unsigned)p[2]<<16;
    else {
        if (remain) v=p[0];
        if (remain==2) v|=(unsigned)p[1]<<8;
    }
    return v>>(r->pos&7);
}
INLINE unsigned bits(Reader *r, unsigned n) {
    if (n>r->limit-r->pos) {
        r->failed=1;
        return 0;
    }
    unsigned b=peek(r)&((1u<<n)-1);
    r->pos+=n;
    return b;
}
INLINE unsigned symbol(Reader *r, const Tree *t) {
    unsigned code=t->code[peek(r)&t->mask], n=code&15;
    if (!n || r->failed || n>r->limit-r->pos) return 512;
    r->pos+=n;
    return code>>4;
}
static int tree(Tree *dst, const uint8_t *widths, unsigned n) {
    unsigned top=0;
    Code codes[288];
    if (!canonical(codes,widths,n)) return 0;
    for (unsigned i=0;i<n;i++) if (widths[i]>top) top=widths[i];
    dst->mask=(1u<<top)-1;
    memset(dst->code,0,(dst->mask+1)*sizeof(uint16_t));
    for (unsigned i=0;i<n;i++) {
        unsigned k=codes[i].n;
        if (!k) continue;
        for (unsigned at=codes[i].v;at<=dst->mask;at+=1u<<k)
            dst->code[at]=(uint16_t)((i<<4)|k);
    }
    return 1;
}
static int dynamic(Reader *r, Tables *t) {
    static const uint8_t order[]={16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15};
    uint8_t code[19]={0}, all[320];
    unsigned n=257+bits(r,5);
    unsigned m=1+bits(r,5);
    unsigned header=4+bits(r,4);
    if (r->failed || n>286) return 0;
    for (unsigned i=0;i<header;i++) code[order[i]]=(uint8_t)bits(r,3);
    if (r->failed || !tree(&t->lit,code,19)) return 0;
    for (unsigned j=0;j<n+m;) {
        unsigned v=symbol(r,&t->lit);
        if (v<16) all[j++]=(uint8_t)v;
        else {
            unsigned times, value=0;
            if (v==16 && j) {
                value=all[j-1];
                times=3+bits(r,2);
            } else if (v==17) times=3+bits(r,3);
            else if (v==18) times=11+bits(r,7);
            else return 0;
            if (r->failed || times>n+m-j) return 0;
            memset(all+j,(int)value,times);
            j+=times;
        }
    }
    if (!all[256]) return 0;
    memset(t->lengths,0,sizeof(t->lengths));
    memcpy(t->lengths,all,n);
    memcpy(t->lengths+288,all+n,m);
    return 1;
}
static void fixed(Tables *t) {
    memset(t->lengths,8,144);
    memset(t->lengths+144,9,112);
    memset(t->lengths+256,7,24);
    memset(t->lengths+280,8,8);
    memset(t->lengths+288,5,32);
}
static int prepare(Tables *t) {
    return tree(&t->lit,t->lengths,288) && tree(&t->dist,t->lengths+288,32);
}

static int body(Reader *r, const Tables *t, BlockInfo *rec, Lanes *out, unsigned *history) {
    unsigned n=0, m=0, run=0, used=0, have=*history;
    while (!r->failed) {
        unsigned s=symbol(r,&t->lit);
        if (s<256) {
            if (out) {
                if (n==out->n) return 0;
                out->lit[n]=(uint8_t)s;
            }
            n++;
            run++;
            if (have<32768) have++;
        } else if (s==256) {
            rec->end=r->pos;
            rec->n=n;
            rec->m=m;
            rec->runs=used;
            *history=have;
            return !out || (n==out->n && m==out->m && used==out->r);
        } else if (s<=285) {
            unsigned length=l_base[s-257]+bits(r,l_bits[s-257]);
            unsigned distance=symbol(r,&t->dist);
            if (distance>=30) return 0;
            unsigned v=d_base[distance]+bits(r,d_bits[distance]);
            if (r->failed || v>=have) return 0;
            if (have<32768) {
                have+=length+3;
                if (have>32768) have=32768;
            }
            if (out) {
                if (m==out->m || run/255>=out->r-used) return 0;
                while (run>=255) {
                    out->runs[used++]=255;
                    run-=255;
                }
                out->runs[used++]=(uint8_t)run;
                out->lens[m]=(uint8_t)length;
                if (length==255 && s==284) v|=32768;
                out->lo[m]=(uint8_t)v;
                out->hi[m]=(uint8_t)(v>>8);
            } else used+=1+run/255;
            m++;
            run=0;
        } else return 0;
    }
    return 0;
}
static int remember(Catalog *cat, BlockInfo *rec, const Tables *tables) {
    if (cat->count==cat->capacity) {
        size_t cap=cat->capacity ? 2*cat->capacity : 16;
        BlockInfo *more=(BlockInfo *)realloc(cat->rows,cap*sizeof(BlockInfo));
        if (!more) return 0;
        cat->rows=more;
        cat->capacity=cap;
    }
    for (unsigned i=0;i<TREE;i++)
        rec->packed[i]=(uint8_t)(tables->lengths[2*i]|(tables->lengths[2*i+1]<<4));
    cat->rows[cat->count++]=*rec;
    cat->gaps+=((rec->start+7)>>3)-(cat->pos>>3);
    cat->pos=rec->end;
    cat->literals+=rec->n;
    cat->matches+=rec->m;
    cat->runs+=rec->runs;
    return 1;
}
static int discover(const uint8_t *src, unsigned size, const uint8_t *starts, unsigned sites,
                    Catalog *cat, Tables *tables) {
    /* Cap work spent on false positives and pathological empty blocks. */
    uint64_t budget=(uint64_t)size*24+65536;
    unsigned attempts=0;
    for (unsigned i=0;i<sites && cat->count<MAX_ROWS;i++) {
        unsigned at=read32(starts+4*i);
        if (at>=size || (i && at<=read32(starts+4*i-4))) return -1;
        if (at*8<cat->pos) continue;
        Reader r={src,at*8,size*8,0};
        unsigned history=0;
        while (cat->count<MAX_ROWS) {
            if (++attempts>MAX_ROWS*2 || r.pos-at*8>=budget) goto finish;
            unsigned last=bits(&r,1);
            unsigned type=bits(&r,2);
            if (r.failed || type==3) break;
            if (type==0) {
                r.pos=(r.pos+7)&~7u;
                unsigned len=bits(&r,16);
                unsigned inv=bits(&r,16);
                if (r.failed || (len^inv)!=65535 || len*8>r.limit-r.pos) break;
                r.pos+=len*8;
                history+=len;
                if (history>32768) history=32768;
            } else {
                if (type==1) fixed(tables);
                else if (!dynamic(&r,tables)) break;
                if (!prepare(tables)) break;
                BlockInfo rec;
                rec.start=r.pos;
                if (!body(&r,tables,&rec,NULL,&history)) break;
                if (rec.end-rec.start>=MIN_BITS && !remember(cat,&rec,tables)) return 0;
            }
            if (last) break;
        }
        if (r.pos-at*8>=budget) break;
        budget-=r.pos-at*8;
    }
finish:
    cat->gaps+=size-(cat->pos>>3);
    return 1;
}
static size_t save_gap(uint8_t *dst, const uint8_t *src, unsigned start, unsigned end) {
    size_t first=start>>3, n=((end+7)>>3)-first;
    if (n) memcpy(dst,src+first,n);
    if (start&7) dst[0]&=(uint8_t)(255u<<(start&7));
    if (end&7) dst[n-1]&=(uint8_t)((1u<<(end&7))-1);
    return n;
}
static int render(const uint8_t *src, unsigned size, const Catalog *cat,
                  Tables *tables, uint8_t *dst) {
    write32(dst,(unsigned)cat->count);
    uint8_t *rows=dst+4, *trees=rows+cat->count*ROW;
    uint8_t *gaps=trees+cat->count*TREE;
    Lanes lane;
    lane.lit=gaps+cat->gaps;
    lane.runs=lane.lit+cat->literals;
    lane.lens=lane.runs+cat->runs;
    lane.lo=lane.lens+cat->matches;
    lane.hi=lane.lo+cat->matches;
    unsigned at=0;
    for (size_t i=0;i<cat->count;i++) {
        const BlockInfo *a=cat->rows+i;
        uint8_t *row=rows+i*ROW;
        write32(row,a->start);
        write32(row+4,a->end);
        write32(row+8,a->n);
        write32(row+12,a->m);
        memcpy(trees+i*TREE,a->packed,TREE);
        for (unsigned j=0;j<TREE;j++) {
            tables->lengths[2*j]=a->packed[j]&15;
            tables->lengths[2*j+1]=a->packed[j]>>4;
        }
        if (!prepare(tables)) return 0;
        gaps+=save_gap(gaps,src,at,a->start);
        Reader r={src,a->start,a->end,0};
        unsigned history=32768;
        BlockInfo result;
        lane.n=a->n;
        lane.m=a->m;
        lane.r=a->runs;
        if (!body(&r,tables,&result,&lane,&history) || r.pos!=a->end) return 0;
        lane.lit+=a->n;
        lane.runs+=a->runs;
        lane.lens+=a->m;
        lane.lo+=a->m;
        lane.hi+=a->m;
        at=a->end;
    }
    gaps+=save_gap(gaps,src,at,size*8);
    return gaps==trees+cat->count*TREE+cat->gaps;
}

PyObject *aca_deflate_tokens(PyObject *self, PyObject *args) {
    PyObject *data, *starts, *result=NULL;
    if (!PyArg_ParseTuple(args,"OO:deflate_tokens",&data,&starts)) return NULL;
    if (!PyBytes_Check(data) || !PyBytes_Check(starts)) goto invalid;
    Py_ssize_t size=PyBytes_Size(data), n=PyBytes_Size(starts);
    if (size<=0 || size>MAX_INPUT || n<4 || n>4*MAX_ROWS || n%4) goto invalid;
    const uint8_t *src=(const uint8_t *)PyBytes_AsString(data);
    const uint8_t *sites=(const uint8_t *)PyBytes_AsString(starts);
    Tables *tables=(Tables *)malloc(sizeof(Tables));
    Catalog cat={0};
    int ok;
    if (!tables) return PyErr_NoMemory();
    Py_BEGIN_ALLOW_THREADS
    ok=discover(src,(unsigned)size,sites,(unsigned)n/4,&cat,tables);
    Py_END_ALLOW_THREADS
    size_t len=4+cat.count*(ROW+TREE)+cat.gaps+cat.literals+cat.runs+cat.matches*3;
    if (ok==1 && cat.count && len<=MAX_LAYOUT && len<=3*(size_t)size) {
        result=PyBytes_FromStringAndSize(NULL,(Py_ssize_t)len);
        if (result) {
            uint8_t *dst=(uint8_t *)PyBytes_AsString(result);
            Py_BEGIN_ALLOW_THREADS
            ok=render(src,(unsigned)size,&cat,tables,dst) ? 1 : -1;
            Py_END_ALLOW_THREADS
        }
    }
    free(cat.rows);
    free(tables);
    if (!ok) return PyErr_NoMemory();
    if (ok<0) {
        Py_XDECREF(result);
        goto invalid;
    }
    if (result || PyErr_Occurred()) return result;
    Py_RETURN_NONE;
invalid:
    PyErr_SetString(PyExc_ValueError,"Invalid DEFLATE candidate locations");
    return NULL;
}
