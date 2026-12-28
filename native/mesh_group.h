/* MIT, ACA contributors. Inverse of the complete AC25 geometry directory.
   Included by mesh.c. Range checks here also apply to direct native calls. */
enum { GEOM_ENTRY=24, GEOM_MAX=8192 };

typedef struct {
    uint32_t start,n,u,ref,aux,bytes,body_at;
    int w,k,mode,ids;
    Walk walk;
    Walk *chains[3];
} Span;

static int tag_length(uint32_t n,int w,int k,int mode,uint32_t len) {
    if (mode==RANK || mode==ADJACENT) {
        uint32_t head=mode==ADJACENT;
        return k==1 && len>=n+head && len<=n*(1+w)+head && (len-n-head)%w==0;
    }
    return len==n*w*k;
}

static int read_spans(Span *s,size_t count,const uint8_t *data,size_t len,
                      size_t size,size_t *tail) {
    size_t pos=4+GEOM_ENTRY*count,last=0,assigned=0;
    for (size_t i=0;i<count;++i) {
        const uint8_t *p=data+4+GEOM_ENTRY*i;
        Span *e=s+i;
        e->start=get(p,4);
        e->n=get(p+4,4);
        e->u=get(p+8,4);
        e->ref=get(p+12,4);
        e->aux=get(p+16,4);
        e->w=p[20]; e->k=p[21]; e->mode=p[22]; e->ids=p[23];
        if (!word_width(e->w) || e->k<1 || e->k>64 || e->w*e->k>MAX_STRIDE ||
            e->mode>ALIGNED || !e->n || e->n>MAX_IDS || e->start<last ||
            e->start>=size || e->n>(size-e->start)/(e->w*e->k)) return 0;
        e->bytes=e->n*e->w*e->k;
        e->body_at=(uint32_t)pos;
        last=e->start+e->bytes;
        size_t need;
        if (e->u) {
            if (e->u>=e->n || e->u>MAX_ROWS || e->ref || e->ids>ADJACENT ||
                !tag_length(e->n,id_width(e->u),1,e->ids,e->aux) ||
                e->mode==RANK || e->mode==ADJACENT) return 0;
            need=e->aux+e->u*e->w*e->k;
        } else {
            int tags=e->mode==RANK || e->mode==ADJACENT;
            if (e->ids || (!tags && e->aux)) return 0;
            need=tags?e->aux:e->bytes;
            if (!tag_length(e->n,e->w,e->k,e->mode,(uint32_t)need)) return 0;
        }
        if (e->mode>=ORDER) {
            if (e->w!=4 || e->k>4) return 0;
            if (e->u) {
                if (e->n%3 || e->n>12*e->u) return 0;
            } else if (!e->ref || e->ref>count || e->n>MAX_ROWS) return 0;
        } else if (e->ref) return 0;
        if (need>e->bytes || need>len-pos) return 0;
        pos+=need;
        assigned+=e->bytes;
    }
    if (size-assigned!=len-pos) return 0;
    for (size_t i=0;i<count;++i) if (s[i].ref) {
        Span *ref=s+(s[i].ref-1);
        if (ref->u || ref->ref || ref->k!=1 || ref->mode>ADJACENT ||
            ref->n%3 || ref->n>12*s[i].n) return 0;
    }
    *tail=pos;
    return 1;
}

static int restore_array(const uint8_t *src,size_t len,uint8_t *out,uint32_t n,
                         int w,int k,int mode) {
    if (mode==RANK) return unrank(src,len,out,n,w);
    if (mode==ADJACENT) {
        size_t ignored=0;
        return adjacent(src,len,out,n,w,1,0,&ignored);
    }
    lane(src,out,n,w,k,mode,1);
    return 1;
}

static int restore_table(Span *e,const uint8_t *body,uint8_t *out) {
    int stride=e->w*e->k, iw=id_width(e->u);
    size_t total=e->n*iw;
    uint8_t *indices=(uint8_t*)malloc(total);
    uint8_t *table=(uint8_t*)malloc(e->u*stride);
    int ok=-1;
    if (!indices || !table) goto done;
    ok=restore_array(body,e->aux,indices,e->n,iw,1,e->ids);
    if (ok!=1) goto done;
    body+=e->aux;
    if (e->mode>=ORDER) {
        Walk w={body,table,e->u,e->u,0,e->k,e->mode,1,NULL};
        ok=traverse(&w,indices,total,iw);
        if (ok!=1) goto done;
    } else lane(body,table,e->u,e->w,e->k,e->mode,1);
    for (uint32_t i=0;i<e->n;++i) {
        uint32_t id=get(indices+i*iw,iw);
        if (id>=e->u) {ok=0; break;}
        memcpy(out+i*stride,table+id*stride,(size_t)stride);
    }
done:
    free(indices); free(table);
    return ok;
}

static int restore_group(Span *s,size_t count,const uint8_t *data,size_t tail,
                         uint8_t *out,size_t size) {
    size_t last=0;
    /* Independent arrays are restored straight into their original ranges.
       Link related vertex views to their index stream for a single walk. */
    for (size_t i=0;i<count;++i) {
        Span *e=s+i;
        size_t gap=e->start-last;
        if (gap) memcpy(out+last,data+tail,gap);
        tail+=gap;
        last=e->start+e->bytes;
        uint8_t *dst=out+e->start;
        const uint8_t *body=data+e->body_at;
        if (e->ref) {
            Walk *v=&e->walk;
            v->in=body; v->out=dst;
            v->n=v->last=e->n;
            v->k=e->k; v->mode=e->mode; v->inverse=1;
            int family=e->mode>=PARALLEL?2:e->mode-ORDER;
            Walk **head=&s[e->ref-1].chains[family];
            if (*head && (*head)->n!=v->n) {
                /* Other shapes get their own fully validated traversal. */
                continue;
            }
            v->next=*head;
            *head=v;
        } else {
            int ok=e->u ? restore_table(e,body,dst) :
                restore_array(body,e->aux?e->aux:e->bytes,dst,e->n,e->w,e->k,e->mode);
            if (ok!=1) return ok;
        }
    }
    if (last<size) memcpy(out+last,data+tail,size-last);
    for (size_t i=0;i<count;++i) {
        for (unsigned j=0;j<3;++j) {
            Walk *v=s[i].chains[j];
            if (v) {
                int ok=traverse(v,out+s[i].start,s[i].bytes,s[i].w);
                if (ok!=1) return ok;
            }
        }
    }
    for (size_t i=0;i<count;++i) {
        Span *e=s+i;
        if (e->ref && !e->walk.seen) {
            Span *ref=s+(e->ref-1);
            int ok=traverse(&e->walk,out+ref->start,ref->bytes,ref->w);
            if (ok!=1) return ok;
        }
    }
    return 1;
}

PyObject *aca_mesh_group(PyObject *self,PyObject *args) {
    const uint8_t *data;
    Py_ssize_t len;
    int size;
    if (!PyArg_ParseTuple(args,"y#i",&data,&len,&size)) return NULL;
    if (size<1 || size>MAX_SIZE || len<4 || len>size+4+GEOM_MAX*GEOM_ENTRY) return invalid();
    size_t count=get(data,4),tail=0;
    if (!count || count>GEOM_MAX || 4+count*GEOM_ENTRY>(size_t)len) return invalid();
    Span *s=(Span*)calloc(count,sizeof(Span));
    if (!s) return PyErr_NoMemory();
    if (!read_spans(s,count,data,(size_t)len,(size_t)size,&tail)) {
        free(s);
        return invalid();
    }
    PyObject *result=PyBytes_FromStringAndSize(NULL,size);
    if (!result) {free(s);return NULL;}
    uint8_t *out=(uint8_t*)PyBytes_AsString(result);
    int ok;
    Py_BEGIN_ALLOW_THREADS
    ok=restore_group(s,count,data,tail,out,(size_t)size);
    free(s);
    Py_END_ALLOW_THREADS
    if (ok!=1) {
        Py_DECREF(result);
        return ok<0?PyErr_NoMemory():invalid();
    }
    return result;
}
