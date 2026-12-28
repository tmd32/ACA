/* MIT, ACA contributors. AC25 little-endian word and topology filters.
   All paths operate on unsigned integers, including floating-point payloads. */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

enum { PLAIN, SPLIT, XOR_PREV, DELTA, TREND, STEP3, RANK, ADJACENT, ORDER=8, NEARBY, PARALLEL, FOLDED, ALIGNED };
enum { MAX_ROWS=1<<20, MAX_IDS=12*MAX_ROWS, MAX_SIZE=64<<20, MAX_STRIDE=252 };

static PyObject *invalid(void) {
    PyErr_SetString(PyExc_ValueError,"Invalid geometry or index stream");
    return NULL;
}

static int word_width(int w) { return w==1 || w==2 || w==4; }
static int id_width(size_t n) { return n<=256?1:n<=65536?2:4; }

static inline uint32_t get(const uint8_t *s, int w) {
    uint32_t a=s[0];
    if (w>=2) a|=(uint32_t)s[1]<<8;
    if (w==4) a|=((uint32_t)s[2]<<16)|((uint32_t)s[3]<<24);
    return a;
}
static inline void put(uint8_t *s, int w, uint32_t x) {
    s[0]=(uint8_t)x;
    if (w>=2) s[1]=(uint8_t)(x>>8);
    if (w==4) {
        s[2]=(uint8_t)(x>>16);
        s[3]=(uint8_t)(x>>24);
    }
}
static inline uint32_t planar(const uint8_t *s, size_t n, int w) {
    uint32_t a=s[0];
    if (w>=2) a|=(uint32_t)s[n]<<8;
    if (w==4) a|=((uint32_t)s[2*n]<<16)|((uint32_t)s[3*n]<<24);
    return a;
}
static inline void plane_put(uint8_t *s, size_t n, int w, uint32_t x) {
    s[0]=(uint8_t)x;
    if (w>=2) s[n]=(uint8_t)(x>>8);
    if (w==4) {
        s[2*n]=(uint8_t)(x>>16);
        s[3*n]=(uint8_t)(x>>24);
    }
}
static inline uint32_t zig(uint32_t x, int w) {
    uint32_t mask=UINT32_MAX>>(32-8*w);
    return ((x<<1)^(0u-((x&mask)>>(8*w-1))))&mask;
}
static inline uint32_t unzig(uint32_t x) { return (x>>1)^(0u-(x&1u)); }
static inline uint32_t fold(uint32_t x) { return x^((0u-(x>>31))&0x7fffffffu); }

static void lane(const uint8_t *in, uint8_t *out, size_t n, int w, int k, int mode, int inverse) {
    const size_t step=w*k;
    if (mode==PLAIN) {
        memcpy(out,in,n*step);
        return;
    }
    for (int j=0;j<k;++j) {
        uint32_t a=0,b=0;
        for (size_t i=0;i<n;++i) {
            size_t p=i*step+j*w, q=j*w*n+i;
            uint32_t guess=mode==TREND?2u*a-b:a;
            if (mode==STEP3) guess=i>=3?get((inverse?out:in)+(p-3*step),w):0;
            uint32_t x;
            if (inverse) {
                uint32_t z=planar(in+q,n,w);
                x=mode==SPLIT?z:mode==XOR_PREV?z^a:unzig(z)+guess;
                put(out+p,w,x);
            } else {
                x=get(in+p,w);
                uint32_t z=mode==SPLIT?x:mode==XOR_PREV?x^a:zig(x-guess,w);
                plane_put(out+q,n,w,z);
            }
            b=a; a=x;
        }
    }
}

/* Tag 0 advances the frontier, 1..16 select an element from the output,
   17..254 code two short deltas and 255 loads a planar literal. */
static size_t rank_indices(const uint8_t *in, uint8_t *out, size_t n, int w) {
    size_t literals=0;
    uint32_t mask=UINT32_MAX>>(32-8*w),front=0,prev=0;
    for (size_t i=0;i<n;++i) {
        uint32_t x=get(in+i*w,w);
        unsigned tag=0;
        if (x!=front) {
            size_t d=1;
            for (;d<=16 && d<=i;++d) {
                if (get(in+(i-d)*w,w)==x) {tag=(unsigned)d; break;}
            }
            if (!tag) {
                uint64_t a=2ull*zig(x-prev,w), b=2ull*zig(x-front,w)+1;
                uint64_t code=a<b?a:b;
                tag=code<238?(unsigned)code+17:255;
                literals+=tag==255;
            }
        }
        out[i]=(uint8_t)tag;
        prev=x;
        if (x>=front) front=(x+1u)&mask;
    }
    if (literals) {
        size_t p=0;
        for (size_t i=0;i<n;++i)
            if (out[i]==255) plane_put(out+n+p++,literals,w,get(in+i*w,w));
    }
    return n+w*literals;
}
static int unrank(const uint8_t *in, size_t len, uint8_t *out, size_t n, int w) {
    size_t count=(len-n)/w,p=0;
    uint32_t mask=UINT32_MAX>>(32-8*w),front=0,prev=0;
    for (size_t i=0;i<n;++i) {
        unsigned tag=in[i];
        uint32_t x;
        if (!tag) x=front;
        else if (tag<=16) {
            if (tag>i) return 0;
            x=get(out+(i-tag)*w,w);
        } else if (tag<255) {
            unsigned q=tag-17;
            x=(((q&1)?front:prev)+unzig(q>>1))&mask;
        } else {
            if (p==count) return 0;
            x=planar(in+n+p++,count,w);
        }
        put(out+i*w,w,x);
        prev=x;
        if (x>=front) front=(x+1u)&mask;
    }
    return p==count;
}

static inline unsigned slots_for(size_t n,unsigned cap) {
    unsigned size=32;
    while (size<2*n && size<cap) size*=2;
    return size;
}

/* The slot number never substitutes for the full 40-bit key. */
static inline unsigned edge_id(uint32_t x,uint32_t y,uint64_t *key) {
    uint32_t a=x<y?x:y,b=x<y?y:x;
    *key=(((uint64_t)a<<20)|b)+1;
    return ((a*2654435761u)^(b*2246822519u))&65535u;
}

typedef struct Walk {
    const uint8_t *in;
    uint8_t *out;
    uint32_t n,last,seen;
    int k,mode,inverse;
    struct Walk *next;
} Walk;

static inline uint32_t source_word(const uint8_t *s,uint32_t i,int folded) {
    uint32_t w=get(s+4*i,4);
    return folded?fold(w):w;
}

/* Exact binary32 parallelogram prediction when the exponent span is
   small. Use at most 24+31+2 significant bits. A machine floating-point
   instruction could depend on rounding state or discard subnormals. */
static inline int aligned_term(uint32_t word, unsigned top, int64_t *term) {
    unsigned field=(word>>23)&255u;
    uint32_t mant=(word&0x7fffffu)|(field?0x800000u:0);
    if (!mant) { *term=0; return 1; }
    unsigned delta=top-(field?field:1);
    if (delta>31) return 0;
    int64_t value=(int64_t)mant<<(31-delta);
    *term=word>>31?-value:value;
    return 1;
}

static inline unsigned highest_bit(uint64_t x) {
    unsigned n=0;
    if (x>>32) { x>>=32; n+=32; }
    if (x>>16) { x>>=16; n+=16; }
    if (x>>8) { x>>=8; n+=8; }
    if (x>>4) { x>>=4; n+=4; }
    if (x>>2) { x>>=2; n+=2; }
    return n+(unsigned)(x>>1);
}

static inline uint32_t predict32(uint32_t a,uint32_t b,uint32_t c) {
    unsigned top=(a>>23)&255u,y=(b>>23)&255u,z=(c>>23)&255u;
    if (y>top) top=y;
    if (z>top) top=z;
    if (top==255) return a;
    if (!top) top=1;
    int64_t f,g,h;
    if (!aligned_term(a,top,&f) || !aligned_term(b,top,&g) || !aligned_term(c,top,&h))
        return a;
    int64_t sum=f+g-h;
    if (sum==0) return 0;
    uint64_t mag=(uint64_t)(sum<0?-sum:sum);
    int exponent=(int)top+(int)highest_bit(mag)-54;
    if (exponent>254) return a;
    if (exponent<1) exponent=1;
    int shift=exponent+31-(int)top;
    /* Normalize and round once to nearest, ties to even. */
    uint64_t q;
    if (shift>0) {
        uint64_t half=(uint64_t)1<<(shift-1);
        q=mag>>shift;
        uint64_t remainder=mag&((half<<1)-1);
        q+=remainder>half || (remainder==half && (q&1));
    } else q=mag<<(-shift);
    uint32_t result=((uint32_t)(exponent-1)<<23)+(uint32_t)q;
    if (result>=0x7f800000u) return a;
    return result|(sum<0?0x80000000u:0);
}

static void vertex(Walk *v,uint32_t x,uint32_t a,uint32_t b,uint32_t c) {
    const int folded=v->mode>=FOLDED;
    const uint8_t *orig=v->inverse?v->out:v->in;
    uint32_t k=v->k;
    for (uint32_t j=0;j<k;++j) {
        uint32_t p=x*k+j,q=j*4*v->n+v->seen;
        uint32_t guess=a==v->n?0:source_word(orig,a*k+j,folded);
        if (b!=v->n) {
            if (v->mode==ALIGNED) {
                guess=fold(predict32(fold(guess),get(orig+4*(b*k+j),4),
                                     get(orig+4*(c*k+j),4)));
            } else guess+=source_word(orig,b*k+j,folded)-source_word(orig,c*k+j,folded);
        }
        if (v->inverse) {
            uint32_t value=guess+unzig(planar(v->in+q,v->n,4));
            put(v->out+4*p,4,folded?fold(value):value);
        } else {
            uint32_t diff=source_word(v->in,p,folded)-guess;
            plane_put(v->out+q,v->n,4,zig(diff,4));
        }
    }
    ++v->seen;
    v->last=x;
}

static int traverse(Walk *v,const uint8_t *ids,size_t len,int iw) {
    uint32_t n=v->n;
    uint8_t *mark=(uint8_t*)calloc(n,1);
    unsigned slots=slots_for(n,65536);
    uint64_t *edges=v->mode>=PARALLEL?(uint64_t*)calloc(slots,sizeof(uint64_t)):NULL;
    int ok=-1;
    if (!mark || (v->mode>=PARALLEL && !edges)) goto done;
    ok=0;
    for (size_t p=0;p<len;p+=3*iw) {
        uint32_t t[5];
        for (int j=0;j<3;++j) {
            t[j]=get(ids+p+j*iw,iw);
            if (t[j]>=n) goto done;
        }
        if (v->seen==n) continue;
        t[3]=t[0]; t[4]=t[1];
        for (int j=0;j<3;++j) {
            uint32_t x=t[j],y=t[j+1],z=t[j+2];
            if (mark[x]) continue;
            uint32_t a=v->last,b=n,c=n;
            if (v->mode!=ORDER) a=mark[z]?z:mark[y]?y:v->last;
            if (edges && mark[y] && mark[z]) {
                uint64_t key;
                unsigned slot=edge_id(y,z,&key);
                uint64_t old=edges[slot&(slots-1)];
                if ((old>>20)==key) {
                    a=y; b=z; c=(uint32_t)(old&0xfffff);
                }
            }
            for (Walk *field=v;field;field=field->next) vertex(field,x,a,b,c);
            mark[x]=1;
        }
        if (edges) {
            for (int j=0;j<3;++j) {
                uint64_t key;
                unsigned slot=edge_id(t[j],t[j+1],&key);
                edges[slot&(slots-1)]=(key<<20)|t[j+2];
            }
        }
    }
    for (uint32_t x=0;x<n;++x) if (!mark[x]) {
        for (Walk *field=v;field;field=field->next) vertex(field,x,field->last,n,n);
    }
    ok=v->seen==n;
done:
    free(edges); free(mark);
    return ok;
}

/* A second tag alphabet. On every completed triple remember its three
   undirected edges, in fixed order. Collisions overwrite predictions only.
   Even on a collided slot the encoder has to match the actual target ID. */
typedef struct {
    uint32_t words[8];
    uint8_t count;
} Links;

static inline Links *bucket(Links *table,unsigned slots,uint32_t x) {
    return table+((x^(x>>16))&(slots-1));
}
static inline int lookup(Links *row,uint32_t x) {
    for (int i=0;i<row->count;++i) if (row->words[i]==x) return i;
    return -1;
}
static inline void push(Links *row,uint32_t x) {
    memmove(row->words+1,row->words,7*sizeof(uint32_t));
    row->words[0]=x;
    if (row->count<8) ++row->count;
}
static inline void join(Links *table,unsigned slots,uint32_t a,uint32_t b) {
    Links *p=bucket(table,slots,a);
    if (lookup(p,b)<0) {
        push(p,b);
        push(bucket(table,slots,b),a);
    }
}

static int adjacent(const uint8_t *src,size_t len,uint8_t *out,size_t n,
                    int w,int inverse,int flag,size_t *size) {
    if (inverse) flag=src[0];
    if (flag<0 || flag>1) return 0;
    unsigned slots=slots_for(n,32768);
    Links *table=(Links*)calloc(slots,sizeof(Links));
    if (!table) return -1;
    unsigned depth=flag?32:16;
    uint32_t front=0,prev=0,last=0,mask=UINT32_MAX>>(32-8*w);
    size_t extra=inverse?(len-1-n)/w:0,at=0;
    int ok=0;
    if (!inverse) out[0]=(uint8_t)flag;
    for (size_t i=0;i<n;++i) {
        uint32_t x;
        if (!inverse) {
            x=get(src+i*w,w);
            unsigned tag=0;
            if (x!=front) {
                for (unsigned j=1;j<=depth && j<=i;++j)
                    if (get(src+(i-j)*w,w)==x) { tag=j; break; }
                if (!tag) {
                    int j=lookup(bucket(table,slots,prev),x);
                    if (j>=0) tag=depth+1+j;
                    else if ((j=lookup(bucket(table,slots,last),x))>=0) tag=depth+9+j;
                    else {
                        uint64_t q=zig(x-prev,w);
                        if (flag) {
                            uint32_t back=i>=3?get(src+(i-3)*w,w):0;
                            uint64_t other=2ull*zig(x-back,w)+1;
                            q=(q*2<other)?q*2:other;
                        }
                        q+=depth+17;
                        tag=q<255?(unsigned)q:255;
                        extra+=tag==255;
                    }
                }
            }
            out[i+1]=(uint8_t)tag;
        } else {
            unsigned tag=src[i+1];
            if (!tag) x=front;
            else if (tag<=depth) {
                if (tag>i) goto done;
                x=get(out+(i-tag)*w,w);
            } else if (tag<=depth+16) {
                unsigned j=tag-depth-1;
                Links *row=bucket(table,slots,j<8?prev:last);
                if ((j&7)>=row->count) goto done;
                x=row->words[j&7];
            } else {
                uint32_t base=prev,code;
                if (tag==255) {
                    if (at>=extra) goto done;
                    code=planar(src+1+n+at++,extra,w);
                } else {
                    code=tag-depth-17;
                    if (flag) {
                        if (code&1) base=i>=3?get(out+(i-3)*w,w):0;
                        code>>=1;
                    }
                }
                x=(base+unzig(code))&mask;
            }
            put(out+i*w,w,x);
        }
        if (i%3==2) {
            join(table,slots,prev,x);
            join(table,slots,last,prev);
            join(table,slots,x,last);
        }
        last=prev; prev=x;
        if (x>=front) front=(x+1u)&mask;
    }
    if (!inverse) {
        if (extra) {
            for (size_t i=0;i<n;++i) if (out[i+1]==255) {
                uint32_t z=zig(get(src+i*w,w)-(i?get(src+(i-1)*w,w):0),w);
                plane_put(out+1+n+at++,extra,w,z);
            }
        }
        *size=1+n+w*extra;
    }
    ok=at==extra;
done:
    free(table);
    return ok;
}

#include "mesh_group.h"

static PyObject *apply(PyObject *args, int inverse) {
    const uint8_t *src,*ids;
    Py_ssize_t len,ilen;
    int w,k,mode,iw,rows,flag=0;
    if (inverse) {
        if (!PyArg_ParseTuple(args,"y#iiiiy#i",&src,&len,&rows,&w,&k,&mode,&ids,&ilen,&iw))
            return NULL;
    } else {
        if (!PyArg_ParseTuple(args,"y#iiiy#i|i",&src,&len,&w,&k,&mode,&ids,&ilen,&iw,&flag))
            return NULL;
        rows=0;
    }
    if (len<1 || len>MAX_SIZE || !word_width(w) || k<1 || k>64 || w*k>MAX_STRIDE ||
        mode<0 || mode>ALIGNED || (flag && mode!=ADJACENT)) return invalid();
    if (!inverse) rows=(int)(len/(w*k));
    if (rows<1 || rows>MAX_IDS || rows>MAX_SIZE/(w*k)) return invalid();
    size_t n=rows, size=n*w*k, cap=size;
    int tags=(mode==RANK || mode==ADJACENT);
    if (tags) {
        int head=mode==ADJACENT;
        if (k!=1 || (inverse && (len<rows+head || len>(w+1)*rows+head ||
            (len-rows-head)%w))) return invalid();
        if (!inverse) cap=n*(1+w)+head;
    }
    if (!(tags && inverse) && (size_t)len!=size) return invalid();
    if (mode>=ORDER) {
        if (w!=4 || k>4 || rows>MAX_ROWS || !word_width(iw) ||
            ilen<=0 || ilen%(3*iw) || ilen>12*rows*iw) return invalid();
    } else if (iw || ilen) return invalid();

    PyObject *obj=PyBytes_FromStringAndSize(NULL,(Py_ssize_t)cap);
    if (!obj) return NULL;
    uint8_t *out=(uint8_t*)PyBytes_AsString(obj);
    int ok=1;
    Py_BEGIN_ALLOW_THREADS
    if (mode>=ORDER) {
        Walk v={src,out,(uint32_t)n,(uint32_t)n,0,k,mode,inverse,NULL};
        ok=traverse(&v,ids,(size_t)ilen,iw);
    } else if (mode==ADJACENT) {
        ok=adjacent(src,(size_t)len,out,n,w,inverse,flag,&size);
    } else if (mode==RANK) {
        if (inverse) ok=unrank(src,(size_t)len,out,n,w);
        else size=rank_indices(src,out,n,w);
    } else lane(src,out,n,w,k,mode,inverse);
    Py_END_ALLOW_THREADS
    if (ok<1) {
        Py_DECREF(obj);
        return ok<0?PyErr_NoMemory():invalid();
    }
    if (size!=cap) {
        PyObject *trim=PyBytes_FromStringAndSize((const char*)out,(Py_ssize_t)size);
        Py_DECREF(obj);
        return trim;
    }
    return obj;
}

PyObject *aca_mesh_filter(PyObject *self, PyObject *args) {return apply(args,0);}
PyObject *aca_unmesh(PyObject *self, PyObject *args) {return apply(args,1);}

PyObject *aca_mesh_expand(PyObject *self, PyObject *args) {
    const uint8_t *table,*ids;
    Py_ssize_t len,ilen;
    int stride,iw;
    if (!PyArg_ParseTuple(args,"y#iy#i",&table,&len,&stride,&ids,&ilen,&iw)) return NULL;
    if (stride<1 || stride>MAX_STRIDE || !word_width(iw) ||
        len<1 || len>MAX_SIZE || len%stride || len/stride>MAX_ROWS ||
        ilen<1 || ilen%iw || ilen/iw>MAX_IDS || ilen/iw>MAX_SIZE/stride) return invalid();
    size_t n=ilen/iw,u=len/stride,i;
    PyObject *result=PyBytes_FromStringAndSize(NULL,(Py_ssize_t)n*stride);
    if (!result) return NULL;
    uint8_t *dst=(uint8_t*)PyBytes_AsString(result);
    Py_BEGIN_ALLOW_THREADS
    for (i=0;i<n;++i) {
        size_t x=get(ids+i*iw,iw);
        if (x>=u) break;
        memcpy(dst+i*stride,table+x*stride,(size_t)stride);
    }
    Py_END_ALLOW_THREADS
    if (i<n) { Py_DECREF(result); return invalid(); }
    return result;
}

/* Encoding only. Record equality always includes the complete byte sequence.
   Give up on a candidate after 64 probes or if too few rows repeat. */
static int distinct(const uint8_t *src, size_t n, int stride,uint8_t *table,
                    uint32_t *order, size_t limit) {
    size_t cap=128;
    while (cap<2*limit) cap*=2;
    uint32_t *slots=(uint32_t*)calloc(cap,sizeof(uint32_t));
    if (!slots) return -1;
    size_t count=0;
    int result=0;
    for (size_t i=0;i<n;++i) {
        const uint8_t *row=src+i*stride;
        uint32_t h=2166136261u;
        for (int j=0;j<stride;++j) h=(h^row[j])*16777619u;
        h^=h>>16;
        unsigned j;
        for (j=0;j<64;++j) {
            size_t s=(h+j)&(cap-1);
            uint32_t slot=slots[s];
            if (!slot) {
                if (count==limit) goto done;
                memcpy(table+count*stride,row,(size_t)stride);
                order[i]=(uint32_t)count++;
                slots[s]=(uint32_t)count;
                break;
            }
            if (!memcmp(table+(slot-1)*stride,row,(size_t)stride)) {
                order[i]=slot-1;
                break;
            }
        }
        if (j==64) goto done;
    }
    result=(int)count;
done:
    free(slots);
    return result;
}

PyObject *aca_mesh_distinct(PyObject *self, PyObject *args) {
    const uint8_t *src;
    Py_ssize_t len;
    int stride;
    if (!PyArg_ParseTuple(args,"y#i",&src,&len,&stride)) return NULL;
    if (stride<1 || stride>MAX_STRIDE || len<1 || len>MAX_SIZE ||
        len%stride || len/stride>MAX_IDS) return invalid();
    size_t n=len/stride,limit=n*2/3;
    if (!limit) Py_RETURN_NONE;
    if (limit>MAX_ROWS) limit=MAX_ROWS;
    uint32_t *order=(uint32_t*)malloc(n*sizeof(uint32_t));
    uint8_t *table=(uint8_t*)malloc(limit*stride);
    if (!order || !table) {
        free(order); free(table);
        return PyErr_NoMemory();
    }
    int u;
    Py_BEGIN_ALLOW_THREADS
    u=distinct(src,n,stride,table,order,limit);
    Py_END_ALLOW_THREADS
    PyObject *answer=NULL;
    if (u>0) {
        int iw=id_width((size_t)u);
        PyObject *items=PyBytes_FromStringAndSize((const char*)table,u*stride);
        if (items) {
            PyObject *indices=PyBytes_FromStringAndSize(NULL,(Py_ssize_t)n*iw);
            if (indices) {
                uint8_t *out=(uint8_t*)PyBytes_AsString(indices);
                Py_BEGIN_ALLOW_THREADS
                for (size_t i=0;i<n;++i) put(out+i*iw,iw,order[i]);
                Py_END_ALLOW_THREADS
                answer=PyTuple_Pack(2,items,indices);
                Py_DECREF(indices);
            }
            Py_DECREF(items);
        }
    }
    free(order); free(table);
    if (u<0) return PyErr_NoMemory();
    if (!u) Py_RETURN_NONE;
    return answer;
}
