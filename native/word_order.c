/* MIT, ACA contributors. Encoder only. Permute existing two-byte word IDs.
   The AC9 word reader receives a normal dictionary and a normal token stream. */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define FIRST 64u
#define PREFIX 167u
#define END (FIRST + 88u*256u)
#define LIMIT 48000u
#define CLASSES 128u
#define FEATURES (2u*CLASSES)
#define NO_WORD UINT32_MAX

typedef struct {
    const uint8_t *text;
    uint32_t *freq;
    unsigned count, id, size;
    double score;
} Entry;

static int by_score(const void *a, const void *b) {
    const Entry *x=(const Entry *)a, *y=(const Entry *)b;
    if (x->score!=y->score) return x->score>y->score ? -1 : 1;
    return (int)x->id-(int)y->id;
}

static int by_count(const void *a, const void *b) {
    const Entry *x=(const Entry *)a, *y=(const Entry *)b;
    if (x->count!=y->count) return x->count>y->count ? -1 : 1;
    return (int)x->id-(int)y->id;
}

/* Preserve the most frequent short codes individually. Pool rarer neighbors
   in progressively wider bins. The input order is already frequency-banded. */
static unsigned context(unsigned id, unsigned c) {
    if (id!=NO_WORD) {
        if (id<64) return id;
        if (id<320) return 64+(id-64)/64;
        if (id<1344) return 68+(id-320)/256;
        if (id<3392) return 72+(id-1344)/512;
        return 76+(id>=8192)+(id>=16384)+(id>=END);
    }
    if (c>=33 && c<=47) return 80+c-33;
    if (c>=58 && c<=64) return 95+c-58;
    if (c>=91 && c<=96) return 102+c-91;
    if (c>=123 && c<=126) return 108+c-123;
    if (c>=48 && c<=57) return 112;
    if (c>=65 && c<=90) return 113;
    if (c>=97 && c<=122) return 114;
    if (c==32) return 115;
    if (c==10 || c==13) return 116;
    if (c==9) return 117;
    return 118+c; /* escape or case marker */
}

/* Validate complete tokens before ranking. Second pass skips the same literal
   escapes and changes only the two-byte IDs. Each word has at most n
   observations on each side, so a uint32_t count is sufficient. */
static int scan(const uint8_t *p, size_t n, unsigned count, Entry *entries,
                uint8_t *out, const uint16_t *order) {
    unsigned before=NO_WORD, last=126, marked=0;
    for (size_t i=0; i<n;) {
        unsigned c=p[i++], id=NO_WORD;
        if (c==255) {
            if (n-i<2) return 0;
            id=END+p[i]+((unsigned)p[i+1]<<8);
            i+=2;
        } else if (c>=PREFIX) {
            if (i>=n) return 0;
            id=FIRST+256*(c-PREFIX)+p[i++];
            if (id>=count) return 0;
            if (out) {
                unsigned rank=order[id-FIRST];
                out[i-2]=(uint8_t)(PREFIX+(rank>>8));
                out[i-1]=(uint8_t)rank;
            }
        } else if (c>=127) id=c-103;
        else if (c>=14 && c<=31) id=c-8;
        else if (c==11 || c==12) id=c-7;
        else if (c>=5 && c<=8) id=c-5;
        else if (c==0) {
            if (i>=n || !p[i] || n-i-1<p[i]) return 0;
            i+=1u+p[i];
        } else if (c==3 || c==4) return 0;
        if ((id==NO_WORD && marked) || (id!=NO_WORD && id>=count)) return 0;
        marked=c==1 || c==2;
        if (out) continue;
        unsigned here=context(id,c);
        if (before>=FIRST && before<END) ++entries[before-FIRST].freq[CLASSES+here];
        if (id>=FIRST && id<END) {
            Entry *word=entries+(id-FIRST);
            ++word->count;
            ++word->freq[last];
        }
        before=id;
        last=here;
    }
    return !marked;
}

/* A leaf is the range of one prefix byte. Bisect on a multiple of 256
   so the last, possibly short, leaf is the only partial range. Each pass
   compares the two empirical neighbor distributions with a small prior.
   Sort frequent words first within each leaf to favor common second bytes. */
static void partition(Entry *v, unsigned n) {
    if (n<=256) {
        qsort(v,n,sizeof(*v),by_count);
        return;
    }
    unsigned split=256*((n+255)/512);
    for (unsigned pass=0;pass<3;++pass) {
        double left[FEATURES],right[FEATURES],contrast[FEATURES];
        double a=FEATURES*0.5,b=a;
        for (unsigned j=0;j<FEATURES;++j) left[j]=right[j]=0.5;
        for (unsigned i=0;i<n;++i) {
            double *side=i<split ? left : right;
            for (unsigned j=0;j<FEATURES;++j) side[j]+=v[i].freq[j];
        }
        for (unsigned j=0;j<FEATURES;++j) {a+=left[j];b+=right[j];}
        for (unsigned j=0;j<FEATURES;++j)
            contrast[j]=log((left[j]*b)/(right[j]*a));
        for (unsigned i=0;i<n;++i) {
            double score=0;
            for (unsigned j=0;j<FEATURES;++j) score+=v[i].freq[j]*contrast[j];
            v[i].score=score/(1.0+v[i].count);
        }
        qsort(v,n,sizeof(*v),by_score);
    }
    partition(v,split);
    partition(v+split,n-split);
}

static int reorder(const uint8_t *p, size_t n, uint8_t *out, unsigned count) {
    unsigned used=(count<END ? count : END)-FIRST;
    Entry *words=(Entry *)calloc(used,sizeof(Entry));
    uint32_t *hist=(uint32_t *)calloc(used*FEATURES,sizeof(uint32_t));
    uint16_t *order=(uint16_t *)malloc(used*sizeof(uint16_t));
    int result=-1;
    if (!words || !hist || !order) goto done;
    result=0;
    size_t start=0,pos=4,stop=0;
    for (unsigned i=0;i<count;++i) {
        size_t at=pos;
        while (pos<n && p[pos] && pos-at<48) {
            if ((unsigned)((p[pos]|32)-'a')>=26) goto done;
            ++pos;
        }
        if (pos>=n || p[pos] || pos==at) goto done;
        ++pos;
        if (i>=FIRST && i<END) {
            unsigned j=i-FIRST;
            words[j].text=p+at;
            words[j].id=j;
            words[j].size=(unsigned)(pos-at);
            words[j].freq=hist+j*FEATURES;
            if (!j) start=at;
            stop=pos;
        }
    }
    if (!scan(p+pos,n-pos,count,words,NULL,NULL)) goto done;
    partition(words,used);
    memcpy(out,p,start);
    memcpy(out+stop,p+stop,n-stop);
    for (unsigned j=0;j<used;++j) {
        const Entry *v=words+j;
        if (v->size>stop-start) goto done;
        memcpy(out+start,v->text,v->size);
        start+=v->size;
        order[v->id]=(uint16_t)j;
    }
    result=start==stop && scan(p+pos,n-pos,count,NULL,out+pos,order);
done:
    free(order);free(hist);free(words);
    return result;
}

PyObject *aca_word_order(PyObject *self, PyObject *args) {
    const uint8_t *p;
    Py_ssize_t n;
    if (!PyArg_ParseTuple(args,"y#",&p,&n)) return NULL;
    if (!PyBytes_Check(PyTuple_GetItem(args,0)) || n<4 || n>(128<<20) || p[2] || p[3]) {
        PyErr_SetString(PyExc_ValueError,"Invalid word stream bounds");
        return NULL;
    }
    unsigned count=p[0]+256u*p[1];
    if (count<=FIRST || count>LIMIT || count>((unsigned)n-4)/2) {
        PyErr_SetString(PyExc_ValueError,"Invalid word order count");
        return NULL;
    }
    PyObject *result=PyBytes_FromStringAndSize(NULL,n);
    if (!result) return NULL;
    uint8_t *dst=(uint8_t *)PyBytes_AsString(result);
    int ok;
    Py_BEGIN_ALLOW_THREADS
    ok=reorder(p,(size_t)n,dst,count);
    Py_END_ALLOW_THREADS
    if (ok==1) return result;
    Py_DECREF(result);
    if (ok<0) return PyErr_NoMemory();
    PyErr_SetString(PyExc_ValueError,"Invalid word order stream");
    return NULL;
}
