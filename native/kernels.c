/* MIT, ACA contributors. Optional constant-bounds kernels for Python bytes. */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <stdint.h>
#include <string.h>

static PyObject *invalid(void) {
    PyErr_SetString(PyExc_ValueError, "invalid ACA kernel inputs");
    return NULL;
}
static PyObject *predict(PyObject *self, PyObject *args) {
    const uint8_t *a, *spec;
    Py_ssize_t n, length;
    int reverse;
    if (!PyArg_ParseTuple(args, "y#y#p", &a, &n, &spec, &length, &reverse))
        return NULL;
    if (n > 1048576 || length < 3 || length > 12 || length % 3)
        return invalid();
    int d[4] = {0}, c[4] = {0}, start = 0, taps = (int)(length / 3);
    for (int j=0; j<taps; ++j) {
        d[j] = spec[3*j] + 256 * spec[3*j+1];
        c[j] = (int8_t)spec[3*j+2];
        if (d[j] <= start || !c[j]) return invalid();
        start = d[j];
        if (!reverse) c[j] = -c[j];
    }
    PyObject *out = PyBytes_FromStringAndSize(NULL, n);
    if (!out) return NULL;
    uint8_t *b = (uint8_t *)PyBytes_AsString(out);
    const uint8_t *x = reverse ? b : a;
    Py_BEGIN_ALLOW_THREADS
    for (Py_ssize_t i=0; i<n && i<start; ++i) b[i] = a[i];
    /* All referenced bytes precede the current position. Unsigned byte
       narrowing implements the same modular sum on encode and decode. */
    for (Py_ssize_t i=start; i<n; ++i) {
        int v = a[i] + c[0]*x[i-d[0]];
        if (taps>1) v += c[1]*x[i-d[1]];
        if (taps>2) v += c[2]*x[i-d[2]];
        if (taps>3) v += c[3]*x[i-d[3]];
        b[i] = (uint8_t)v;
    }
    Py_END_ALLOW_THREADS
    return out;
}
static PyObject *combine(PyObject *self, PyObject *args) {
    const uint8_t *a,*b;
    Py_ssize_t n,m;
    if (!PyArg_ParseTuple(args, "y#y#", &a,&n,&b,&m)) return NULL;
    if (n!=m || n>1048576) return invalid();
    PyObject *out = PyBytes_FromStringAndSize(NULL,n);
    if (!out) return NULL;
    uint8_t *x = (uint8_t *)PyBytes_AsString(out);
    Py_BEGIN_ALLOW_THREADS
    for (Py_ssize_t i=0; i<n; ++i) x[i]=a[i]^b[i];
    Py_END_ALLOW_THREADS
    return out;
}
/* Five bytes per column. References address an already recovered field
   of equal width in the same row. The Python caller keeps partial rows. */
static PyObject *fields(PyObject *self, PyObject *args) {
    const uint8_t *a, *spec;
    Py_ssize_t n, length;
    int reverse;
    if (!PyArg_ParseTuple(args,"y#y#p",&a,&n,&spec,&length,&reverse))
        return NULL;
    if (n>1048576 || length<5 || length>80 || length%5) return invalid();
    int offsets[16], stride=0, count=(int)(length/5);
    for (int i=0; i<count; ++i) {
        int w=spec[5*i], mode=spec[5*i+1], base=spec[5*i+2];
        int lag=spec[5*i+3]+256*spec[5*i+4];
        if (!lag || (lag>1 && mode<2)) return invalid();
        if (w<1 || w>8 || mode>5 || base>i ||
            (base && spec[5*(base-1)]!=w)) return invalid();
        offsets[i]=stride;
        stride+=w;
    }
    if (n%stride) return invalid();
    PyObject *out=PyBytes_FromStringAndSize(NULL,n);
    if (!out) return NULL;
    uint8_t *b=(uint8_t *)PyBytes_AsString(out);
    const uint8_t *table=reverse ? b : a;
    int rows=(int)(n/stride);
    Py_BEGIN_ALLOW_THREADS
    for (int i=0; i<count; ++i) {
        int w=spec[5*i], mode=spec[5*i+1], base=spec[5*i+2];
        int lag=spec[5*i+3]+256*spec[5*i+4];
        int col=offsets[i], ref=base ? offsets[base-1] : 0;
        if (lag>1) {
            int distance=lag*stride;
            for (int r=0; r<rows; ++r) {
                int carry=0, pos=r*stride;
                for (int j=0; j<w; ++j) {
                    int p=(col+j)*rows+r, q=pos+col+j;
                    int pred=base ? table[pos+ref+j] : 0;
                    uint8_t last=0,older=0;
                    if (r>=lag) last=(uint8_t)(table[q-distance]-
                        (base ? table[pos+ref+j-distance] : 0));
                    if (mode==4 && r>=2*lag) older=(uint8_t)(table[q-2*distance]-
                        (base ? table[pos+ref+j-2*distance] : 0));
                    uint8_t x=reverse ? a[p] : (uint8_t)(a[q]-pred);
                    int diff=mode==4 ? 2*last-older : last;
                    int v=mode==3 ? (x^last) : x+(reverse ? diff : -diff)+carry;
                    if (mode==5) carry=(v>=256)-(v<0);
                    if (reverse) b[q]=(uint8_t)(v+pred);
                    else b[p]=(uint8_t)v;
                }
            }
            continue;
        }
        if (mode==5) {
            /* Carry across the bytes of the little-endian difference. */
            uint8_t prev[8]={0};
            for (int r=0; r<rows; ++r) {
                int carry=0, pos=r*stride;
                for (int j=0; j<w; ++j) {
                    int p=(col+j)*rows+r, q=pos+col+j;
                    int pred=base ? table[pos+ref+j] : 0;
                    uint8_t x=reverse ? a[p] : (uint8_t)(a[q]-pred);
                    int v=x+(reverse ? prev[j] : -prev[j])+carry;
                    carry=(v>=256)-(v<0);
                    prev[j]=reverse ? (uint8_t)v : x;
                    if (reverse) b[q]=(uint8_t)(v+pred);
                    else b[p]=(uint8_t)v;
                }
            }
            continue;
        }
        for (int j=0; j<w; ++j) {
            int p=mode ? (col+j)*rows : col*rows+j;
            int step=mode ? 1 : w;
            uint8_t last=0, older=0;
            for (int r=0, pos=0; r<rows; ++r,pos+=stride,p+=step) {
                int q=pos+col+j;
                int pred=base ? table[pos+ref+j] : 0;
                uint8_t x=reverse ? a[p] : (uint8_t)(a[q]-pred);
                int diff=mode==4 ? 2*last-older : (mode==2 ? last : 0);
                uint8_t y=mode==3 ? (uint8_t)(x^last) :
                          (uint8_t)(reverse ? x+diff : x-diff);
                older=last;
                last=reverse ? y : x;
                if (reverse) b[q]=(uint8_t)(y+pred);
                else b[p]=y;
            }
        }
    }
    Py_END_ALLOW_THREADS
    return out;
}
/* The front table gives exact byte bounds for each stream. No text parsing
   or external schema is needed to reconstruct the source bytes. */
static PyObject *uncolumns(PyObject *self, PyObject *args) {
    const uint8_t *a;
    Py_ssize_t n;
    int count, expected;
    if (!PyArg_ParseTuple(args,"y#ii",&a,&n,&count,&expected)) return NULL;
    if (count<1 || count>128 || expected<1 || expected>2097152 ||
        n>3153920 || n<4*(count+1)) return invalid();
    Py_ssize_t head[129],end[129],pos=4*(count+1);
    for (int j=0;j<=count;++j) {
        const uint8_t *p=a+4*j;
        uint32_t size=(uint32_t)p[0] | ((uint32_t)p[1]<<8) |
                      ((uint32_t)p[2]<<16) | ((uint32_t)p[3]<<24);
        if (!size || size>(uint32_t)(n-pos)) return invalid();
        head[j]=pos;
        pos+=size;
        end[j]=pos;
    }
    if (pos!=n) return invalid();
    PyObject *out=PyBytes_FromStringAndSize(NULL,expected);
    if (!out) return NULL;
    uint8_t *b=(uint8_t *)PyBytes_AsString(out);
    int ok=1;
    Py_ssize_t used=0,i=head[0];
    Py_BEGIN_ALLOW_THREADS
    while (i<end[0]) {
        const uint8_t *match=memchr(a+i,0,(size_t)(end[0]-i));
        Py_ssize_t stop=match ? match-a : end[0];
        Py_ssize_t len=stop-i;
        if (len>expected-used) {ok=0; break;}
        memcpy(b+used,a+i,(size_t)len);
        used+=len;
        if (!match) break;
        if (stop+1>=end[0]) {ok=0;break;}
        int id=a[stop+1];
        i=stop+2;
        if (!id) {
            if (used>=expected) {ok=0;break;}
            b[used++]=0;
            continue;
        }
        if (id>count || head[id]>=end[id]) {ok=0;break;}
        match=memchr(a+head[id],0,(size_t)(end[id]-head[id]));
        if (!match) {ok=0;break;}
        len=match-(a+head[id]);
        if (!len || len>expected-used) {ok=0;break;}
        memcpy(b+used,a+head[id],(size_t)len);
        used+=len;
        head[id]+=len+1;
    }
    for (int j=1;j<=count;++j) if (head[j]!=end[j]) ok=0;
    Py_END_ALLOW_THREADS
    if (!ok || used!=expected) {Py_DECREF(out);return invalid();}
    return out;
}
/* Invert one bounded page directory. Prefix and suffix streams have disjoint
   ranges whose combined length equals the full-page part of the result. */
static PyObject *unpages(PyObject *self, PyObject *args) {
    const uint8_t *a;
    Py_ssize_t n;
    int width, size;
    if (!PyArg_ParseTuple(args,"y#ii",&a,&n,&width,&size)) return NULL;
    if (!PyBytes_Check(PyTuple_GetItem(args,0))) return invalid();
    if (size<1 || size>1048576 || width<512 || width>65536 || (width&(width-1)))
        return invalid();
    const int pages=size/width;
    if (pages<2 || n!=size+3*pages) return invalid();
    int lengths[12]={0}, pos[12];
    for (int i=0; i<pages; ++i) {
        int kind=a[i], cut=a[pages+i]+256*a[2*pages+i];
        if (kind>=6 || cut>width || (kind==0 && cut!=0) || (kind==1 && cut!=4) ||
            (kind>=2 && cut<8)) return invalid();
        lengths[kind]+=cut;
        lengths[kind+6]+=width-cut;
    }
    int tail=3*pages;
    for (int j=0;j<12;++j) {
        pos[j]=tail;
        tail+=lengths[j];
    }
    if (tail!=3*pages+pages*width || tail>n) return invalid();
    PyObject *out=PyBytes_FromStringAndSize(NULL,size);
    if (!out) return NULL;
    uint8_t *b=(uint8_t *)PyBytes_AsString(out);
    Py_BEGIN_ALLOW_THREADS
    for (int i=0; i<pages; ++i) {
        int k=a[i], cut=a[pages+i]+256*a[2*pages+i];
        memcpy(b+i*width,a+pos[k],(size_t)cut);
        memcpy(b+i*width+cut,a+pos[k+6],(size_t)(width-cut));
        pos[k]+=cut;
        pos[k+6]+=width-cut;
    }
    memcpy(b+pages*width,a+tail,(size_t)(n-tail));
    Py_END_ALLOW_THREADS
    return out;
}

/* ACA6. Gear hash modulo 2^16. Positions fit in 64 little-endian u32s. */
static PyObject *boundaries(PyObject *self, PyObject *args) {
    const uint8_t *a;
    Py_ssize_t n;
    if (!PyArg_ParseTuple(args,"y#",&a,&n)) return NULL;
    if (n<1 || n>1048576) return invalid();
    uint8_t positions[64*4];
    uint32_t gear[256], seed=0x491e655du, used=0;
    for (int i=0;i<256;i++) {
        seed=1664525u*seed+1013904223u;
        gear[i]=seed>>16;
    }
    Py_BEGIN_ALLOW_THREADS
    uint32_t start=0;
    while (start+16384u < (uint32_t)n) {
        uint32_t h=0, stop=start+262144u;
        if (stop>(uint32_t)n) stop=(uint32_t)n;
        uint32_t i=start+16384u-16u;
        while (i<stop) {
            h=(h<<1)+gear[a[i++]];
            if (i>=start+16384u && !(h & 65535u)) break;
        }
        if (i>=(uint32_t)n) break;
        for (int b=0;b<4;b++) positions[used++]=(uint8_t)(i>>(8*b));
        start=i;
    }
    Py_END_ALLOW_THREADS
    return PyBytes_FromStringAndSize((const char *)positions,(Py_ssize_t)used);
}

/* Reassemble the byte planes of one region class and integrate byte deltas
   directly into the final tile. No mutable buffer is shared across workers. */
static void plane_inverse(uint8_t *out, const uint8_t *src, size_t n,
                          size_t start, size_t count, unsigned width, int delta,
                          uint8_t *history) {
    for (unsigned lane=0;lane<width;lane++) {
        size_t begin=(n/width)*lane + (n%width < lane ? n%width : lane);
        size_t index=begin + start/width;
        uint8_t acc=history[lane];
        for (size_t i=lane;i<count;i+=width) {
            uint8_t b=src[index++];
            if (delta) {acc=(uint8_t)(acc+b); b=acc;}
            out[i]=b;
        }
        history[lane]=acc;
    }
}

static PyObject *unlanes(PyObject *self, PyObject *args) {
    const uint8_t *src;
    Py_ssize_t n;
    int width;
    if (!PyArg_ParseTuple(args,"y#i",&src,&n,&width))return NULL;
    if (!PyBytes_Check(PyTuple_GetItem(args,0)) || width<2 || width>64 || n>1048576)
        return invalid();
    PyObject *out=PyBytes_FromStringAndSize(NULL,n);
    if (!out) return NULL;
    uint8_t *dst=(uint8_t *)PyBytes_AsString(out);
    uint8_t history[64]={0};
    Py_BEGIN_ALLOW_THREADS
    plane_inverse(dst,src,(size_t)n,0,(size_t)n,(unsigned)width,0,history);
    Py_END_ALLOW_THREADS
    return out;
}

static PyObject *unregions(PyObject *self, PyObject *args) {
    const uint8_t *src;
    Py_ssize_t n;
    int size,step;
    if (!PyArg_ParseTuple(args,"y#ii",&src,&n,&step,&size))return NULL;
    if (!PyBytes_Check(PyTuple_GetItem(args,0)) || size<=0 || size>1048576 ||
        step<16384 || step>262144 || (step&(step-1)))return invalid();
    int k=(size+step-1)/step;
    if (n!=size+k)return invalid();
    size_t total[15]={0},begin[15]={0},used[15]={0};
    uint8_t history[15][64]={{0}};
    int any=0;
    for (int i=0;i<k;i++) {
        unsigned t=src[i];
        if (t>14 || (t&7)==7)return invalid();
        any|=t;
        total[t]+=(i+1==k)?size-i*step:step;
    }
    if (!any)return invalid();
    begin[0]=k;
    for (int t=1;t<15;t++)begin[t]=begin[t-1]+total[t-1];
    PyObject *out=PyBytes_FromStringAndSize(NULL,size);
    if (!out)return NULL;
    uint8_t *dst=(uint8_t *)PyBytes_AsString(out);
    Py_BEGIN_ALLOW_THREADS
    for (int i=0;i<k;i++) {
        unsigned t=src[i];
        size_t count=(i+1==k)?size-i*step:step;
        /* All starts are aligned to every valid width. Only the last region can be short. */
        plane_inverse(dst+i*step,src+begin[t],total[t],used[t],count,
                      1u<<(t&7),t&8,history[t]);
        used[t]+=count;
    }
    Py_END_ALLOW_THREADS
    return out;
}

#include <stdlib.h>

/* ACA9 word filter. The compressed form never references a table outside its group.
   A direct frame is decoded into the tail of its unpublished result. If an unusual
   run of escapes closes the gap, move only the unread suffix before the next write. */
#include "number_cursor.h"
#include "phrase.h"
#define WORD_LIMIT 48000u
#define WORD_WIDTH 48u
typedef struct { uint8_t letters[WORD_WIDTH],len; } WordEntry;
typedef struct { uint16_t base; uint8_t extra, word; } WordCode;
/* One cache line holds four short expansions. Bits 0..3 are the output
   length and bits 4/5 describe adjacent-word spacing. A zero byte falls
   back to the scalar decoder for all boundary and unsupported cases. */
typedef struct { uint8_t bytes[15], flags; } WordPair;

/* The input stride depends only on the input bytes, independently of the
   expansion length. The caller reserves space for a possible leading space
   plus a 16-byte speculative store. A title flag applies to the first word. */
static inline int copy_pair(const WordPair *pairs,const uint8_t **input,
                            uint8_t *dst,size_t *pos,int *last,unsigned title) {
    const uint8_t *p=*input+title;
    unsigned a=p[0], b=p[1];
    const WordPair *q=&pairs[a*256+b];
    unsigned flags=q->flags;
    /* An explicit title marker cannot prefix another case marker. */
    if (!flags || (title && (!(flags&16) || a<=2)))return 0;
    *input=p+1+((a>=167)|(b>=5 && b<167));
    size_t at=*pos;
    dst[at]=' ';
    at+=(size_t)(*last&(flags>>4));
    memcpy(dst+at,q,16);
    if (title)dst[at]&=0xdf;
    *pos=at+(flags&15);
    *last=(int)(flags>>5);
    return 1;
}

static int undo_words(const uint8_t *source, size_t amount, uint8_t *dst,
                      size_t size, int overlap,NumberCursor *numbers,WordPipe *pipe) {
    if (amount<=4 || amount>=size || size>(128u<<20)) return 0;
    size_t ready=pipe ? aca_pipe_wait(pipe,4) : amount;
    if (ready<4 || ready>amount) return 0;
    uint32_t count=(uint32_t)source[0] | (uint32_t)source[1]<<8 |
                   (uint32_t)source[2]<<16 | (uint32_t)source[3]<<24;
    if (!count || count>WORD_LIMIT || count>(amount-4)/2) return 0;
    WordEntry *words=(WordEntry*)calloc(count+128,sizeof(WordEntry));
    if (!words) return 0;
    /* A prefix table makes literals, one-byte and two-byte words share a hot loop. */
    WordCode table[256]={{0}};
    uint32_t cursor=128;
    for (unsigned c=5;c<255;++c) {
        if ((c>=32 && c<=126) || c==9 || c==10 || c==13) {
            words[c].letters[0]=(uint8_t)c;
            words[c].len=1;
            table[c].base=(uint16_t)c;
        } else {
            table[c].base=(uint16_t)cursor;
            table[c].word=1;
            table[c].extra=(uint8_t)(c>=167);
            cursor+=c>=167 ? 256u : 1u;
        }
    }
    WordPair *pair=NULL;
    const uint8_t *p=source+4, *end=source+amount;
    uint8_t *saved=NULL;
    int ok=0,last=0;
    size_t out=0;
    for (uint32_t i=0; i<count; ++i) {
        if (pipe) {
            size_t at=(size_t)(p-source), need=at+WORD_WIDTH+1;
            if (need>amount) need=amount;
            if (ready<need) ready=aca_pipe_wait(pipe,need);
            if (ready<need || ready>amount) goto done;
        }
        size_t n=0;
        while (p<end && *p) {
            unsigned c=*p++;
            if (n>=WORD_WIDTH || !((c>='A' && c<='Z') || (c>='a' && c<='z'))) goto done;
            words[128+i].letters[n++]=(uint8_t)c;
        }
        if (!n || p>=end) goto done;
        ++p;
        words[128+i].len=(uint8_t)n;
    }
    /* Cache short expansions of a two-byte prefix, including the state change
       for implicit spaces. Every other prefix uses the checked scalar path. */
    if (size>=(1u<<20)) {
        pair=(WordPair*)calloc(65536,sizeof(WordPair));
        if (!pair) goto done;
        for (unsigned a=5;a<255;++a) {
            WordCode x=table[a];
            for (unsigned b=0;b<256;++b) {
                if (numbers && (a=='0' || (!x.extra && b=='0'))) continue;
                unsigned id=x.base+x.extra*b;
                if (id>=count+128 || words[id].len>15) continue;
                WordPair *q=&pair[a*256+b];
                unsigned n=words[id].len, tail=x.word;
                memcpy(q->bytes,words[id].letters,15);
                if (!x.extra && b>=5 && b<167) {
                    WordCode y=table[b];
                    if (y.base>=count+128) continue;
                    const WordEntry *v=&words[y.base];
                    if (n+(x.word & y.word)+v->len>15) continue;
                    if (x.word && y.word) q->bytes[n++]=' ';
                    memcpy(q->bytes+n,v->letters,v->len);
                    n+=v->len;
                    tail=y.word;
                }
                q->flags=(uint8_t)(n | (x.word<<4) | (tail<<5));
            }
        }
        /* A case marker followed by a one-byte word is also a complete
           pair. Leave literal, unknown, and multi-byte indices uncached. */
        for (unsigned a=5;a<167;++a) {
            WordCode x=table[a];
            if (!x.word || x.base>=count+128) continue;
            const WordEntry *w=&words[x.base];
            if (w->len>15) continue;
            WordPair *title=&pair[256+a], *upper=&pair[512+a];
            memcpy(title->bytes,w->letters,15);
            title->bytes[0]&=0xdf;
            for (unsigned i=0;i<w->len;++i)
                upper->bytes[i]=(uint8_t)(w->letters[i]&0xdf);
            title->flags=upper->flags=(uint8_t)(w->len|48u);
        }
    }
    /* A decode step can consume seven pairs before falling through to
       a literal run of up to 257 bytes. Hold back 288 bytes while the
       producer is still writing. The last window uses all normal checks. */
    const uint8_t *visible=end;
    do {
        if (pipe) {
            size_t at=(size_t)(p-source), need=amount-at<288 ? amount : at+288;
            if (ready<need) ready=aca_pipe_wait(pipe,need);
            if (ready<need || ready>amount) goto done;
            visible=ready==amount ? end : source+ready-287;
        }
        while (p<visible) {
            /* Check room for eight pairs at once. A pair consumes up to two
               bytes and advances by at most 16 output bytes. The last store may
               touch one extra byte. A miss leaves its first token unconsumed. */
#define NEXT_PAIR() copy_pair(pair,&p,dst,&out,&last,0)
            if (pair && end-p>=16 && size-out>=129 && (!overlap || dst+out+129<=p) &&
                NEXT_PAIR() && NEXT_PAIR() && NEXT_PAIR() && NEXT_PAIR() &&
                NEXT_PAIR() && NEXT_PAIR() && NEXT_PAIR() && NEXT_PAIR())continue;
#undef NEXT_PAIR
            if (pair && *p==1 && end-p>=3 && size-out>=17 && (!overlap || dst+out+17<=p) &&
                copy_pair(pair,&p,dst,&out,&last,1))continue;
            unsigned c=*p++, mode=0, index;
            if (out==size) goto done;
            if (numbers && c=='0') {
                if (overlap && (size_t)(p-(dst+out))<9 && p<end) {
                    size_t left=(size_t)(end-p);
                    saved=(uint8_t*)malloc(left);
                    if (!saved)goto done;
                    memcpy(saved,p,left);
                    p=saved;visible=end=p+left;overlap=0;
                }
                size_t digits=put_number(numbers,dst+out,size-out);
                if (!digits)goto done;
                out+=digits; last=0;
                continue;
            }
            if ((c>=32 && c<=126) || c==9 || c==10 || c==13) {
                dst[out++]=(uint8_t)c;
                last=0;
                continue;
            }
            if (c==0) {
                if (p>=end) goto done;
                size_t n=*p++;
                if (!n || n>(size_t)(end-p) || n>size-out) goto done;
                if (numbers && memchr(p,'0',n)) {
                    /* Escaped literal runs can contain digit markers in non-canonical frames. */
                    uint8_t buf[255];memcpy(buf,p,n);p+=n;
                    if (overlap && (size_t)(p-(dst+out))<9*n && p<end) {
                        size_t left=(size_t)(end-p);
                        saved=(uint8_t*)malloc(left);
                        if (!saved)goto done;
                        memcpy(saved,p,left);
                        p=saved;visible=end=p+left;overlap=0;
                    }
                    for (size_t j=0;j<n;++j) {
                        if (out==size)goto done;
                        if (buf[j]=='0') {
                            size_t len=put_number(numbers,dst+out,size-out);
                            if (!len)goto done;
                            out+=len;
                        } else dst[out++]=buf[j];
                    }
                    last=0;continue;
                }
                memmove(dst+out,p,n);
                p+=n; out+=n; last=0;
                continue;
            }
            if (c==1 || c==2) {
                if (p>=end) goto done;
                mode=c; c=*p++;
            }
            if (c>=127 && c<167) index=c-103;
            else if (c>=167 && c<255) {
                if (p>=end) goto done;
                index=64+(c-167)*256+*p++;
            } else if (c==255) {
                if (end-p<2) goto done;
                index=64+88*256+p[0]+256*p[1]; p+=2;
            } else if (c>=5 && c<=8) index=c-5;
            else if (c==11 || c==12) index=c-7;
            else if (c>=14 && c<=31) index=c-8;
            else goto done;
            if (index>=count) goto done;
            const WordEntry *w=&words[128+index];
            size_t n=w->len;
            if (n+(size_t)last>size-out) goto done;
            if (overlap && dst+out+last+n>p) {
                size_t left=(size_t)(end-p);
                if (!left) goto done;
                saved=(uint8_t*)malloc(left);
                if (!saved) goto done;
                memcpy(saved,p,left);
                p=saved; visible=end=p+left; overlap=0;
            }
            if (last) dst[out++]=' ';
            if (n<=8 && size-out>=8 && (!overlap || dst+out+8<=p))
                memcpy(dst+out,w->letters,8);
            else memcpy(dst+out,w->letters,n);
            if (mode==1) dst[out]&=0xdf;
            else if (mode==2) for (size_t j=0;j<n;j++) dst[out+j]&=0xdf;
            out+=n; last=1;
        }
    } while (p<end);
    ok=out==size;
done:
    free(saved);
    free(pair);
    free(words);
    return ok;
}

static PyObject *unwords(PyObject *self, PyObject *args) {
    const uint8_t *src;
    Py_ssize_t n;
    int size;
    if (!PyArg_ParseTuple(args,"y#i",&src,&n,&size)) return NULL;
    if (!PyBytes_Check(PyTuple_GetItem(args,0)) || size<1 || size>(128<<20) ||
        n<=4 || n>=size) return invalid();
    PyObject *out=PyBytes_FromStringAndSize(NULL,size);
    if (!out) return NULL;
    uint8_t *dst=(uint8_t*)PyBytes_AsString(out);
    int ok;
    Py_BEGIN_ALLOW_THREADS
    ok=undo_words(src,(size_t)n,dst,(size_t)size,0,NULL,NULL);
    Py_END_ALLOW_THREADS
    if (!ok) {Py_DECREF(out);return invalid();}
    return out;
}

#ifdef ACA_FRAME_CODECS
#define ZSTD_STATIC_LINKING_ONLY
#include "_vendor/zstd/zstd.h"
#include "_vendor/sdk/Lzma2Dec.h"
#define GROUP_LIMIT (128u<<20)
#define FRAME_LIMIT (160u<<20)

static void *sdk_alloc(ISzAllocPtr unused, size_t size) {return malloc(size);}
static void sdk_free(ISzAllocPtr unused, void *p) {free(p);}
static const ISzAlloc sdk_allocator={sdk_alloc,sdk_free};

/* Walk LZMA2 chunk headers to bound output before reserving its single buffer.
   The SDK subsequently validates properties, resets and all compressed data. */
static size_t lz_size(const uint8_t *src, size_t n, size_t cap) {
    size_t at=0,total=0;
    while (at<n) {
        unsigned tag=src[at++];
        if (!tag)return at==n ? total : 0;
        if ((tag>2 && tag<128) || n-at<2)return 0;
        size_t len=1u+((unsigned)src[at]<<8)+src[at+1],packed=len;
        at+=2;
        if (tag>=128) {
            len+=((tag&31u)<<16);
            if (n-at<2)return 0;
            packed=1u+((unsigned)src[at]<<8)+src[at+1];
            at+=2;
            if (tag>=192)packed++;
        }
        if (packed>n-at || len>cap-total)return 0;
        total+=len;
        at+=packed;
    }
    return 0;
}

/* Decoder 1 = Zstd, 2 = raw LZMA2 with ACA7/8's 64 MiB dictionary limit.
   Mapped streams may have a different length, independently bounded by cap. */
int aca_untagged(uint8_t *,size_t,size_t);
int aca_unnotation(uint8_t *,size_t,size_t,size_t,unsigned,const uint8_t *);
uint8_t *aca_number_column(const uint8_t *,size_t,size_t);
int aca_number_header(const uint8_t *,size_t,size_t,size_t *,size_t *,size_t *,size_t *,unsigned *);
int aca_restore_signals(uint8_t *out,size_t size,const uint8_t *tags);
#include "rank_reader.h"
/* The token stream normally occupies the tail of the final result. With
   one spare worker and budget for a second buffer the producer retains
   every token for back references. Only the consumer touches the result. */
typedef struct {
    int layout;
    uint8_t *tokens;
    const uint8_t *column;
    uint8_t *base;
    size_t amount,raw,middle,source,count,clen;
    unsigned mark;
    const uint8_t *alphabet;
    size_t prefix;
} TextFrame;

static int finish_text(WordPipe *pipe,void *opaque) {
    const TextFrame *f=(const TextFrame*)opaque;
    size_t raw=f->raw,middle=f->middle,source=f->source,count=f->count;
    const uint8_t *tokens=f->tokens;
    uint8_t *base=f->base;
    int ok=1,overlap=pipe==NULL;
    if (f->layout==8)
        return aca_restore_alphabet(base,raw,f->amount,f->alphabet,f->prefix,f->tokens,pipe);
    if (f->layout==6 || f->layout==7) {
        RankInput input={tokens,f->amount,0,pipe};
        return f->layout==7 ? aca_restore_units16(base,raw,input,overlap)
                            : aca_restore_utf8(base,raw,input,overlap);
    }
    if (f->layout==4) {
        uint8_t *planes=count?aca_number_column(f->column,f->clen,count):NULL;
        if (count && !planes) return 0;
        if (!f->mark) {
            NumberCursor numbers={planes,count};
            ok=undo_words(tokens,f->amount,base+(raw-source),source,overlap,&numbers,pipe);
            ok=ok && numbers.index==count && numbers.growth==source-middle;
        } else {
            ok=undo_words(tokens,f->amount,base+(raw-middle),middle,overlap,NULL,pipe);
            if (ok)ok=aca_unnotation(base+(raw-source),source,middle,count,f->mark,planes);
        }
        free(planes);
        if (ok && source<raw)ok=aca_untagged(base,raw,source);
    } else {
        ok=undo_words(tokens,f->amount,base+(raw-middle),middle,overlap,NULL,pipe);
        if (ok && f->layout==2)ok=aca_untagged(base,raw,middle);
    }
    return ok;
}

#ifdef ACA_WORD_PIPE
/* Keep the entire output as a contiguous history. Each API call receives
   the exact compressed bytes requested for the next header or block. */
static int stream_zstd(ZSTD_DCtx *ctx,uint8_t *dst,size_t amount,
                       const uint8_t *src,size_t n,WordPipe *pipe) {
    if (ZSTD_isError(ZSTD_decompressBegin(ctx))) return 0;
    size_t at=0,published=0;
    for (;;) {
        size_t part=ZSTD_nextSrcSizeToDecompress(ctx);
        if (!part) return !n && at==amount;
        if (part>n) return 0;
        size_t wrote=ZSTD_decompressContinue(ctx,dst+at,amount-at,src,part);
        if (ZSTD_isError(wrote) || wrote>amount-at) return 0;
        src+=part;n-=part;at+=wrote;
        if (at-published>=(128u<<10) && at<amount) {
            aca_pipe_send(pipe,at);
            published=at;
        }
    }
}

static int stream_lzma(uint8_t *dst,size_t amount,const uint8_t *src,size_t n,WordPipe *pipe) {
    CLzma2Dec state;
    Lzma2Dec_CONSTRUCT(&state)
    if (Lzma2Dec_AllocateProbs(&state,28,&sdk_allocator)!=SZ_OK) return 0;
    state.decoder.dic=dst;
    state.decoder.dicBufSize=amount;
    Lzma2Dec_Init(&state);
    int ok=0;
    size_t at=0;
    while (at<amount) {
        const size_t step=128u<<10;
        size_t end=amount-at>step ? at+step : amount;
        SizeT consumed=n;
        ELzmaStatus status=LZMA_STATUS_NOT_SPECIFIED;
        SRes result=Lzma2Dec_DecodeToDic(&state,end,src,&consumed,
                     end==amount?LZMA_FINISH_END:LZMA_FINISH_ANY,&status);
        if (result!=SZ_OK || consumed>n || state.decoder.dicPos!=end) break;
        src+=consumed;n-=consumed;at=end;
        if (at==amount) ok=!n && status==LZMA_STATUS_FINISHED_WITH_MARK;
        else aca_pipe_send(pipe,at);
    }
    Lzma2Dec_FreeProbs(&state,&sdk_allocator);
    return ok;
}
#endif

static PyObject *decode_one(PyObject *args,int layout) {
    const uint8_t *alphabet=NULL;
    size_t prefix=0;
    const uint8_t *tags=NULL,*column=NULL;
    unsigned mark=0;
    size_t source=0,count=0,clen=0;
    const uint8_t *src,*dict;
    Py_ssize_t length,dlen;
    int codec,cap,mapped;
    int piped=layout<0;
    if (layout) {
#ifdef ACA_WORD_PIPE
        if (piped) {
            if (!PyArg_ParseTuple(args,"iiy#i",&layout,&codec,&src,&length,&cap))return NULL;
            if (layout<1 || layout==3 || layout>8)return invalid();
        } else
#endif
        if (!PyArg_ParseTuple(args,"iy#i",&codec,&src,&length,&cap))return NULL;
        if (cap<1 || cap>GROUP_LIMIT) return invalid();
        if (layout>=6) {
            if ((codec!=1 && codec!=3) || cap>(64<<20)) return invalid();
        }
        mapped=0; dict=NULL; dlen=0;
    } else if (!PyArg_ParseTuple(args,"iy#ipy#",&codec,&src,&length,&cap,&mapped,&dict,&dlen))
        return NULL;
    int phrases=layout==5 || (layout>=6 && codec==3);
    int words=phrases || layout==1 || layout==2 || layout==4 || layout>=6;
    if (!PyBytes_Check(PyTuple_GetItem(args,piped?2:1)) || (!layout && !PyBytes_Check(PyTuple_GetItem(args,4))) ||
        length<1 || length>GROUP_LIMIT || cap<1 || cap>FRAME_LIMIT || dlen>65536 ||
        (phrases ? codec!=3 : (codec!=1 && codec!=2)) || (codec==2 && dlen))return invalid();
    size_t amount=0,n=(size_t)length,middle=(size_t)cap;
    if (layout==8) {
        if (n<=7 || n>(unsigned)cap || ph_u32(src+3)>262144) return invalid();
        prefix=7+ph_u32(src+3);
        if (prefix>=n) return invalid();
        alphabet=src;
        src+=prefix; n-=prefix;
    }
    if (layout==5) {
        layout=*src++; --n;
        if (layout!=1 && layout!=2 && layout!=4) return invalid();
    }
    if (layout==4) {
        if (!aca_number_header(src,n,(size_t)cap,&middle,&source,&count,&clen,&mark))
            return invalid();
        column=src+17;
        src+=17+clen;n-=17+clen;
    }
    if (layout==3) {
        if (cap>(64<<20))return invalid();
        size_t head=3*((cap+524287u)>>19);
        if (n<=head)return invalid();
        tags=src;
        src+=head;n-=head;
    }
    if (layout==2) {
        if (n<=4)return invalid();
        middle=src[0] | (unsigned)src[1]<<8 | (unsigned)src[2]<<16 | (unsigned)src[3]<<24;
        if (middle<=4 || middle>=(size_t)cap)return invalid();
        n-=4;src+=4;
    }
    if (phrases) {
        if (n<=9+40 || (amount=ph_u32(src))<5 || amount>PH_MAX_BYTES) return invalid();
    } else if (codec==1) {
        ZSTD_frameHeader h;
        if (ZSTD_getFrameHeader(&h,src,n)!=0 || h.frameType!=ZSTD_frame ||
            h.windowSize>GROUP_LIMIT || h.frameContentSize==ZSTD_CONTENTSIZE_ERROR)
            return invalid();
        if (h.frameContentSize==ZSTD_CONTENTSIZE_UNKNOWN) {
            if (mapped || words)Py_RETURN_NONE;
            amount=(size_t)cap;
        } else {
            if (h.frameContentSize>(unsigned)cap)return invalid();
            amount=(size_t)h.frameContentSize;
        }
    } else {
        Py_BEGIN_ALLOW_THREADS
        amount=lz_size(src,n,(size_t)cap);
        Py_END_ALLOW_THREADS
    }
    if (!amount || (words ? amount>=middle : (!mapped && amount!=(unsigned)cap)))return invalid();
    size_t raw=words?(size_t)cap:amount;
    PyObject *out=PyBytes_FromStringAndSize(NULL,(Py_ssize_t)raw);
    if (!out)return NULL;
    uint8_t *base=(uint8_t*)PyBytes_AsString(out);
    uint8_t *dst=base+(raw-amount);
    int ok=0,unavailable=0;
    WordPipe *pipe=NULL;
    TextFrame text={layout,dst,column,base,amount,raw,middle,source,count,clen,mark,alphabet,prefix};
    Py_BEGIN_ALLOW_THREADS
#ifdef ACA_WORD_PIPE
    uint8_t *private_tokens=NULL;
    if (piped) {
        /* Sorted ranks need room to prepend the locally decoded alphabet.
           Only the worker touches these preceding bytes. */
        size_t reserve=layout==8 ? raw : amount;
        private_tokens=(uint8_t*)malloc(reserve);
        if (private_tokens) {
            text.tokens=dst=private_tokens+(reserve-amount);
            pipe=aca_pipe_start(finish_text,&text);
        }
        if (!pipe) {
            free(private_tokens);
            unavailable=1;
        }
    }
#endif
    if (unavailable) {
        /* The caller can retry the ordinary one-buffer native decoder. */
    } else if (phrases) {
        ok=aca_phrase_frame(dst,amount,src,n,pipe);
    } else if (codec==1) {
        if (ZSTD_findFrameCompressedSize(src,n)==n) {
            ZSTD_DCtx *ctx=ZSTD_createDCtx();
            if (ctx) {
#ifdef ACA_WORD_PIPE
                if (pipe) ok=stream_zstd(ctx,dst,amount,src,n,pipe);
                else
#endif
                {
                    size_t wrote=ZSTD_decompress_usingDict(ctx,dst,amount,src,n,dlen?dict:NULL,(size_t)dlen);
                    ok=!ZSTD_isError(wrote) && wrote==amount;
                }
                ZSTD_freeDCtx(ctx);
            }
        }
#ifdef ACA_WORD_PIPE
    } else if (pipe) {
        ok=stream_lzma(dst,amount,src,n,pipe);
#endif
    } else {
        ELzmaStatus status=LZMA_STATUS_NOT_SPECIFIED;
        SizeT wrote=amount,consumed=n;
        SRes result=Lzma2Decode(dst,&wrote,src,&consumed,28,LZMA_FINISH_END,&status,&sdk_allocator);
        ok=result==SZ_OK && status==LZMA_STATUS_FINISHED_WITH_MARK &&
           wrote==amount && consumed==n;
    }
#ifdef ACA_WORD_PIPE
    if (pipe) {
        ok=aca_pipe_finish(pipe,amount,ok);
        free(private_tokens);
    } else
#endif
    if (ok && words) {
        ok=finish_text(NULL,&text);
    }
    if (ok && tags)ok=aca_restore_signals(base,raw,tags);
    Py_END_ALLOW_THREADS
    if (unavailable) {Py_DECREF(out);Py_RETURN_NONE;}
    if (!ok) {Py_DECREF(out);return invalid();}
    return out;
}

#ifdef ACA_WORD_PIPE
static PyObject *pipeline_frame(PyObject *self,PyObject *args) {
    return decode_one(args,-1);
}
#endif
static PyObject *frame_decode(PyObject *self, PyObject *args) {
    return decode_one(args,0);
}
static PyObject *word_frame(PyObject *self, PyObject *args) {
    return decode_one(args,1);
}
static PyObject *tagged_frame(PyObject *self,PyObject *args) {
    return decode_one(args,2);
}
static PyObject *notation_frame(PyObject *self,PyObject *args) {
    return decode_one(args,4);
}
static PyObject *alphabet_frame(PyObject *self,PyObject *args) {
    return decode_one(args,8);
}
static PyObject *units16_frame(PyObject *self,PyObject *args) {
    return decode_one(args,7);
}
static PyObject *utf8_frame(PyObject *self,PyObject *args) {
    return decode_one(args,6);
}
static PyObject *phrase_frame(PyObject *self,PyObject *args) {
    return decode_one(args,5);
}
static PyObject *signal_frame(PyObject *self,PyObject *args) {
    return decode_one(args,3);
}
#endif

PyObject *aca_apply_edit(PyObject *, PyObject *);
PyObject *aca_precision_split(PyObject *, PyObject *);
PyObject *aca_precision_fill(PyObject *, PyObject *);
PyObject *aca_precision_lags(PyObject *, PyObject *);
PyObject *aca_precision_map(PyObject *, PyObject *);
PyObject *aca_precision_ans(PyObject *, PyObject *);
PyObject *aca_precision_measure(PyObject *, PyObject *);
PyObject *aca_unprecision(PyObject *, PyObject *);
PyObject *aca_undeflate(PyObject *, PyObject *);
PyObject *aca_deflate_tokens(PyObject *, PyObject *);
PyObject *aca_edit_anchors(PyObject *, PyObject *);
PyObject *aca_edit_bytes(PyObject *, PyObject *);
PyObject *aca_edit_sparse(PyObject *, PyObject *);
PyObject *aca_assemble_edits(PyObject *, PyObject *);
PyObject *aca_unsurface(PyObject *, PyObject *);
PyObject *aca_encode_surface(PyObject *, PyObject *);
PyObject *aca_ununits16(PyObject *, PyObject *);
PyObject *aca_remap_ranks(PyObject *, PyObject *);
PyObject *aca_encode_units16(PyObject *, PyObject *);
PyObject *aca_unutf8(PyObject *, PyObject *);
PyObject *aca_encode_utf8(PyObject *, PyObject *);
PyObject *aca_encode_ranked(PyObject *, PyObject *);
PyObject *aca_encode_phrases(PyObject *, PyObject *);
PyObject *aca_phrase_candidates(PyObject *, PyObject *);
PyObject *aca_unphrases(PyObject *, PyObject *);
PyObject *aca_shift_hits(PyObject *, PyObject *);
PyObject *aca_shift_candidates(PyObject *, PyObject *);
PyObject *aca_unshifts(PyObject *, PyObject *);
PyObject *aca_midi_split(PyObject *, PyObject *);
PyObject *aca_unmidi(PyObject *, PyObject *);
PyObject *aca_mesh_filter(PyObject *, PyObject *);
PyObject *aca_unmesh(PyObject *, PyObject *);
PyObject *aca_mesh_group(PyObject *, PyObject *);
PyObject *aca_mesh_expand(PyObject *, PyObject *);
PyObject *aca_mesh_distinct(PyObject *, PyObject *);
PyObject *aca_encode_words(PyObject *, PyObject *);
PyObject *aca_word_order(PyObject *, PyObject *);
PyObject *aca_number_scan(PyObject *,PyObject *);
PyObject *aca_number_lanes(PyObject *,PyObject *);
PyObject *aca_undecimals(PyObject *, PyObject *);
PyObject *aca_ungrids(PyObject *, PyObject *);
PyObject *aca_unvalues(PyObject *, PyObject *);
PyObject *aca_untemplate(PyObject *, PyObject *);
PyObject *aca_unkeys(PyObject *, PyObject *);
PyObject *aca_pitch(PyObject *, PyObject *);
PyObject *aca_period(PyObject *, PyObject *);
PyObject *aca_unlines(PyObject *, PyObject *);
PyObject *aca_signal(PyObject *, PyObject *);
PyObject *aca_landmarks(PyObject *, PyObject *);
PyObject *aca_unrows(PyObject *, PyObject *);
PyObject *aca_unranked(PyObject *, PyObject *);
PyObject *aca_unintegers(PyObject *, PyObject *);
PyObject *aca_untable(PyObject *, PyObject *);

static PyMethodDef methods[]={
    {"number_scan",aca_number_scan,METH_VARARGS,"Factor decimal runs and indentation."},
    {"number_lanes",aca_number_lanes,METH_VARARGS,"Form alternate decimal lanes."},
    {"signal",aca_signal,METH_VARARGS,"Apply an AC11 signal tile predictor."},
    {"unlines",aca_unlines,METH_VARARGS,"Reconstruct fixed-width line classes."},
    {"period",aca_period,METH_VARARGS,"Estimate a short record period."},
    {"pitch",aca_pitch,METH_VARARGS,"Measure an integer row pitch."},
    {"landmarks",aca_landmarks,METH_VARARGS,"Compute bounded similarity landmarks."},
    {"unkeys",aca_unkeys,METH_VARARGS,"Recover an AC11 key stream."},
    {"untable",aca_untable,METH_VARARGS,"Restore partitioned delimited records."},
    {"unrows",aca_unrows,METH_VARARGS,"Recover AC11 table pages and index entries."},
    {"unranked",aca_unranked,METH_VARARGS,"Recover AC13 pages with projected index references."},
    {"unintegers",aca_unintegers,METH_VARARGS,"Recover AC14 pages with signed integer columns."},
    {"undecimals",aca_undecimals,METH_VARARGS,"Restore AC16 exact decimal fields."},
    {"ungrids",aca_ungrids,METH_VARARGS,"Restore AC17 grids and row references."},
    {"unvalues",aca_unvalues,METH_VARARGS,"Reconstruct AC15 templates with exact token dictionaries."},
    {"untemplate",aca_untemplate,METH_VARARGS,"Reconstruct an AC10 group from bounded lanes."},
    {"encode_words",aca_encode_words,METH_VARARGS,"Create a bounded group-local word stream."},
    {"word_order",aca_word_order,METH_VARARGS,"Reorder two-byte word codes by their neighbors."},
    {"unwords",unwords,METH_VARARGS,"Restore a group-local word stream."},
    {"apply_edit",aca_apply_edit,METH_VARARGS,"Restore an AC21 edit extent."},
    {"precision_split",aca_precision_split,METH_VARARGS,"Remove a frequent numeric pattern."},
    {"precision_fill",aca_precision_fill,METH_VARARGS,"Reinsert a frequent numeric pattern."},
    {"precision_lags",aca_precision_lags,METH_VARARGS,"Find likely numeric row and channel offsets."},
    {"precision_map",aca_precision_map,METH_VARARGS,"Predict AC22 numeric words."},
    {"precision_measure",aca_precision_measure,METH_VARARGS,"Size AC22 entropy layouts."},
    {"precision_ans",aca_precision_ans,METH_VARARGS,"Code AC22 unsigned residuals."},
    {"unprecision",aca_unprecision,METH_VARARGS,"Restore AC22 numeric words."},
    {"undeflate",aca_undeflate,METH_VARARGS,"Rebuild AC23 DEFLATE bit ranges."},
    {"deflate_tokens",aca_deflate_tokens,METH_VARARGS,"Separate DEFLATE tokens."},
    {"edit_anchors",aca_edit_anchors,METH_VARARGS,"Find exact runs in two blocks."},
    {"edit_bytes",aca_edit_bytes,METH_VARARGS,"Subtract mapped edit predictions."},
    {"edit_sparse",aca_edit_sparse,METH_VARARGS,"Encode sparse edit residuals."},
    {"assemble_edits",aca_assemble_edits,METH_VARARGS,"Restore a checked AC21 edit group."},
    {"encode_surface",aca_encode_surface,METH_VARARGS,"Encode AC20 surface residuals."},
    {"unsurface",aca_unsurface,METH_VARARGS,"Restore an AC20 prediction surface."},
    {"remap_ranks",aca_remap_ranks,METH_VARARGS,"Permute width-preserving AC20 ranks."},
    {"encode_units16",aca_encode_units16,METH_VARARGS,"Build an AC19 unit stream."},
    {"ununits16",aca_ununits16,METH_VARARGS,"Restore an AC19 unit stream."},
    {"encode_utf8",aca_encode_utf8,METH_VARARGS,"Build an AC18 scalar stream."},
    {"unutf8",aca_unutf8,METH_VARARGS,"Restore an AC18 scalar stream."},
    {"encode_ranked",aca_encode_ranked,METH_VARARGS,"Train AC18 contexts on a rank stream."},
    {"encode_phrases",aca_encode_phrases,METH_VARARGS,"Train and encode one AC18 stream."},
    {"phrase_candidates",aca_phrase_candidates,METH_VARARGS,"Offer AC18 baseline and repriced paths."},
    {"unphrases",aca_unphrases,METH_VARARGS,"Restore the AC18 word stream."},
    {"shift_hits",aca_shift_hits,METH_VARARGS,"Count translated runs in one bounded sample."},
    {"shift_candidates",aca_shift_candidates,METH_VARARGS,"Offer AC24 translated copy paths."},
    {"mesh_filter",aca_mesh_filter,METH_VARARGS,"Filter AC25 records with a bounded traversal."},
    {"midi_split",aca_midi_split,METH_VARARGS,"Split AC26 event columns from MIDI tracks."},
    {"unmidi",aca_unmidi,METH_VARARGS,"Restore AC26 events and literal gaps."},
    {"mesh_group",aca_mesh_group,METH_VARARGS,"Restore AC25 arrays directly in their original ranges."},
    {"unmesh",aca_unmesh,METH_VARARGS,"Invert AC25 record filters."},
    {"mesh_expand",aca_mesh_expand,METH_VARARGS,"Scatter AC25 records by original index."},
    {"mesh_distinct",aca_mesh_distinct,METH_VARARGS,"Intern repeated records for AC25."},
    {"unshifts",aca_unshifts,METH_VARARGS,"Restore a bounded AC24 byte stream."},
    {"unregions",unregions,METH_VARARGS,"Reassemble region byte planes and integrate deltas."},
    {"unlanes",unlanes,METH_VARARGS,"Undo a bounded byte lane transpose."},
#ifdef ACA_FRAME_CODECS
#ifdef ACA_WORD_PIPE
    {"pipeline_frame",pipeline_frame,METH_VARARGS,"Expand word or rank codes from a concurrently decoded prefix."},
#endif
    {"notation_frame",notation_frame,METH_VARARGS,"Restore an AC11 numeric word frame."},
    {"phrase_frame",phrase_frame,METH_VARARGS,"Restore one AC18 phrase frame."},
    {"alphabet_frame",alphabet_frame,METH_VARARGS,"Restore one AC20 sorted alphabet frame."},
    {"units16_frame",units16_frame,METH_VARARGS,"Restore one AC19 pair-ranked frame."},
    {"utf8_frame",utf8_frame,METH_VARARGS,"Restore one AC18 UTF-8 frame."},
    {"signal_frame",signal_frame,METH_VARARGS,"Restore an AC11 binary frame."},
    {"tagged_frame",tagged_frame,METH_VARARGS,"Restore an AC11 tagged word frame."},
    {"word_frame",word_frame,METH_VARARGS,"Expand a word-coded frame directly in its result."},
    {"frame_decode",frame_decode,METH_VARARGS,"Decode exactly one bounded Zstd or LZMA2 stream."},
#endif
    {"unpages",unpages,METH_VARARGS,"Reconstruct bounded SQLite page streams."},
    {"boundaries",boundaries,METH_VARARGS,"Content-defined slice boundaries."},
    {"uncolumns",uncolumns,METH_VARARGS,"Reconstruct a bounded property-column stream."},
    {"fields",fields,METH_VARARGS,"Transform or recover checked fixed-width fields."},
    {"predict",predict,METH_VARARGS,"Modular byte prediction."},
    {"combine",combine,METH_VARARGS,"XOR equal-size buffers."},
    {NULL,NULL,0,NULL}
};
static struct PyModuleDef module={
    PyModuleDef_HEAD_INIT,"aca_kernels_v1","ACA constant-bounds kernels.",-1,methods
};
PyMODINIT_FUNC PyInit_aca_kernels_v1(void) { return PyModule_Create(&module); }
