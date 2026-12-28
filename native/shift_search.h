/* MIT, ACA contributors. AC24 encoder helpers for phrase_encode.c. */
/* Search four differences from a common origin. At most 32 links are
   inspected in a 2 MiB ring. An entry older than the ring is never read. */
#define SH_RING (1u<<21)
typedef struct { uint32_t *bucket,*link; } ShiftIndex;

static int open_shifts(ShiftIndex *index, unsigned n) {
    index->bucket=(uint32_t*)malloc(SH_RING*sizeof(uint32_t));
    index->link=(uint32_t*)malloc((n<SH_RING?n:SH_RING)*sizeof(uint32_t));
    if (!index->bucket || !index->link) {
        free(index->bucket); free(index->link);
        return 0;
    }
    memset(index->bucket,0xff,SH_RING*sizeof(uint32_t));
    return 1;
}

static void shift_edges(Parse *p, ShiftIndex *index, unsigned i, unsigned row,
                        uint64_t cost, unsigned previous, unsigned limit) {
    const uint8_t *src=p->src;
    const ShiftPrices *s=p->shift;
    if (previous && src[i]!=src[i-previous]) {
        uint8_t diff=(uint8_t)(src[i]-src[i-previous]);
        if ((uint8_t)(src[i+1]-src[i+1-previous])==diff) {
            unsigned l=2;
            while (l<limit && (uint8_t)(src[i+l]-src[i+l-previous])==diff) ++l;
            extend(p,i,cost+(s->trained?0:s->prior[diff]),row,previous,previous,2,l);
        }
    }
    if (limit<5) return;
    uint32_t t=(uint8_t)(src[i+1]-src[i]) | ((uint32_t)(uint8_t)(src[i+2]-src[i])<<8)
        | ((uint32_t)(uint8_t)(src[i+3]-src[i])<<16)
        | ((uint32_t)(uint8_t)(src[i+4]-src[i])<<24);
    unsigned h=(t*UINT32_C(0x9e3779b1))>>(32-21);
    unsigned old=index->bucket[h],seen=4,best=20*UNIT;
    index->link[i&(SH_RING-1)]=old;
    index->bucket[h]=i;
    for (unsigned c=0;c<32 && old<i && i-old<SH_RING;
         ++c,old=index->link[old&(SH_RING-1)]) {
        uint8_t diff=(uint8_t)(src[i]-src[old]);
        if (!diff && seen>48) break;
        unsigned l=1;
        while (l<limit && (uint8_t)(src[i+l]-src[old+l])==diff) ++l;
        if (l<=4) continue;
        int cheaper=s->prior[diff]+2*UNIT<best;
        if (l>seen || (l==seen && cheaper)) {
            if (diff && i-old!=previous) {
                unsigned start=cheaper ? 5 : seen+1;
                extend(p,i,cost+(s->trained?0:s->prior[diff]),row,i-old,previous,start,l);
            }
            seen=l; best=s->prior[diff];
            if (l==limit || l>72) break;
        }
    }
}

static void shift_prior(Parse *p) {
    unsigned nums[256]={0};
    for (unsigned end=p->size;end;) {
        unsigned l=p->length[end],d=p->distance[end];
        end-=l;
        if (l>1) ++nums[(uint8_t)(p->src[end]-p->src[end-d])];
    }
    for (unsigned i=1;i<256;++i) {
        double price=log2((nums[0]+256.0)/(nums[i]+1.0));
        p->shift->prior[i]=(uint32_t)(UNIT*(price<1?1:price>15?15:price)+0.5);
    }
}
