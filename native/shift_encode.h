/* MIT, ACA contributors. Model building for AC24 in phrase_encode.c.
   Every table required for decoding is serialized in the group. */

/* Pick 64 frequent literal values. Rank them in each context using the
   most recent path. Break ties by global rank, then by byte value. */
static int palette(Parse *p, uint8_t *order) {
    uint64_t *prefix=(uint64_t*)malloc(CTX*SH_SLOTS*sizeof(uint64_t));
    if (!prefix) return 0;
    uint8_t *values=order;
    order+=SH_SLOTS;
    unsigned reverse[256],tail=SH_SLOTS;
    Model *m=p->model;
    for (unsigned i=0;i<256;++i) reverse[i]=256;
    for (unsigned j=0;j<SH_SLOTS;++j) {
        unsigned best=256;
        for (unsigned x=0;x<256;++x) {
            if (reverse[x]!=256) continue;
            if (best==256 || m->global[x]>m->global[best]) best=x;
        }
        values[j]=(uint8_t)best;
        reverse[best]=j;
    }
    for (unsigned x=0;x<256;++x) if (reverse[x]==256) reverse[x]=tail++;
    for (unsigned r=0;r<CTX;++r) {
        uint64_t mask=0;
        const uint32_t *hist=m->hist+r*PH_EVENTS;
        for (unsigned j=0;j<SH_SLOTS;++j) {
            unsigned best=SH_SLOTS;
            for (unsigned x=0;x<SH_SLOTS;++x) {
                if ((mask>>x)&1u) continue;
                if (best==SH_SLOTS || hist[values[x]]>hist[values[best]]) best=x;
            }
            order[r*SH_SLOTS+j]=(uint8_t)best;
            prefix[r*SH_SLOTS+best]=mask;
            mask|=UINT64_C(1)<<best;
        }
    }
    /* Precompute one competing literal price per position. The mask
       depends on the source prefix, independently of the final parse. */
    uint64_t prior=0,now=0;
    for (unsigned i=0;i<p->size;++i) {
        if (!(i&(SH_BLOCK-1u))) { prior=now; now=0; }
        unsigned x=reverse[p->src[i]],code=x;
        if (x<SH_SLOTS) {
            unsigned r=m->context[key_at(p->src,i)];
            uint64_t before=prefix[r*SH_SLOTS+x];
            uint64_t hot=prior|now,flag=UINT64_C(1)<<x;
            code=(hot&flag) ? sh_popcount(before&hot) : sh_popcount(before|hot);
            now|=flag;
        }
        p->shift->codes[i]=(uint8_t)code;
    }
    free(prefix);
    return 1;
}

typedef struct { unsigned off,delta,group,band; } ShiftEvent;

static inline ShiftEvent displaced(const Parse *p, Event e, unsigned begin) {
    ShiftEvent q;
    q.delta=(uint8_t)(p->src[begin]-p->src[begin-e.distance]);
    q.off=e.off+(q.delta ? PH_DISTANCES : 0);
    q.group=sh_row(p->shift->history,e.group,p->distance[begin],p->length[begin]>1);
    q.band=sh_class(e.off);
    return q;
}

static void learn_shift(const Parse *p, uint32_t *freq) {
    int history=p->shift->history;
    unsigned delta=EV_CELLS+sh_distance_cells(history);
    memset(freq,0,sh_cells(history)*sizeof(*freq));
    for (unsigned end=p->size;end;) {
        Event e=event_at(p,end);
        end-=e.length;
        unsigned r=p->model->context[e.key];
        unsigned symbol=e.length==1 ? p->shift->codes[end] : e.symbol;
        ++freq[r*PH_EVENTS+symbol];
        if (e.length>1) {
            ShiftEvent q=displaced(p,e,end);
            ++freq[EV_CELLS+q.group*SH_DIST+q.off];
            if (q.delta) ++freq[delta+q.band*256u+q.delta];
        }
    }
}

/* Price the last pass using the actual rank and translation alphabets.
   The model on disk is always refitted to the chosen path. */
static int adjust_shifts(Parse *p) {
    Model *m=p->model;
    ShiftPrices *s=p->shift;
    unsigned rows=sh_rows(s->history);
    uint32_t *freq=(uint32_t*)malloc(sh_cells(s->history)*sizeof(uint32_t));
    uint8_t *order=(uint8_t*)malloc(SH_ORDER_BYTES);
    if (!freq || !order || !palette(p,order)) {
        free(freq); free(order);
        return 0;
    }
    free(order);
    learn_shift(p,freq);
    memset(m->global,0,sizeof(m->global));
    memcpy(m->hist,freq,EV_CELLS*sizeof(uint32_t));
    for (unsigned c=0;c<CTX;++c) {
        unsigned total=0;
        for (unsigned i=0;i<PH_EVENTS;++i) {
            unsigned n=freq[c*PH_EVENTS+i];
            total+=n; m->global[i]+=n;
        }
        m->totals[c]=total;
    }
    learn(m,8,13.5);
    unsigned pos=0;
    for (unsigned j=0;j<rows+SH_DELTA;++j) {
        unsigned width=j<rows ? SH_DIST : 256u;
        unsigned total=0;
        for (unsigned k=0;k<width;++k) total+=freq[EV_CELLS+pos+k];
        for (unsigned k=0;k<width;++k) {
            double fee=log2((total+width*0.25)/(freq[EV_CELLS+pos+k]+0.25));
            s->fees[pos+k]=(uint32_t)(UNIT*fee+0.5);
        }
        pos+=width;
    }
    free(freq);
    s->trained=1;
    return 1;
}
