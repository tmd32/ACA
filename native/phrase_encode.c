/* MIT, ACA contributors. AC18/AC24 parser and optional repricing of a second path.
   This file is only used when packing. The reader needs no search or training. */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include "shifts.h"
#ifdef _MSC_VER
#include <intrin.h>
#endif

#define UNIT 65536u
#define WINDOW 1024u
#define WALK 96u
#define NONE UINT32_MAX
#define KEYS 65536u
#define CTX 256u
#define EV_CELLS (CTX*PH_EVENTS)
#define PRICE(h,c,x) ((h)->prices[(c)*PH_EVENTS+(x)])
#define DIST(h,l,d) ((h)->prices[EV_CELLS+(l)*PH_DISTANCES+(d)])

typedef struct {
    uint32_t hist[PH_CELLS],prices[PH_CELLS],totals[CTX],global[PH_EVENTS];
    uint8_t context[KEYS],length[PH_MAX_MATCH+1];
} Model;

/* AC24 extends the same bounded AC18 parse. These tables only exist
   when the caller requests translated copies. */
typedef struct {
    int history,trained;
    uint8_t *codes;
    uint32_t prior[256],fees[SH_MAX_EXTRA];
} ShiftPrices;

typedef struct { uint32_t small,large; } Branch;
typedef struct { uint64_t cost; uint32_t distance; uint16_t length; } Choice;
typedef struct {
    const uint8_t *src;
    uint32_t size,*distance;
    uint16_t *length;
    Model *model;
    ShiftPrices *shift;
    unsigned cut,pooled;
    uint8_t order[CTX];
    Choice best[WINDOW],alt[WINDOW];
    uint16_t *parent;
} Parse;

static inline unsigned log_floor(uint32_t n) {
#if defined(__GNUC__) || defined(__clang__)
    return 31u-(unsigned)__builtin_clz(n);
#elif defined(_MSC_VER)
    unsigned long index;
    _BitScanReverse(&index,n);
    return (unsigned)index;
#else
    unsigned b=0;
    while ((n>>=1)!=0) ++b;
    return b;
#endif
}

static inline unsigned key_at(const uint8_t *p, unsigned i) {
    return i>=2 ? ((unsigned)p[i-2]<<8) | p[i-1] : (i?p[0]:0);
}

static void reset_counts(Model *m) {
    memset(m->hist,0,sizeof(m->hist));
    memset(m->totals,0,sizeof(m->totals));
    memset(m->global,0,sizeof(m->global));
}

/* A smoothed fallback keeps symbols not seen in the first parse reachable.
   Totals along the path use 64-bit fixed point, including on 64 MiB inputs. */
static void learn(Model *m, double alpha, double prior) {
    double count=0;
    for (unsigned c=0;c<CTX;++c) count+=m->totals[c];
    for (unsigned c=0;c<CTX;++c) {
        double sum=m->totals[c]+alpha;
        for (unsigned x=0;x<PH_EVENTS;++x) {
            double base=(m->global[x]+1.0)/(count+PH_EVENTS);
            double n=m->hist[c*PH_EVENTS+x]+alpha*base;
            PRICE(m,c,x)=(uint32_t)(0.5+UNIT*log2(sum/n));
        }
    }
    for (unsigned l=0;l<PH_LENGTHS;++l) {
        uint32_t *row=m->hist+EV_CELLS+l*PH_DISTANCES;
        double sum=prior;
        for (unsigned j=0;j<PH_DISTANCES;++j) sum+=row[j];
        for (unsigned j=0;j<PH_DISTANCES;++j)
            DIST(m,l,j)=(uint32_t)(0.5+UNIT*log2(sum/(row[j]+0.5)));
    }
}

static void train(Model *m) { learn(m,128,64); }

static unsigned seed(unsigned key) {
    unsigned a=key&255u,b=key>>8;
    if (a>=167) return b>=167 ? 240 : (a>=180 ? 241 : a);
    return b>=167 ? 242 : a;
}

/* Byte order changes when an alphabet is sorted. Rebuild a popularity
   order for context initialization only. The reader receives the final map
   and uses the same AC18 event decoder as before. */
static void rank_order(Parse *p) {
    uint32_t count[CTX]={0};
    for (unsigned i=0;i<p->size;++i)
        if (!i || p->src[i-1]<p->cut) ++count[p->src[i]];
    for (unsigned i=0;i<p->cut;++i) {
        unsigned rank=0;
        for (unsigned j=0;j<p->cut;++j)
            rank+=count[j]>count[i] || (count[j]==count[i] && j<i);
        p->order[i]=(uint8_t)rank;
    }
}

/* The two most recent bytes distinguish a possible continuation from
   a hot single rank. A pooled trial also separates the first lead byte
   and gives the cold ranks four buckets, leaving room to split rows. */
static unsigned rank_seed(const Parse *p, unsigned key, unsigned active) {
    unsigned a=key&255u,b=key>>8;
    unsigned hot=active-3;
    if (p->pooled) hot=hot*2/3;
    if (hot>p->cut) hot=p->cut;
    if (b>=p->cut) return 0;
    if (a>=p->cut) return p->pooled && hot>8 && a==p->cut ? hot+2 : 1;
    a=p->order[a];
    if (p->pooled && hot>8) {
        --hot;
        if (a>=hot-4) return hot+2-(4*(a-(hot-4))/(p->cut-(hot-4)));
        hot-=4;
    }
    return a<hot ? a+3 : 2;
}

static void initialize(Parse *p) {
    Model *m=p->model;
    if (p->cut) rank_order(p);
    for (unsigned i=0;i<KEYS;++i)
        m->context[i]=(uint8_t)(p->cut ? rank_seed(p,i,CTX) : seed(i));
    for (unsigned z=2;z<=PH_MAX_MATCH;++z) {
        unsigned b=log_floor(z+2)-2;
        m->length[z]=(uint8_t)((b<<2)+((z+2)>>b)-4);
    }
    reset_counts(m);
    for (unsigned i=0;i<p->size;++i) {
        unsigned c=m->context[key_at(p->src,i)],x=p->src[i];
        ++m->totals[c]; ++m->global[x]; ++m->hist[c*PH_EVENTS+x];
    }
    train(m);
    /* Penalize weak initial matches. Refit their actual costs after the
       first pass along with the continuation and distance models. */
    for (unsigned c=0;c<CTX;++c)
        for (unsigned j=0;j<PH_LENGTHS;++j)
            PRICE(m,c,256+j)=(uint32_t)(UNIT*(6.5+0.36*j)+0.5);
    for (unsigned j=EV_CELLS;j<PH_CELLS;++j)
        m->prices[j]=(uint32_t)(UNIT*4.4+0.5);
}

static inline unsigned prefix(const uint8_t *a, const uint8_t *b,
                              unsigned l, unsigned limit) {
    while (l+8<=limit) {
        uint64_t diff=ph_u64(a+l)^ph_u64(b+l);
        if (diff) {
            /* ph_u64 is little-endian even on a big-endian host. */
#if (defined(__GNUC__) || defined(__clang__)) && !defined(ACA_PORTABLE_MASK)
            return l+(unsigned)(__builtin_ctzll(diff)>>3);
#elif defined(_MSC_VER) && defined(_M_X64) && !defined(ACA_PORTABLE_MASK)
            unsigned long bit;
            _BitScanForward64(&bit,diff);
            return l+((unsigned)bit>>3);
#else
            break;
#endif
        }
        l+=8;
    }
    while (l<limit && a[l]==b[l]) ++l;
    return l;
}

#define ALT_PREV 32768u
/* Keep the two cheapest distinct distances, including through literal
   runs. The first entry retains the legacy tie rule on both initial passes. */
static inline void offer(Parse *p, unsigned at, uint64_t cost,
                         unsigned distance, unsigned length) {
    Choice *first=p->best+at,*second=p->alt+at;
    if (cost<first->cost) {
        if (p->parent && first->cost!=UINT64_MAX && first->distance!=distance)
            *second=*first;
        first->cost=cost; first->distance=distance; first->length=(uint16_t)length;
    } else if (p->parent && distance!=first->distance && cost<second->cost) {
        second->cost=cost; second->distance=distance; second->length=(uint16_t)length;
    }
}

static inline void extension(Parse *p, unsigned i, uint64_t cost, unsigned row,
                          unsigned distance, unsigned previous, unsigned start,
                          unsigned stop, unsigned flag) {
    const Model *m=p->model;
    unsigned d=distance==previous ? 0 : 1+log_floor(distance);
    if (d) cost+=(uint64_t)(d-1)*UNIT;
    const ShiftPrices *s=p->shift;
    unsigned code=0,after=0;
    int trained=s && s->trained;
    if (trained) {
        uint8_t diff=(uint8_t)(p->src[i]-p->src[i-distance]);
        after=(((flag ? p->parent[i] : p->length[i])&~ALT_PREV)>1);
        code=d+(diff ? PH_DISTANCES : 0);
        if (diff)
            cost+=s->fees[sh_distance_cells(s->history)+sh_class(d)*256u+diff];
    }
    for (unsigned z=start;z<=stop;) {
        unsigned l=m->length[z];
        unsigned fee=trained ? s->fees[sh_row(s->history,l,previous,after)*SH_DIST+code]
                             : DIST(m,l,d);
        uint64_t next=cost+PRICE(m,row,256+l)+fee+(l>>2)*UNIT;
        offer(p,(i+z)&(WINDOW-1),next,distance,z|flag);
        /* Long runs would otherwise examine hundreds of equivalent tails
           per position. Always include the longest edge and its neighbors. */
        if (z>=48 && z+16<stop) z+=16;
        else if (z>=32 && z+8<stop) z+=8;
        else ++z;
    }
}

static inline void extend(Parse *p, unsigned i, uint64_t cost, unsigned row,
                          unsigned distance, unsigned previous, unsigned start,
                          unsigned stop) {
    extension(p,i,cost,row,distance,previous,start,stop,0);
}

#include "shift_search.h"

/* A traversal finds price-independent increasing match lengths. The previous
   offset, unlike these candidates, belongs to the winning path and must be
   recomputed on each pass. Discard an overfull log and repeat the search. */
typedef struct {
    uint8_t *data;
    size_t size,capacity;
} Matches;

static inline void store32(uint8_t *p, uint32_t x) {
    p[0]=(uint8_t)x; p[1]=(uint8_t)(x>>8);
    p[2]=(uint8_t)(x>>16); p[3]=(uint8_t)(x>>24);
}

/* Each increasing length costs zero or one gap byte in the common case.
   A gap from 255 through 509 gets one more byte. A distance minus one
   fits in 26 bits. Both sides touch the same four initialized bytes, even
   when the next entry starts earlier than that. */
static inline void record_match(uint8_t **to, unsigned distance, unsigned gap) {
    uint8_t *dst=*to;
    unsigned d=distance-1,bytes=(d>=32)+(d>=8192)+(d>=2097152);
    uint32_t code=(d<<3) | (bytes<<1) | (gap!=0);
    store32(dst,code);
    dst+=bytes+1;
    if (gap) {
        *dst++=(uint8_t)(gap<255 ? gap : 255);
        if (gap>=255) *dst++=(uint8_t)(gap-255);
    }
    *to=dst;
}

typedef struct { unsigned d,length; } Edge;
typedef struct { unsigned n; Edge edges[WALK+2u]; } MatchRow;

static inline void remember(MatchRow *row, unsigned distance, unsigned length) {
    if (row) {
        Edge *e=row->edges+row->n++;
        e->d=distance;
        e->length=length;
    }
}

/* Sliding by one position often preserves a suffix of the match list.
   Store it as a single count, even when it spans several distant matches.
   Only the longest item can remain saturated at PH_MAX_MATCH. */
static inline void save_row(uint8_t **to, const MatchRow *a, const MatchRow *b) {
    if (!a) return;
    unsigned copy=0,full=0;
    while (copy<a->n && copy<b->n) {
        Edge x=a->edges[a->n-1-copy],y=b->edges[b->n-1-copy];
        if (x.d!=y.d) break;
        if (x.length+1!=y.length) {
            if (x.length!=PH_MAX_MATCH || y.length!=PH_MAX_MATCH) break;
            full=128;
        }
        ++copy;
    }
    uint8_t *count=(*to)++;
    *count=(uint8_t)(a->n-copy);
    unsigned seen=2;
    for (unsigned j=0;j<a->n-copy;++j) {
        Edge x=a->edges[j];
        record_match(to,x.d,x.length-1-seen);
        seen=x.length;
    }
    if (copy) {
        *count|=128u;
        *(*to)++=(uint8_t)(full|copy);
    }
}

static inline void load_row(uint8_t **from, MatchRow *a, const MatchRow *b) {
    uint8_t *src=*from;
    unsigned head=*src++,seen=2;
    a->n=head&127u;
    for (unsigned j=0;j<a->n;++j) {
        uint32_t v=ph_u32(src);
        unsigned bytes=(v>>1)&3;
        src+=bytes+1;
        Edge *e=a->edges+j;
        e->d=1u+((v & (UINT32_MAX>>(24-8*bytes)))>>3);
        ++seen;
        if (v&1) {
            unsigned gap=*src++;
            if (gap==255) gap+=*src++;
            seen+=gap;
        }
        e->length=seen;
    }
    if (head&128u) {
        unsigned flags=*src++,copy=flags&127u;
        for (unsigned j=b->n-copy;j<b->n;++j) {
            Edge e=b->edges[j];
            if (j+1<b->n || !(flags&128u)) --e.length;
            a->edges[a->n++]=e;
        }
    }
    *from=src;
}

static int parse(Parse *p, Matches *log) {
    MatchRow rows[2]={{0}};
    unsigned n=p->size;
    const uint8_t *src=p->src;
    unsigned bits=log_floor(n);
    /* Keep the latest 3- and 4-byte matches separately. The search tree
       starts at 5 bytes. All three head arrays together use at most 19 MiB. */
    unsigned b3=bits<18 ? bits : 18, b4=bits<19 ? bits : 19;
    unsigned b5=bits<22 ? bits : 22;
    unsigned slots=(1u<<b3)+(1u<<b4)+(1u<<b5);
    uint32_t *dict=NULL,*four=NULL,*five=NULL;
    Branch *tree=NULL;
    int replay=log->size!=0;
    uint8_t *cursor=log->data;
    if (!replay) {
        dict=(uint32_t*)malloc(slots*sizeof(uint32_t));
        tree=(Branch*)malloc(n*sizeof(Branch));
        if (!tree || !dict) {free(tree);free(dict);return 0;}
        /* Allocate optional storage only after the mandatory search arrays.
           An unavailable or exhausted log simply leaves the full traversal. */
        if (log->capacity) {
            cursor=log->data=(uint8_t*)malloc(log->capacity);
            if (!cursor) log->capacity=0;
        }
        memset(dict,0xff,slots*sizeof(uint32_t));
        four=dict+((size_t)1<<b3); five=four+((size_t)1<<b4);
    }
    ShiftIndex index={0};
    if (p->shift && !open_shifts(&index,n)) {
        free(tree); free(dict);
        return 0;
    }
    const uint8_t *literal=p->shift && p->shift->trained ? p->shift->codes : src;
    for (unsigned j=0;j<WINDOW;++j) {
        p->best[j].cost=UINT64_MAX;
        p->alt[j].cost=UINT64_MAX;
    }
    p->best[0].cost=0; p->best[0].distance=0; p->best[0].length=0;
    for (unsigned i=0;i<n;++i) {
        Choice current=p->best[i&(WINDOW-1)];
        p->length[i]=current.length; p->distance[i]=current.distance;
        p->best[i&(WINDOW-1)].cost=UINT64_MAX;
        unsigned row=p->model->context[key_at(src,i)];
        unsigned previous=current.distance;
        uint32_t price=PRICE(p->model,row,literal[i]);
        offer(p,(i+1)&(WINDOW-1),current.cost+price,previous,1);
        if (p->parent) {
            Choice *alt=p->alt+(i&(WINDOW-1));
            /* A costly runner-up is unlikely to regain its deficit. */
            if (alt->cost<=current.cost+16*UNIT) {
                unsigned d=alt->distance;
                p->parent[i]=alt->length;
                offer(p,(i+1)&(WINDOW-1),alt->cost+price,d,1|ALT_PREV);
                if (d && i+1<n && src[i]==src[i-d] && src[i+1]==src[i+1-d]) {
                    unsigned limit2=n-i<PH_MAX_MATCH ? n-i : PH_MAX_MATCH;
                    unsigned l=prefix(src+i,src+i-d,2,limit2);
                    extension(p,i,alt->cost,row,d,d,2,l,ALT_PREV);
                }
            }
            alt->cost=UINT64_MAX;
        }
        unsigned limit=n-i<PH_MAX_MATCH ? n-i : PH_MAX_MATCH;
        if (limit<2) continue;
        unsigned seen=2;
        if (previous && src[i]==src[i-previous] && src[i+1]==src[i+1-previous]) {
            unsigned l=prefix(src+i,src+i-previous,2,limit);
            extend(p,i,current.cost,row,previous,previous,2,l);
        }
        if (p->shift) shift_edges(p,&index,i,row,current.cost,previous,limit);
        if (limit<3) continue;
        MatchRow *last_row=rows+((i&1)^1);
        MatchRow *this_row=NULL;
        if (replay) {
            this_row=rows+(i&1);
            load_row(&cursor,this_row,last_row);
            for (unsigned j=0;j<this_row->n;++j) {
                Edge e=this_row->edges[j];
                if (e.d!=previous)
                    extend(p,i,current.cost,row,e.d,previous,seen+1,e.length);
                seen=e.length;
            }
            continue;
        }
        if (cursor) {
            /* Two short matches and at most one per tree step, with
               up to six bytes each, including room for four-byte reads. */
            if ((size_t)(cursor-log->data)+(WALK+2u)*6u+1u<=log->capacity) {
                this_row=rows+(i&1);
                this_row->n=0;
            } else {
                free(log->data); log->data=cursor=NULL; log->capacity=0;
            }
        }
        uint32_t triple=((uint32_t)src[i]<<16) | ((uint32_t)src[i+1]<<8) | src[i+2];
        unsigned h3=(triple*UINT32_C(0x9e3779b1))>>(32-b3);
        unsigned last3=dict[h3]; dict[h3]=i;
        if (last3<i && prefix(src+i,src+last3,0,3)==3) {
            remember(this_row,i-last3,3);
            if (i-last3!=previous)
                extend(p,i,current.cost,row,i-last3,previous,3,3);
            seen=3;
        }
        if (limit<4) {
            save_row(&cursor,this_row,last_row);
            continue;
        }
        uint32_t quad=ph_u32(src+i);
        unsigned h4=(quad*UINT32_C(0x9e3779b1))>>(32-b4);
        unsigned last4=four[h4]; four[h4]=i;
        if (last4<i && ph_u32(src+last4)==quad) {
            remember(this_row,i-last4,4);
            if (i-last4!=previous)
                extend(p,i,current.cost,row,i-last4,previous,seen+1,4);
            seen=4;
        }
        if (limit<5) {
            save_row(&cursor,this_row,last_row);
            continue;
        }
        uint32_t key=quad^((uint32_t)src[i+4]*UINT32_C(0xab574137));
        unsigned h=(key*UINT32_C(0x9e3779b1))>>(32-b5);
        unsigned old=five[h]; five[h]=i;
        uint32_t *small=&tree[i].small,*large=&tree[i].large;
        unsigned a=0,b=0;
        for (unsigned walk=0;walk<WALK && old<i;++walk) {
            unsigned l=prefix(src+i,src+old,a<b?a:b,limit);
            if (l>seen) {
                remember(this_row,i-old,l);
                if (i-old!=previous)
                    extend(p,i,current.cost,row,i-old,previous,seen+1,l);
                seen=l;
            }
            if (l==limit) {
                *small=tree[old].small; *large=tree[old].large;
                small=NULL;
                break;
            }
            if (src[i+l]<src[old+l]) {
                *large=old; large=&tree[old].small; old=*large; b=l;
            } else {
                *small=old; small=&tree[old].large; old=*small; a=l;
            }
        }
        if (small) {*small=NONE; *large=NONE;}
        save_row(&cursor,this_row,last_row);
    }
    Choice last=p->best[n&(WINDOW-1)];
    p->length[n]=last.length; p->distance[n]=last.distance;
    if (p->parent) {
        /* Ordinary copies can always leave from the cheapest state.
           Transitions from rank two are exclusively literals and repeat
           copies. Both carry the old distance unchanged, so only a second
           length plus this one-bit backpointer is needed per position. */
        for (unsigned end=n;end;) {
            unsigned z=p->length[end];
            unsigned len=z&~ALT_PREV;
            p->length[end]=(uint16_t)len;
            if (z&ALT_PREV) {
                p->length[end-len]=p->parent[end-len];
                p->distance[end-len]=p->distance[end];
            }
            end-=len;
        }
    }
    if (p->shift) {
        shift_prior(p);
        free(index.bucket); free(index.link);
    }
    free(tree); free(dict);
    if (cursor) {
        size_t used=(size_t)(cursor-log->data);
        if (replay && log->size!=used) return 0;
        log->size=used;
    }
    return 1;
}

typedef struct {
    unsigned key,symbol,length,distance,group,off;
} Event;

/* Walk only the winning path. A literal carries the preceding copy distance
   through the ring so a later repeat needs no explicit offset bits. */
static inline Event event_at(const Parse *p, unsigned end) {
    unsigned length=p->length[end], start=end-length;
    Event e;
    e.key=key_at(p->src,start);
    e.length=length; e.distance=p->distance[end];
    e.group=e.off=0;
    if (length==1) {
        e.symbol=p->src[start];
    } else {
        e.group=p->model->length[length];
        e.symbol=256+e.group;
        if (e.distance!=p->distance[start]) e.off=1+log_floor(e.distance);
    }
    return e;
}

#include "shift_encode.h"

static unsigned collect(Parse *p, uint32_t *keys, uint32_t *totals) {
    Model *m=p->model;
    reset_counts(m);
    unsigned extra=0;
    for (unsigned end=p->size;end;) {
        Event e=event_at(p,end);
        end-=e.length;
        unsigned c=m->context[e.key];
        ++m->hist[c*PH_EVENTS+e.symbol];
        ++m->totals[c]; ++m->global[e.symbol];
        if (keys) {
            ++keys[e.key*PH_EVENTS+e.symbol];
            ++totals[e.key];
        }
        if (e.length>1) {
            ++m->hist[EV_CELLS+e.group*PH_DISTANCES+e.off];
            extra+=(e.group>>2)+(e.off ? e.off-1 : 0);
        }
    }
    return extra;
}

typedef struct { double gain; unsigned key; } Split;

static int by_gain(const void *a, const void *b) {
    const Split *x=(const Split*)a,*y=(const Split*)b;
    if (x->gain!=y->gain) return x->gain>y->gain ? -1 : 1;
    return (int)y->key-(int)x->key;
}

static unsigned compact_seed(unsigned key) {
    unsigned a=key&255u,b=key>>8;
    if (a>=167) return b>=167 ? 0 : a>=180 ? 1 : 2+(a<173?a-167:6);
    if (b>=167) return 9;
    if (a>='a' && a<='z') return 10+a-'a';
    if (a==1) return 36;
    if (a==' ') return 37;
    if (a<32) return 38+a%5;
    if (a<65) return 43+a%9;
    return a<97 ? 52 : 53+a%6;
}

/* Refine a bounded two-byte -> context map. Split the most surprising
   continuations first, then reassign rows by their predicted coding cost.
   Rare keys retain their prior to bound the cost of storing the map. */
static int cluster(Parse *p, unsigned active, unsigned post) {
    Model *m=p->model;
    uint32_t *keys=(uint32_t*)calloc(KEYS*PH_EVENTS,sizeof(uint32_t));
    uint32_t *totals=(uint32_t*)calloc(KEYS,sizeof(uint32_t));
    Split *splits=(Split*)malloc(KEYS*sizeof(Split));
    uint32_t *weights=(uint32_t*)malloc(EV_CELLS*sizeof(uint32_t));
    int ok=0;
    if (!keys || !totals || !splits || !weights) goto finish;
    collect(p,keys,totals);
    train(m);
    uint8_t taken[CTX]={0};
    unsigned count=0;
    for (unsigned k=0;k<KEYS;++k) {
        unsigned old=m->context[k];
        unsigned c=old;
        if (!post)
            c=p->cut ? rank_seed(p,k,active) : active<CTX ? compact_seed(k) : old;
        /* The compact AC18 seed uses up to 59 contexts. On small AC24
           groups start with a bounded partition of the previous byte. */
        if (!post && p->shift && active<64u) c=(k&255u)%active;
        m->context[k]=(uint8_t)c;
        if (!totals[k]) continue;
        taken[c]=1;
        if (totals[k]<25) continue;
        double gain=0;
        for (unsigned x=0;x<PH_EVENTS;++x) {
            uint32_t d=keys[k*PH_EVENTS+x];
            if (d) gain+=d*(PRICE(m,old,x)/(double)UNIT+log2(d/(double)totals[k]));
        }
        splits[count].gain=gain;
        splits[count++].key=k;
    }
    qsort(splits,count,sizeof(Split),by_gain);
    unsigned selected=0;
    for (unsigned c=active;c && selected<count;--c)
        if (!taken[c-1]) m->context[splits[selected++].key]=(uint8_t)(c-1);

    for (unsigned iter=0;iter<=3;++iter) {
        memset(m->hist,0,EV_CELLS*sizeof(uint32_t));
        memset(m->totals,0,sizeof(m->totals));
        for (unsigned k=0;k<KEYS;++k) {
            if (!totals[k]) continue;
            unsigned c=m->context[k];
            for (unsigned x=0;x<PH_EVENTS;++x)
                m->hist[c*PH_EVENTS+x]+=keys[k*PH_EVENTS+x];
            m->totals[c]+=totals[k];
        }
        if (post) learn(m,16,13.5); else train(m);
        if (iter==3) break;
        for (unsigned x=0;x<PH_EVENTS;++x)
            for (unsigned c=0;c<active;++c)
                weights[x*CTX+c]=PRICE(m,c,x);
        for (unsigned k=0;k<KEYS;++k) {
            if (totals[k]<(post ? 3u : 14u)) continue;
            uint64_t costs[CTX]={0};
            for (unsigned x=0;x<PH_EVENTS;++x) {
                uint32_t d=keys[k*PH_EVENTS+x];
                if (d) {
                    for (unsigned c=0;c<active;++c)
                        costs[c]+=(uint64_t)d*weights[x*CTX+c];
                }
            }
            unsigned best=m->context[k];
            unsigned fee=post ? 9*UNIT : 5*UNIT;
            uint64_t minimum=costs[best]>fee ? costs[best]-fee : 0;
            for (unsigned c=0;c<active;++c) {
                if (m->totals[c] && costs[c]<minimum) {
                    minimum=costs[c]; best=c;
                }
            }
            m->context[k]=(uint8_t)best;
        }
    }
    ok=1;
finish:
    free(keys); free(totals); free(splits); free(weights);
    return ok;
}

typedef struct { uint16_t freq,start; } Cell;

/* Quantize each used row to an exact power of two. Preserve the support,
   then repair rounding in the direction with the lowest coding penalty. */
static int normalize(const Model *m, unsigned bits, Cell *table, uint8_t *model,
                     const uint32_t *freq, int history) {
    double delta[2049];
    for (unsigned i=1;i<=2048;++i) delta[i]=log2((i+1.0)/i);
    memcpy(model,m->context,KEYS);
    uint8_t *out=model+KEYS;
    unsigned end=history<0 ? CTX+PH_LENGTHS : CTX+sh_rows(history)+SH_DELTA;
    for (unsigned row=0;row<end;++row) {
        unsigned width=row<CTX ? PH_EVENTS : history<0 ? PH_DISTANCES :
                       row<end-SH_DELTA ? SH_DIST : 256u;
        unsigned scale=1u<<(row<CTX ? bits : history<0 ? PH_OFFSET_BITS : SH_BITS);
        uint32_t total=0;
        for (unsigned j=0;j<width;++j) total+=freq[j];
        unsigned used=0;
        for (unsigned j=0;j<width;++j) {
            unsigned q=0;
            if (freq[j]) {
                q=(unsigned)(((uint64_t)freq[j]*scale+total/2)/total);
                if (!q) q=1;
            }
            table[j].freq=(uint16_t)q;
            used+=q;
        }
        while (total && used!=scale) {
            int add=used<scale ? 1 : -1;
            double best=-1e30;
            unsigned hit=width;
            for (unsigned j=0;j<width;++j) {
                unsigned q=table[j].freq;
                if (!q || (q==1 && add<0)) continue;
                double cost=freq[j]*(add>0 ? delta[q] : -delta[q-1]);
                if (cost>=best) {hit=j;best=cost;}
            }
            if (hit==width) return 0;
            table[hit].freq=(uint16_t)(table[hit].freq+add);
            used=(unsigned)((int)used+add);
        }
        unsigned at=0;
        for (unsigned j=0;j<width;++j,out+=2) {
            unsigned q=table[j].freq;
            table[j].start=(uint16_t)at;
            out[0]=(uint8_t)q; out[1]=(uint8_t)(q>>8);
            at+=q;
        }
        table+=width;
        freq+=width;
    }
    return 1;
}

typedef struct {
    uint64_t state;
    uint32_t words,capacity;
    uint8_t *out;
} Writer;

/* First run counts the exact stack space, then replay into one allocation. */
static inline int emit(Writer *w, Cell code, unsigned bits) {
    unsigned f=code.freq;
    uint64_t x=w->state;
    if (!f) return 0;
    if ((x>>(64-bits))>=f) {
        if (w->out && w->words>=w->capacity) return 0;
        if (w->out) store32(w->out+4*w->words,(uint32_t)x);
        ++w->words; x>>=32;
    }
    w->state=((x/f)<<bits)+(x%f)+code.start;
    return 1;
}

static void put_bits(uint8_t *out, unsigned pos, uint32_t value, unsigned width) {
    uint64_t data=(uint64_t)value<<(pos&7);
    unsigned bytes=(width+(pos&7)+7)>>3;
    out+=pos>>3;
    for (unsigned j=0;j<bytes;++j,data>>=8) out[j]|=(uint8_t)data;
}

static int write_events(const Parse *p, const Cell *table, unsigned bits,
                        unsigned extra, Writer *lanes, uint8_t *raw, unsigned *first) {
    unsigned turn=0;
    for (unsigned j=0;j<3;++j) {
        lanes[j].words=0; lanes[j].state=PH_STATE;
    }
    for (unsigned end=p->size;end;) {
        Event e=event_at(p,end);
        end-=e.length;
        if (e.length>1) {
            if (p->shift) {
                ShiftEvent q=displaced(p,e,end);
                unsigned first_delta=EV_CELLS+sh_distance_cells(p->shift->history);
                /* In reverse emission order the shift precedes its flag. */
                if (q.delta && !emit(&lanes[2],table[first_delta+q.band*256u+q.delta],SH_BITS))
                    return 0;
                if (!emit(&lanes[2],table[EV_CELLS+q.group*SH_DIST+q.off],SH_BITS)) return 0;
            } else {
                Cell code=table[EV_CELLS+e.group*PH_DISTANCES+e.off];
                if (!emit(&lanes[2],code,PH_OFFSET_BITS)) return 0;
            }
            unsigned lb=e.group>>2, db=e.off ? e.off-1 : 0;
            if (lb+db>extra) return 0;
            extra-=lb+db;
            if (raw && lb+db) {
                uint32_t low=e.length-ph_length(e.group);
                if (e.off) low|=(e.distance-(1u<<db))<<lb;
                put_bits(raw,extra,low,lb+db);
            }
        }
        unsigned c=p->model->context[e.key];
        unsigned symbol=p->shift && e.length==1 ? p->shift->codes[end] : e.symbol;
        if (!emit(&lanes[turn],table[c*PH_EVENTS+symbol],bits)) return 0;
        turn^=1;
    }
    *first=turn^1;
    return extra==0;
}

static int encode(const Parse *p, Cell *table, unsigned bits, unsigned extra,
                  uint8_t **body, size_t *size) {
    Writer lanes[3]={{0}};
    unsigned first;
    if (!write_events(p,table,bits,extra,lanes,NULL,&first)) return 0;
    size_t raw_size=(extra+7u)/8;
    *size=40+raw_size+4ull*(lanes[0].words+lanes[1].words+lanes[2].words);
    if (*size>(128u<<20)) return 0;
    uint8_t *out=*body=(uint8_t*)calloc(*size,1);
    if (!out) return 0;
    store32(out+12,extra);
    uint8_t *states=out+16+raw_size,*dst=states+24;
    for (unsigned i=0;i<3;++i) {
        Writer *w=&lanes[i==2 ? 2 : i^first];
        store32(out+4*i,w->words);
        store32(states+8*i,(uint32_t)w->state);
        store32(states+8*i+4,(uint32_t)(w->state>>32));
        w->out=dst; w->capacity=w->words; dst+=4*w->words;
    }
    return write_events(p,table,bits,extra,lanes,out+16,&first);
}

typedef struct {
    uint8_t *model,*body;
    size_t size;
} Candidate;

/* Both prices include the entire header. Return the original trial as well
   so Python can count the compressed table even on a basic native build. */
static int materialize(Parse *p, Cell *table, unsigned bits, Candidate *out) {
    unsigned extra=collect(p,NULL,NULL);
    int history=p->shift ? p->shift->history : -1;
    unsigned bytes=p->shift ? sh_model_size(history) : PH_TABLE_BYTES;
    out->model=(uint8_t*)malloc(bytes);
    if (!out->model) return 0;
    uint32_t *freq=p->model->hist;
    if (p->shift) {
        if (!palette(p,out->model+bytes-SH_ORDER_BYTES)) return 0;
        freq=(uint32_t*)malloc(sh_cells(history)*sizeof(*freq));
        if (!freq) return 0;
        learn_shift(p,freq);
    }
    int ok=normalize(p->model,bits,table,out->model,freq,history);
    if (p->shift) free(freq);
    return ok && encode(p,table,bits,extra,&out->body,&out->size);
}

static int build(const uint8_t *src, unsigned n, unsigned bits, unsigned active,
                 unsigned cut, unsigned pooled, int reprice, int history, Candidate *out) {
    Parse p;
    Matches log={0};
#ifndef ACA_NO_MATCH_LOG
    if (reprice && n>=32768) {
        log.capacity=12u*(size_t)n+1024u;
        if (log.capacity>(512u<<20)) log.capacity=512u<<20;
    }
#endif
    p.parent=NULL;
    p.shift=NULL;
    p.size=n; p.src=src; p.cut=cut; p.pooled=pooled;
    p.length=(uint16_t*)malloc((n+1)*sizeof(uint16_t));
    p.distance=(uint32_t*)malloc((n+1)*sizeof(uint32_t));
    p.model=(Model*)malloc(sizeof(Model));
    unsigned cells=history<0 ? PH_CELLS : sh_cells(history);
    Cell *table=(Cell*)malloc(cells*sizeof(Cell));
    int count=0;
    if (!p.length || !p.distance || !p.model || !table) goto done;
    if (history>=0) {
        p.shift=(ShiftPrices*)calloc(1,sizeof(ShiftPrices));
        if (!p.shift) goto done;
        p.shift->history=history;
        p.shift->codes=(uint8_t*)malloc(n);
        if (!p.shift->codes) goto done;
        for (unsigned i=1;i<256;++i) p.shift->prior[i]=8*UNIT;
    }
    initialize(&p);
    if (!parse(&p,&log)) goto done;
    if (n>=32768) {
        if (!cluster(&p,active,0)) {
            if (!log.data) goto done;
            free(log.data);
            memset(&log,0,sizeof(log));
            if (!cluster(&p,active,0)) goto done;
        }
    } else {
        collect(&p,NULL,NULL);
        train(p.model);
    }
    if (!parse(&p,&log) || !materialize(&p,table,bits,out)) goto done;
    count=1;
    if (!reprice || n<32768) goto done;
    /* Learn from the actual second path. A tighter prior here leaves less
       mass for events not used by the previous solution. A failed extra
       allocation may discard this trial, never a completed baseline. */
    if (!cluster(&p,active,1)) goto done;
    if (p.shift) {
        if (!adjust_shifts(&p)) goto done;
    } else learn(p.model,8,13.5);
    p.parent=(uint16_t*)malloc(n*sizeof(uint16_t));
    if (!p.parent || !parse(&p,&log)) goto done;
    if (materialize(&p,table,bits,out+1)) count=2;
done:
    if (p.shift) { free(p.shift->codes); free(p.shift); }
    free(log.data); free(p.parent);
    free(table); free(p.length); free(p.distance); free(p.model);
    return count;
}

static PyObject *encode_args(PyObject *args, int ranked, int reprice, int shifted) {
    const uint8_t *src;
    Py_ssize_t n;
    int bits,active,cut=0,pooled=0,history=-1;
    if (shifted) {
        active=CTX;
        if (!PyArg_ParseTuple(args,"y#i|i",&src,&n,&history,&active)) return NULL;
        if ((unsigned)history>1) {
            PyErr_SetString(PyExc_ValueError,"Invalid AC24 distance model");
            return NULL;
        }
        bits=SH_BITS;
    } else if (ranked) {
        if (!PyArg_ParseTuple(args,"y#iiii",&src,&n,&bits,&active,&cut,&pooled)) return NULL;
    } else if (!PyArg_ParseTuple(args,"y#ii",&src,&n,&bits,&active)) return NULL;
    if (!PyBytes_Check(PyTuple_GetItem(args,0)) || n<5 || n>PH_MAX_BYTES ||
        bits<9 || bits>11 || active<(ranked?16:shifted?4:64) || active>256 ||
        (ranked && (cut<1 || cut>256 || (unsigned)pooled>1))) {
        PyErr_SetString(PyExc_ValueError,shifted ? "Invalid AC24 encoder bounds"
                                                : "Invalid AC18 encoder bounds");
        return NULL;
    }
    Candidate out[2]={{0}};
    Py_ssize_t model_bytes=shifted ? sh_model_size(history) : PH_TABLE_BYTES;
    int count;
    Py_BEGIN_ALLOW_THREADS
    count=build(src,(unsigned)n,(unsigned)bits,(unsigned)active,
                (unsigned)cut,(unsigned)pooled,reprice,history,out);
    Py_END_ALLOW_THREADS
    PyObject *result=NULL;
    if (!count) {
        PyErr_NoMemory();
    } else if (!reprice) {
        result=Py_BuildValue("(y#y#)",(const char*)out[0].model,model_bytes,
                            (const char*)out[0].body,(Py_ssize_t)out[0].size);
    } else {
        result=PyTuple_New(count);
        for (int i=0;result && i<count;++i) {
            PyObject *pair=Py_BuildValue("(y#y#)",(const char*)out[i].model,model_bytes,
                                         (const char*)out[i].body,(Py_ssize_t)out[i].size);
            if (!pair || PyTuple_SetItem(result,i,pair)<0) Py_CLEAR(result);
        }
    }
    for (unsigned i=0;i<2;++i) {free(out[i].body);free(out[i].model);}
    return result;
}

PyObject *aca_encode_phrases(PyObject *self, PyObject *args) {
    return encode_args(args,0,0,0);
}

PyObject *aca_encode_ranked(PyObject *self, PyObject *args) {
    return encode_args(args,1,0,0);
}

PyObject *aca_phrase_candidates(PyObject *self, PyObject *args) {
    return encode_args(args,PyTuple_Size(args)==5,1,0);
}

PyObject *aca_shift_candidates(PyObject *self, PyObject *args) {
    return encode_args(args,0,1,1);
}
