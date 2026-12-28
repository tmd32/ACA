/* MIT. Independent AC11 signal tiles. Only byte loads, including unaligned words. */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define STRIDE 4096u
#define TILE (512u << 10)
static unsigned get(const uint8_t *p,unsigned big) {
    return p[big]+256u*p[1-big];
}
static int distance(unsigned x,unsigned y) {
    unsigned d=(x-y)&65535u;
    return (int)(d>32768u?65536u-d:d);
}

PyObject *aca_pitch(PyObject *self,PyObject *args) {
    const uint8_t *buf;
    Py_ssize_t n;
    int odd,big;
    if (!PyArg_ParseTuple(args,"y#ii",&buf,&n,&odd,&big))return NULL;
    if (!PyBytes_Check(PyTuple_GetItem(args,0)) || (unsigned)odd>1 || (unsigned)big>1 ||
        n<16384+odd || n>65536) {
        PyErr_SetString(PyExc_ValueError,"invalid sample pitch");
        return NULL;
    }
    buf+=odd;
    unsigned best=UINT32_MAX,pitch=0,limit=(unsigned)(n-odd)/2;
    unsigned step=(limit-STRIDE)/96;
    Py_BEGIN_ALLOW_THREADS
    for (unsigned lag=16;lag<=STRIDE;lag++){
        unsigned cost=0;
        for (unsigned i=STRIDE;i<limit;i+=step) {
            cost+=distance(get(buf+2*i,big),get(buf+2*(i-lag),big));
            if (cost>=best)break;
        }
        if (cost<best){best=cost;pitch=lag;}
    }
    Py_END_ALLOW_THREADS
    return PyLong_FromUnsignedLong(pitch);
}

/* Pick the shortest strong period supported by its first harmonic. */
PyObject *aca_period(PyObject *self,PyObject *args) {
    const uint8_t *buf;
    Py_ssize_t n;
    if (!PyArg_ParseTuple(args,"y#",&buf,&n))return NULL;
    if (!PyBytes_Check(PyTuple_GetItem(args,0)) || n<16384 || n>65536) {
        PyErr_SetString(PyExc_ValueError,"invalid period probe");
        return NULL;
    }
    unsigned scores[129]={0},high=0,total=0,period=0;
    Py_BEGIN_ALLOW_THREADS
    for (unsigned k=1;k<=128;++k) {
        unsigned sum=0;
        for (size_t i=128;i<(size_t)n;i+=61) {
            unsigned diff=(unsigned)abs((int)buf[i]-(int)buf[i-k]);
            sum+=diff==0?8:diff<4?5:diff<32;
        }
        scores[k]=sum;
        total+=sum;
        if (sum>high)high=sum;
    }
    unsigned probes=((unsigned)n-128+60)/61;
    if (10*high>(total/128)*13 && 5*high>3*probes) {
        for (unsigned k=1;k<=128;++k) {
            if (4*scores[k]>=3*high && (k>64 || 2*scores[2*k]>high)) {
                period=k;
                break;
            }
        }
    }
    Py_END_ALLOW_THREADS
    return PyLong_FromUnsignedLong(period);
}

static int valid(unsigned code,unsigned gap,size_t n) {
    if (code>=32 && code<=35) {
        unsigned width=gap&255,phase=gap>>8,step=1u<<(code-32);
        return width>=4 && width<=128 && width>step && width%step==0 &&
               phase<step && phase+width<=n;
    }
    unsigned method=code&7;
    return (code==1 && !gap) || (code<32 && n>=2+((code>>4)&1) &&
           ((method==2 && !gap) || (method>=3 && method<=5 && gap && gap<=STRIDE)));
}

static void records(const uint8_t *src,uint8_t *dst,size_t n,unsigned code,
                    unsigned gap,int inverse) {
    unsigned width=gap&255,phase=gap>>8,step=1u<<(code-32);
    size_t rows=(n-phase)/width;
    size_t end=phase+width*rows;
    memcpy(dst,src,phase);
    memcpy(dst+end,src+end,n-end);
    for (unsigned j=0;j<width;j+=step) {
        size_t a=phase+j,b=phase+rows*j;
        for (size_t i=0;i<rows;++i,a+=width,b+=step) {
            const uint8_t *from=src+(inverse?b:a);
            uint8_t *to=dst+(inverse?a:b);
            switch (step) {
                case 1:*to=*from;break;
                case 2:memcpy(to,from,2);break;
                case 4:memcpy(to,from,4);break;
                case 8:memcpy(to,from,8);break;
            }
        }
    }
}

/* Newlines of regular rows pay for the two-bit order map. Irregular
   rows and a final partial line follow the transposed classes literally. */
typedef struct {
    unsigned width,step,rows,used;
    const uint8_t *data;
} Lines;

static int lines(const uint8_t *src,uint8_t *out,size_t n,unsigned count) {
    if (count<128 || count>65535 || n>TILE) return 0;
    size_t header=12+(count+3)/4;
    if (header>n || ((count&3) && src[header-1]>>(2*(count&3)))) return 0;
    Lines slot[3];
    size_t at=header,mapped=0;
    for (unsigned j=0;j<3;++j) {
        Lines *r=slot+j;
        r->width=src[4*j];
        r->step=src[4*j+1];
        r->rows=get(src+4*j+2,0);
        r->data=src+at;
        r->used=0;
        if (!r->width) {
            if (r->step || r->rows) return 0;
            continue;
        }
        size_t amount=r->width*r->rows;
        if (r->width<4 || !r->step || r->step>r->width || !r->rows || amount>n-at)
            return 0;
        at+=amount;
        mapped+=r->rows;
    }
    if (mapped<header || mapped>count || mapped-header>n-at) return 0;
    size_t end=n-(mapped-header),pos=0;
    for (size_t i=end;i<n;++i) if (src[i])return 0;
    for (unsigned i=0;i<count;++i) {
        unsigned tag=(src[12+(i>>2)]>>(2*(i&3)))&3;
        if (!tag) {
            const uint8_t *stop=(const uint8_t*)memchr(src+at,'\n',end-at);
            if (!stop)return 0;
            size_t span=1+(size_t)(stop-(src+at));
            if (span>n-pos)return 0;
            memcpy(out+pos,src+at,span);
            at+=span;pos+=span;
        } else {
            Lines *r=slot+tag-1;
            if (r->used>=r->rows || r->width+1>n-pos) return 0;
            for (unsigned j=0;j<r->width;j+=r->step) {
                unsigned k=r->width-j<r->step?r->width-j:r->step;
                memcpy(out+pos,r->data+j*r->rows+k*r->used,k);
                pos+=k;
            }
            out[pos++]='\n';
            ++r->used;
        }
    }
    for (unsigned j=0;j<3;++j) if (slot[j].used!=slot[j].rows)return 0;
    if (end-at!=n-pos)return 0;
    memcpy(out+pos,src+at,end-at);
    return 1;
}

PyObject *aca_unlines(PyObject *self,PyObject *args) {
    const uint8_t *src;
    Py_ssize_t n;
    int rows,ok;
    if (!PyArg_ParseTuple(args,"y#i",&src,&n,&rows))return NULL;
    if (!PyBytes_Check(PyTuple_GetItem(args,0)) || n<1 || n>TILE) {
        PyErr_SetString(PyExc_ValueError,"invalid line tile");
        return NULL;
    }
    PyObject *ret=PyBytes_FromStringAndSize(NULL,n);
    if (!ret)return NULL;
    uint8_t *out=(uint8_t*)PyBytes_AsString(ret);
    Py_BEGIN_ALLOW_THREADS
    ok=lines(src,out,(size_t)n,(unsigned)rows);
    Py_END_ALLOW_THREADS
    if (!ok) {
        Py_DECREF(ret);
        PyErr_SetString(PyExc_ValueError,"invalid line descriptor");
        return NULL;
    }
    return ret;
}

static void addresses(const uint8_t *src,uint8_t *dst,size_t n,int inverse) {
    memcpy(dst,src,n);
    for (size_t i=0;i+5<=n;i++){
        if (src[i]!=232 && src[i]!=233)continue;
        size_t at=i+1;
        if (src[at+3]==0 || src[at+3]==255) {
            unsigned val=get(src+at,0) | get(src+at+2,0)<<16;
            val=(val+(inverse?0u-(unsigned)at:(unsigned)at))&0x1ffffffu;
            if (val>>24)val|=0xfe000000u;
            for (unsigned j=0;j<4;j++)dst[at+j]=(uint8_t)(val>>(j*8));
        }
        i+=4;
    }
}

static void predict(const uint8_t *src,uint8_t *out,size_t n,unsigned code,
                    unsigned lag,int inverse) {
    unsigned first=(code>>4)&1u,big=(code>>3)&1u,method=code&7u;
    if (first) {out[0]=src[0];++out;++src;--n;}
    if (n&1u)out[n-1]=src[n-1];
    unsigned count=(unsigned)n/2,left=0;
    const uint8_t *words=inverse?out:src;
    for (unsigned i=0;i<count;i++) {
        int pred=(int)left;
        if (lag && i>lag) {
            unsigned above=get(words+2*(i-lag),big);
            if (method==3)pred=(int)((left+above)>>1);
            else {
                pred=(int)(left+above)-(int)get(words+2*(i-lag-1),big);
                if (method==5) {
                    int lo=(int)(left<above?left:above),hi=(int)(left>above?left:above);
                    pred=pred<lo?lo:pred>hi?hi:pred;
                }
            }
        }
        if (inverse) {
            unsigned z=src[i]+256u*src[count+i];
            left=((unsigned)pred+((z>>1)^(0u-(z&1))))&65535u;
            out[2*i+big]=(uint8_t)left;
            out[2*i+(1-big)]=(uint8_t)(left>>8);
        } else {
            left=get(src+2*i,big);
            unsigned d=(left-(unsigned)pred)&65535u;
            unsigned v=(d<<1)^(0u-(d>>15));
            out[i]=(uint8_t)v;
            out[count+i]=(uint8_t)(v>>8);
        }
    }
}

PyObject *aca_signal(PyObject *self,PyObject *args) {
    const uint8_t *src;
    Py_ssize_t n;
    int code,lag,undo;
    if (!PyArg_ParseTuple(args,"y#iip",&src,&n,&code,&lag,&undo))return NULL;
    if (!PyBytes_Check(PyTuple_GetItem(args,0)) || n<1 || n>TILE ||
        !valid((unsigned)code,(unsigned)lag,(size_t)n)){
        PyErr_SetString(PyExc_ValueError,"invalid signal tile");
        return NULL;
    }
    PyObject *ret=PyBytes_FromStringAndSize(NULL,n);
    if (!ret)return NULL;
    uint8_t *out=(uint8_t*)PyBytes_AsString(ret);
    Py_BEGIN_ALLOW_THREADS
    if (code>=32)records(src,out,(size_t)n,(unsigned)code,(unsigned)lag,undo);
    else if (code==1)addresses(src,out,(size_t)n,undo);
    else predict(src,out,(size_t)n,(unsigned)code,(unsigned)lag,undo);
    Py_END_ALLOW_THREADS
    return ret;
}

/* Each descriptor is outside the compressed payload in the same group.
   Mutate only the unpublished decoded bytes owned by the caller. */
int aca_restore_signals(uint8_t *out,size_t size,const uint8_t *tags) {
    uint8_t *tmp=NULL;
    int ok=0;
    for (size_t offset=0;offset<size;offset+=TILE,tags+=3) {
        unsigned code=tags[0],gap=get(tags+1,0);
        if (!code && !gap)continue;
        size_t n=size-offset<TILE?size-offset:TILE;
        if (code!=36 && !valid(code,gap,n))goto done;
        if (!tmp){
            tmp=(uint8_t *)malloc(TILE);
            if (!tmp)goto done;
        }
        memcpy(tmp,out+offset,n);
        if (code==36) {
            if (!lines(tmp,out+offset,n,gap))goto done;
        }
        else if (code>=32)records(tmp,out+offset,n,code,gap,1);
        else if (code==1)addresses(tmp,out+offset,n,1);
        else predict(tmp,out+offset,n,code,gap,1);
    }
    ok=1;
done:
    free(tmp);
    return ok;
}
