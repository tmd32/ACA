/* MIT, ACA contributors. AC26 channel-event columns, little endian.
   The encoder reads small track headers. The inverse operates entirely
   on checked column sizes, tags and literal gap records. */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <stdint.h>
#include <stddef.h>
#include <string.h>

enum { TAGS, TIMES, NOTES, RELEASES, OTHER, VELOCITIES, LEVELS, VALUES, NCOL };
enum { M_QUEUE=1, M_PITCH=2, M_VEL=4, M_FLAGS=7 };
enum { HEAD=1+4*NCOL, MAX_RUNS=65536, MAX_GROUP=64<<20, MAX_BODY=96<<20 };

static inline uint32_t get32(const uint8_t *p) {
    return p[0]|((uint32_t)p[1]<<8)|((uint32_t)p[2]<<16)|((uint32_t)p[3]<<24);
}

static inline uint32_t read_be(const uint8_t *p) {
    return p[3]|((uint32_t)p[2]<<8)|((uint32_t)p[1]<<16)|((uint32_t)p[0]<<24);
}

static inline void put32(uint8_t *p,uint32_t x) {
    p[0]=(uint8_t)x; p[1]=(uint8_t)(x>>8);
    p[2]=(uint8_t)(x>>16); p[3]=(uint8_t)(x>>24);
}

static PyObject *invalid(void) {
    PyErr_SetString(PyExc_ValueError,"Invalid MIDI columns");
    return NULL;
}

typedef struct {
    uint8_t count[16],head[16],pitch[16],velocity[16];
    uint8_t live[16][128];
} Notes;

static inline void reset_notes(Notes *s) {
    /* Stale keys are never read. Only the first count entries are live. */
    memset(s,0,offsetof(Notes,live));
}

static inline void push_note(Notes *s,unsigned ch,uint8_t x) {
    unsigned n=s->count[ch];
    if (n<128) {
        s->live[ch][(s->head[ch]+n)&127]=x;
        s->count[ch]=(uint8_t)(n+1);
    }
}

static inline uint8_t take_note(Notes *s,unsigned ch,unsigned i) {
    uint8_t *q=s->live[ch];
    unsigned a=s->head[ch];
    uint8_t key=q[(a+i)&127];
    /* Usually i == 0. Shift only the few older notes, without moving
       the rest of the ring. The caller has checked the rank. */
    while (i) {
        q[(a+i)&127]=q[(a+i-1)&127];
        --i;
    }
    s->head[ch]=(uint8_t)((a+1)&127);
    --s->count[ch];
    return key;
}

static inline uint8_t encode_release(Notes *s,unsigned ch,uint8_t x) {
    unsigned a=s->head[ch],n=s->count[ch];
    for (unsigned i=0;i<n;++i) {
        if (s->live[ch][(a+i)&127]==x) {
            take_note(s,ch,i);
            return (uint8_t)(128+i);
        }
    }
    return x;
}

static inline int vlq(const uint8_t *p,const uint8_t *end,uint32_t *value) {
    uint32_t n=0;
    for (int i=0;i<4 && p+i<end;++i) {
        n=(n<<7)|(p[i]&127u);
        if (!(p[i]&128)) {
            *value=n;
            return i+1;
        }
    }
    return 0;
}

typedef struct {
    uint32_t len[NCOL],runs,literals,covered;
} Shape;

static int scan(const uint8_t *src,size_t size,unsigned flags,Shape *s,uint8_t *dst) {
    uint8_t *cols[NCOL],*gaps=NULL,*run=NULL;
    const uint8_t *end=src+size,*at=src,*last=src;
    uint32_t count=0;
    Notes live;
    if (dst) {
        dst[0]=(uint8_t)flags;
        gaps=dst+HEAD;
        for (int i=0;i<NCOL;++i) {
            put32(dst+1+4*i,s->len[i]);
            cols[i]=gaps;
            gaps+=s->len[i];
        }
    }
    while (end-at>=8) {
        at=memchr(at,'M',(size_t)(end-at)-7);
        if (at==NULL) break;
        if (memcmp(at,"MTrk",4)) {++at; continue;}
        size_t bytes=read_be(at+4);
        at+=8;
        if (bytes<3 || bytes>(size_t)(end-at)) continue;
        const uint8_t *p=at;
        at+=bytes;
        unsigned status=0;
        while (p<at) {
            const uint8_t *begin=p;
            uint32_t v;
            int width=vlq(p,at,&v);
            if (!width) break;
            p+=width;
            if (p==at) break;
            int present=*p>=128;
            if (present) {
                unsigned b=*p++;
                if (b==0xff || b==0xf0 || b==0xf7) {
                    if (b==0xff) {
                        if (p==at) break;
                        ++p;
                    } else status=0;
                    int step=vlq(p,at,&v);
                    if (!step || v>(size_t)(at-p)-step) break;
                    p+=step+v;
                    continue;
                }
                if (b>=0xf0) break;
                status=b;
            } else if (!status) break;
            unsigned ch=status&15,op=(status>>4)&7;
            int fields=(op==4 || op==5)?1:2;
            if (at-p<fields || p[0]>=128 || (fields==2 && p[1]>=128)) break;
            uint8_t a=p[0],b=fields==2?p[1]:0;
            p+=fields;
            if (begin!=last) {
                size_t amount=(size_t)(begin-last);
                if (dst) {
                    if (run) put32(run,count);
                    run=gaps;
                    put32(gaps+4,(uint32_t)amount);
                    memcpy(gaps+8,last,amount);
                    gaps+=8+amount;
                    reset_notes(&live);
                } else {
                    if (++s->runs>MAX_RUNS) return 0;
                    s->literals+=(uint32_t)amount;
                }
                count=0;
            }
            ++count;
            last=p;
            /* Code 7 is available because system and meta messages stay
               in literal ranges. It means a note-on with zero velocity. */
            if (op==1 && !b) op=7;
            if (!dst) {
                ++s->len[TAGS];
                s->len[TIMES]+=width;
                ++s->len[op==1?NOTES:op==0 || op==7?RELEASES:OTHER];
                if (fields==2 && op!=7) ++s->len[op==1?VELOCITIES:op==0?LEVELS:VALUES];
                s->covered+=(uint32_t)(p-begin);
                continue;
            }
            *cols[TAGS]++=(uint8_t)((present?128:0)|(op<<4)|ch);
            memcpy(cols[TIMES],begin,(size_t)width);
            cols[TIMES]+=width;
            if (op==1) {
                if (flags&M_QUEUE) push_note(&live,ch,a);
                *cols[NOTES]++=(flags&M_PITCH)?(uint8_t)((a-live.pitch[ch])&127):a;
                *cols[VELOCITIES]++=(flags&M_VEL)?(uint8_t)((b-live.velocity[ch])&127):b;
                live.pitch[ch]=a;
                live.velocity[ch]=b;
            } else if (op==0 || op==7) {
                *cols[RELEASES]++=(flags&M_QUEUE)?encode_release(&live,ch,a):a;
                if (!op) *cols[LEVELS]++=b;
            } else {
                *cols[OTHER]++=a;
                if (fields==2) *cols[VALUES]++=b;
            }
        }
    }
    if (dst) {
        if (run) put32(run,count);
        memcpy(gaps,last,(size_t)(end-last));
    } else s->literals+=(uint32_t)(end-last);
    return 1;
}

/* The two passes inspect exactly the same immutable bytes. No external
   buffer exporter may change the scan between pricing and allocation. */
PyObject *aca_midi_split(PyObject *self,PyObject *args) {
    PyObject *obj;
    int flags;
    if (!PyArg_ParseTuple(args,"Oi",&obj,&flags)) return NULL;
    if (!PyBytes_Check(obj) || flags<0 || flags>M_FLAGS) return invalid();
    Py_ssize_t len=PyBytes_Size(obj);
    if (len<1 || len>MAX_GROUP) return invalid();
    const uint8_t *src=(const uint8_t*)PyBytes_AsString(obj);
    Shape shape={{0},0,0,0};
    int ok;
    Py_BEGIN_ALLOW_THREADS
    ok=scan(src,(size_t)len,(unsigned)flags,&shape,NULL);
    Py_END_ALLOW_THREADS
    if (!ok || shape.len[TAGS]<32 || shape.covered*20u<(uint32_t)len) Py_RETURN_NONE;
    size_t amount=HEAD+8*shape.runs+shape.literals;
    for (int i=0;i<NCOL;++i) amount+=shape.len[i];
    if (amount>MAX_BODY || amount>2*(size_t)len+HEAD) Py_RETURN_NONE;
    PyObject *out=PyBytes_FromStringAndSize(NULL,(Py_ssize_t)amount);
    if (!out) return NULL;
    uint8_t *dst=(uint8_t*)PyBytes_AsString(out);
    Py_BEGIN_ALLOW_THREADS
    ok=scan(src,(size_t)len,(unsigned)flags,&shape,dst);
    Py_END_ALLOW_THREADS
    if (!ok) {Py_DECREF(out);return invalid();}
    return out;
}

static int decode(const uint8_t *src,size_t n,uint8_t *out,size_t size) {
    const uint8_t *p[NCOL],*limit[NCOL],*end=src+n,*gap=src+HEAD;
    uint8_t *stop=out+size;
    unsigned flags=src[0],runs=0;
    uint32_t len[NCOL];
    Notes live;
    if (flags>M_FLAGS) return 0;
    for (int i=0;i<NCOL;++i) {
        len[i]=get32(src+1+4*i);
        if (len[i]>(size_t)(end-gap)) return 0;
        p[i]=gap;
        gap+=len[i];
        limit[i]=gap;
    }
    if (!len[TAGS] || len[TAGS]>size/2 || len[TIMES]<len[TAGS] ||
        len[TIMES]>4*len[TAGS] || len[NOTES]+len[RELEASES]+len[OTHER]!=len[TAGS] ||
        len[VELOCITIES]!=len[NOTES] || len[LEVELS]>len[RELEASES] ||
        len[VALUES]>len[OTHER]) return 0;
    const uint8_t *tag=p[TAGS],*dt=p[TIMES];
    while (tag<limit[TAGS]) {
        if (++runs>MAX_RUNS || end-gap<8) return 0;
        uint32_t count=get32(gap),skip=get32(gap+4);
        gap+=8;
        if (count==0 || count>(size_t)(limit[TAGS]-tag) ||
            skip>(size_t)(end-gap) || skip>(size_t)(stop-out)) return 0;
        memcpy(out,gap,skip);
        gap+=skip;
        out+=skip;
        if (count>(size_t)(stop-out)/2) return 0;
        reset_notes(&live);
        const uint8_t *until=tag+count;
        do {
            unsigned t=*tag++,ch=t&15,op=(t>>4)&7;
            unsigned wide=(op!=4 && op!=5);
            uint8_t a,b=0;
            /* With space for two time bytes and a full message, copy both
               bytes and let the following write replace an unused second
               byte. A running status uses the same overlap. */
            if (limit[TIMES]-dt>=2 && stop-out>=5 && !(dt[0]&dt[1]&128)) {
                unsigned step=1+(dt[0]>>7);
                memcpy(out,dt,2);
                out+=step; dt+=step;
            } else {
                for (int i=0;;++i) {
                    if (i==4 || dt==limit[TIMES] || out==stop) return 0;
                    uint8_t value=*dt++;
                    *out++=value;
                    if (value<128) break;
                }
                if ((size_t)(stop-out)<1u+wide+(t>>7)) return 0;
            }
            *out=(uint8_t)(op==7?144+ch:t);
            out+=t>>7;
            if (op==1) {
                if (p[NOTES]==limit[NOTES]) return 0;
                a=*p[NOTES]++;
                b=*p[VELOCITIES]++;
                if ((a|b)>=128) return 0;
                if (flags&M_PITCH) a=live.pitch[ch]=(uint8_t)((live.pitch[ch]+a)&127);
                if (flags&M_VEL) b=live.velocity[ch]=(uint8_t)((live.velocity[ch]+b)&127);
                if (!b) return 0;
                if (flags&M_QUEUE) push_note(&live,ch,a);
            } else if (op==0 || op==7) {
                if (p[RELEASES]==limit[RELEASES]) return 0;
                a=*p[RELEASES]++;
                if (a>=128) {
                    if (!(flags&M_QUEUE) || a-128>=live.count[ch]) return 0;
                    a=take_note(&live,ch,a-128);
                }
                if (!op) {
                    if (p[LEVELS]==limit[LEVELS]) return 0;
                    b=*p[LEVELS]++;
                    if (b>=128) return 0;
                }
            } else {
                if (p[OTHER]==limit[OTHER]) return 0;
                a=*p[OTHER]++;
                if (wide) {
                    if (p[VALUES]==limit[VALUES]) return 0;
                    b=*p[VALUES]++;
                }
                if ((a|b)>=128) return 0;
            }
            *out++=a;
            if (wide) *out++=b;
        } while (tag<until);
    }
    if (dt!=limit[TIMES] || end-gap!=stop-out) return 0;
    for (int i=NOTES;i<NCOL;++i) if (p[i]!=limit[i]) return 0;
    memcpy(out,gap,(size_t)(end-gap));
    return 1;
}

PyObject *aca_unmidi(PyObject *self,PyObject *args) {
    Py_ssize_t n;
    const uint8_t *src;
    int size;
    if (!PyArg_ParseTuple(args,"y#i",&src,&n,&size)) return NULL;
    if (size<1 || size>MAX_GROUP || n<HEAD+8 || n>MAX_BODY || n>2*size+HEAD)
        return invalid();
    PyObject *obj=PyBytes_FromStringAndSize(NULL,size);
    if (!obj) return NULL;
    uint8_t *dst=(uint8_t*)PyBytes_AsString(obj);
    int ok;
    Py_BEGIN_ALLOW_THREADS
    ok=decode(src,(size_t)n,dst,(size_t)size);
    Py_END_ALLOW_THREADS
    if (!ok) {
        Py_DECREF(obj);
        return invalid();
    }
    return obj;
}
