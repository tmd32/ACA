/* MIT. ACA9 encoder. Match lexicon.py including frequency ties, case and spaces. */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define MAX_KEYS (1u << 19)
#define MAX_WORDS 48000u
#define WIDTH 48u
#define SHORT_CODES 64u
#define TWO_BYTE_END (SHORT_CODES+88u*256u)

typedef struct {
    uint32_t count;
    uint16_t code;
    uint8_t len, text[WIDTH];
} Term;
typedef struct {
    uint32_t count, limit, mask;
    uint32_t *slots;
    Term *terms;
} Index;

static int alpha(uint8_t c) { return (unsigned)((c | 32)-'a')<26; }

/* Fold only Title and UPPER. Keep mixed-case words verbatim. */
static int lookup(Index *ix, const uint8_t *s, size_t n, int add, unsigned *mode, Term **out) {
    *mode=0;
    *out=NULL;
    if (n>WIDTH) return 1;
    uint8_t lower[WIDTH];
    if (s[0]<'a') {
        size_t i=1;
        unsigned top=(n>1 && s[1]<'a');
        while (i<n && (unsigned)(s[i]<'a')==top) ++i;
        if (i==n) {
            *mode=top+1;
            for (i=0;i<n;i++) lower[i]=(uint8_t)(s[i]|32);
            s=lower;
        }
    }
    uint32_t h=2166136261u;
    for (size_t j=0;j<n;++j) h=(h^s[j])*16777619u;
    uint32_t step=(h>>12)|1u;
    /* Bound probes even on hostile input. The caller can retry in Python. */
    for (unsigned j=0;j<128;++j,h+=step) {
        uint32_t *slot=ix->slots+(h&ix->mask);
        if (!*slot) {
            if (add && ix->count<ix->limit) {
                Term *term=ix->terms+ix->count++;
                *slot=ix->count;
                term->len=(uint8_t)n;
                memcpy(term->text,s,n);
                term->count=1;
                term->code=0;
                *out=term;
            }
            return 1;
        }
        Term *term=ix->terms+(*slot-1);
        if (term->len==n && !memcmp(s,term->text,n)) {
            if (add) ++term->count;
            *out=term;
            return 1;
        }
    }
    return 0;
}

static int frequency(const void *a, const void *b) {
    const Term *x=*(Term *const *)a,*y=*(Term *const *)b;
    if (x->count!=y->count) return x->count>y->count ? -1:1;
    return (x>y)-(x<y); /* contiguous array, in encounter order */
}

static int spelling(const void *a, const void *b) {
    const Term *x=*(Term *const *)a,*y=*(Term *const *)b;
    int diff=memcmp(x->text,y->text,x->len<y->len ? x->len:y->len);
    return diff ? diff : (int)x->len-(int)y->len;
}

static size_t symbol(uint8_t *dst, unsigned id) {
    if (id<SHORT_CODES) {
        *dst=(uint8_t)(id+(id<4 ? 5:id<6 ? 7:id<24 ? 8:103));
        return 1;
    }
    if (id<TWO_BYTE_END) {
        id-=SHORT_CODES;
        dst[0]=(uint8_t)(167+(id>>8)); dst[1]=(uint8_t)id;
        return 2;
    }
    id-=TWO_BYTE_END;
    dst[0]=255; dst[1]=(uint8_t)id; dst[2]=(uint8_t)(id>>8);
    return 3;
}

/* Return a length strictly below n, zero for an unsuitable group or a
   negative error code. All scratch storage belongs to this invocation. */
static Py_ssize_t encode(const uint8_t *src, size_t n, uint8_t *dst, unsigned max_words) {
    Index ix={0};
    Term **rank=NULL;
    Py_ssize_t result=-1;
    ix.limit=n/2+1<MAX_KEYS ? (uint32_t)(n/2+1):MAX_KEYS;
    uint32_t buckets=1;
    while (buckets<ix.limit*2) buckets*=2;
    ix.mask=buckets-1;
    ix.slots=(uint32_t *)calloc(buckets,sizeof(uint32_t));
    ix.terms=(Term *)malloc(ix.limit*sizeof(Term));
    if (!ix.slots || !ix.terms) goto done;
    for (size_t pos=0;pos<n;) {
        if (!alpha(src[pos])) { ++pos; continue; }
        size_t at=pos++;
        while (pos<n && alpha(src[pos])) ++pos;
        unsigned mode; Term *term;
        if (!lookup(&ix,src+at,pos-at,1,&mode,&term)) { result=-2; goto done; }
    }
    if (ix.count<16) { result=0; goto done; }
    rank=(Term **)malloc(ix.count*sizeof(Term *));
    if (!rank) goto done;
    unsigned count=0;
    for (unsigned i=0;i<ix.count;++i) {
        if (ix.terms[i].count>=5) rank[count++]=ix.terms+i;
    }
    qsort(rank,count,sizeof(*rank),frequency);
    unsigned used=0;
    for (unsigned i=0;i<count && i<max_words;++i) {
        Term *t=rank[i];
        if (t->len>1 || t->count>8192) rank[used++]=t;
    }
    result=0;
    if (used<16) goto done;
    for (unsigned i=SHORT_CODES;i<used;i+=1024) {
        qsort(rank+i,used-i<1024 ? used-i:1024,sizeof(*rank),spelling);
    }
    dst[0]=(uint8_t)used; dst[1]=(uint8_t)(used>>8); dst[2]=dst[3]=0;
    size_t out=4;
    for (unsigned i=0;i<used;++i) {
        Term *t=rank[i];
        if (out+t->len+1>=n) goto done;
        t->code=(uint16_t)(i+1);
        memcpy(dst+out,t->text,t->len);
        out+=t->len;
        dst[out++]=0;
    }
    size_t previous=0;
    int last=0;
    for (size_t pos=0;pos<n;) {
        size_t at=pos;
        uint8_t c=src[pos++];
        if (alpha(c)) {
            while (pos<n && alpha(src[pos])) ++pos;
            unsigned mode; Term *term;
            if (!lookup(&ix,src+at,pos-at,0,&mode,&term)) { result=-2; goto done; }
            if (term && term->code) {
                if (last && at==previous+1 && src[previous]==32) --out;
                uint8_t code[4];
                code[0]=(uint8_t)mode;
                size_t len=mode!=0;
                len+=symbol(code+len,term->code-1);
                if (out+len>=n) goto done;
                memcpy(dst+out,code,len);
                out+=len;
                last=1; previous=pos;
            } else {
                size_t len=pos-at;
                if (out+len>=n) goto done;
                memcpy(dst+out,src+at,len);
                out+=len;
                last=0;
            }
        } else if (c>=127 || (c<32 && c!=9 && c!=10 && c!=13)) {
            if (c>=128) while (pos<n && src[pos]>=128 && pos-at<255) ++pos;
            size_t len=pos-at;
            if (out+2+len>=n) goto done;
            dst[out++]=0; dst[out++]=(uint8_t)len;
            memcpy(dst+out,src+at,len);
            out+=len;
            last=0;
        } else {
            if (out+1>=n) goto done;
            dst[out++]=c;
        }
    }
    result=(Py_ssize_t)out;
done:
    free(rank);
    free(ix.terms);
    free(ix.slots);
    return result;
}

PyObject *aca_encode_words(PyObject *self, PyObject *args) {
    const uint8_t *src;
    Py_ssize_t n,used;
    int limit;
    if (!PyArg_ParseTuple(args,"y#i",&src,&n,&limit)) return NULL;
    if (!PyBytes_Check(PyTuple_GetItem(args,0)) || n<4096 || n>(128<<20) ||
        limit<16 || limit>(int)MAX_WORDS) {
        PyErr_SetString(PyExc_ValueError,"invalid word encoder inputs");
        return NULL;
    }
    uint8_t *dst=(uint8_t *)malloc((size_t)n);
    if (!dst) return PyErr_NoMemory();
    Py_BEGIN_ALLOW_THREADS
    used=encode(src,(size_t)n,dst,(unsigned)limit);
    Py_END_ALLOW_THREADS
    PyObject *ret=used>0 ? PyBytes_FromStringAndSize((char *)dst,used):NULL;
    free(dst);
    if (used==-1) return PyErr_NoMemory();
    if (used==-2) {
        PyErr_SetString(PyExc_OverflowError,"word index probe limit");
        return NULL;
    }
    if (!used) Py_RETURN_NONE;
    return ret;
}
