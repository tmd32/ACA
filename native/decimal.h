/* MIT, ACA contributors. Bounded AC16/AC17 decimal and grid reconstruction. */
#if defined(_MSC_VER) && defined(_M_X64) && !defined(_M_ARM64EC)
#include <intrin.h>
#endif
#define DEC_MAX INT64_C(999999999999999999)
static const int64_t powers10[]={
    1,10,100,1000,10000,100000,1000000,10000000,100000000,1000000000,
    INT64_C(10000000000),INT64_C(100000000000),INT64_C(1000000000000),
    INT64_C(10000000000000),INT64_C(100000000000000),INT64_C(1000000000000000),
    INT64_C(10000000000000000),INT64_C(100000000000000000)
};
typedef struct {
    Slice extra;
    const uint8_t *codes;
    unsigned left, rows, width, mode, delta;
    int64_t previous;
} DecimalVector;
struct Decimal {
    DecimalVector coarse, residual;
    unsigned scale, precision, shift;
};

static int decimal_vector(DecimalVector *v, unsigned code, Slice data, unsigned rows) {
    if (code>31 || (code&15)>12 || code==16) return 0;
    v->delta=code&16;
    v->mode=code&15;
    v->width=v->mode<2 ? 0 : v->mode-(v->mode<10 ? 1 : 9);
    v->rows=v->left=rows;
    v->codes=data.p;
    size_t bytes=v->width*rows;
    if (data.n<bytes) return 0;
    v->extra.p=data.p+bytes;
    v->extra.n=data.n-bytes;
    return v->mode==1 || v->mode>=10 || !v->extra.n;
}
/* All arithmetic is exact. The scale byte selects a grid, never a host float. */
#define DEC_DIRECT 32
#define DEC_BINARY 64
#define DEC_VIA 96
#define DEC_STEP (INT64_C(1)<<23)
#define DEC_LAST 33
#define DEC_EDGE 32
static int decimal_scale(unsigned s) {
    return s<=17 || s==DEC_DIRECT || (s>=DEC_BINARY && s<=DEC_BINARY+9) ||
        (s>=DEC_VIA && s<=DEC_VIA+9);
}
/* Divide by one of the small fixed powers of ten. The compiler can use
   constant multiply/shift pairs. Rounding resolves ties toward +infinity. */
static int64_t dec_fixed(int64_t x,unsigned p) {
    uint64_t a=(uint64_t)(x<0 ? -x : x);
    a+=(uint64_t)(powers10[p]-(x<0))>>1;
    switch (p) {
        case 0: break;
        case 1: a/=10; break;
        case 2: a/=100; break;
        case 3: a/=1000; break;
        case 4: a/=10000; break;
        case 5: a/=100000; break;
        case 6: a/=1000000; break;
        case 7: a/=10000000; break;
        case 8: a/=100000000; break;
        case 9: a/=1000000000; break;
    }
    return x<0 ? -(int64_t)a : (int64_t)a;
}
/* Exact 64 by 64 product, rounded after a right shift of 0..62 bits.
   Split into 32-bit limbs for compilers without a 128-bit scalar. */
static int dec_project(int64_t n, uint64_t unit, unsigned shift, int64_t *result) {
    uint64_t x=(uint64_t)(n<0 ? -n : n);
#if defined(__SIZEOF_INT128__) && !defined(ACA_PORTABLE_PRODUCT)
    __uint128_t product=(__uint128_t)x*unit;
    uint64_t low=(uint64_t)product,high=(uint64_t)(product>>64);
#elif defined(_MSC_VER) && defined(_M_X64) && !defined(_M_ARM64EC) && !defined(ACA_PORTABLE_PRODUCT)
    uint64_t high;
    uint64_t low=_umul128(x,unit,&high);
#else
    uint64_t x0=(uint32_t)x,x1=x>>32,y0=(uint32_t)unit,y1=unit>>32;
    uint64_t l=x0*y0, a=x1*y0+(l>>32), b=x0*y1+(uint32_t)a;
    uint64_t low=(b<<32)|(uint32_t)l;
    uint64_t high=x1*y1+(a>>32)+(b>>32);
#endif
    if (shift) {
        uint64_t bias=(UINT64_C(1)<<(shift-1))-(n<0);
        low+=bias;
        high+=(low<bias);
        if (high>>shift) return 0;
        low=(low>>shift)|(high<<(64-shift));
    } else if (high) return 0;
    if (low>2*(uint64_t)DEC_MAX) return 0;
    *result=n<0 ? -(int64_t)low : (int64_t)low;
    return 1;
}
static int dec_binary_value(unsigned s,unsigned d,int64_t head,int64_t diff,int64_t *value) {
    int64_t n;
    unsigned v;
    if (s>=DEC_BINARY && s<DEC_VIA) {
        int64_t unit=powers10[s-DEC_BINARY], threshold=DEC_STEP*unit;
        int64_t mag=head<0 ? -head : head;
        if (mag>=2*threshold) return 0;
        v=0;
        if (mag<threshold) {
            /* Find the smallest shift reaching threshold. Cap it at DEC_LAST.
               The magnitude stays strictly below twice the threshold. */
            int64_t cut=threshold-1;
            if (mag<=(cut>>32)) v=DEC_LAST;
            else {
                if (mag<=(cut>>16)) {mag<<=16;v+=16;}
                if (mag<=(cut>>8)) {mag<<=8;v+=8;}
                if (mag<=(cut>>4)) {mag<<=4;v+=4;}
                if (mag<=(cut>>2)) {mag<<=2;v+=2;}
                if (mag<=(cut>>1)) {mag<<=1;v+=1;}
                v++;
            }
            mag=(head<0 ? -head : head)<<v;
        }
        n=dec_fixed(head<0 ? -mag : mag,s-DEC_BINARY);
        if (n==2*DEC_STEP || n== -2*DEC_STEP) {
            if (!v) return 0;
            n/=2;
            v--;
        }
    } else {
        int64_t mag=head<0 ? -head : head;
        if (mag>=(DEC_LAST+2)*DEC_STEP) return 0;
        unsigned band=(unsigned)(mag>>23);
        if (band) band--;
        v=DEC_LAST-band;
        n=head<0 ? head+band*DEC_STEP : head-band*DEC_STEP;
        if (s>=DEC_VIA) {
            /* Expand to a 53-bit grid after rounding to the chosen decimal scale.
               The signed rounding error is at most 2^32. Factoring out n keeps
               the numerator for the correction within 2^61. */
            int64_t unit=powers10[s-DEC_VIA];
            int64_t step=INT64_C(1)<<v;
            uint64_t low=(uint64_t)(n*unit+step/2)&(uint64_t)(step-1);
            int64_t error=step/2-(int64_t)low;
            int64_t factor=INT64_C(1)<<29;
            n=n*factor+dec_fixed(error*factor,s-DEC_VIA);
            v+=29;
        }
    }
    if (s!=DEC_DIRECT) {
        if (diff>= -DEC_EDGE && diff<DEC_EDGE) {
            n+=diff;
            diff=0;
        } else diff+=diff<0 ? DEC_EDGE : -DEC_EDGE;
    }
    if (!dec_project(n,(uint64_t)powers10[d],v,value)) return 0;
    *value+=diff;
    return 1;
}
static int decimal_lane(Column *c) {
    Slice h, tags, first, second;
    if (!take(&c->sizes,15,&h)) return 0;
    unsigned count=le32(h.p),scale=h.p[4],precision=0,shift=0;
    if (c->mode==142) {
        Slice grid;
        if (!take(&c->sizes,2,&grid)) return 0;
        precision=grid.p[0];
        shift=grid.p[1];
        if ((!precision && !shift) || precision>18 || shift>30 || (shift && scale>9)) return 0;
    }
    if (!count || count>2000000 || !decimal_scale(scale) || !take(&c->sizes,count,&tags) ||
        !take(&c->body,le32(h.p+7),&first) || !take(&c->body,le32(h.p+11),&second) ||
        c->body.n) return 0;
    unsigned rows=0;
    for (unsigned i=0;i<count;i++) rows+=(tags.p[i]<254);
    if (!rows) return 0;
    c->grid=(struct Decimal*)calloc(1,sizeof(struct Decimal));
    if (!c->grid) return 0;
    c->body=c->sizes;
    c->sizes=tags;
    c->grid->scale=scale;
    c->grid->precision=precision;
    c->grid->shift=shift;
    return decimal_vector(&c->grid->coarse,h.p[5],first,rows)
        && decimal_vector(&c->grid->residual,h.p[6],second,rows);
}
static int decimal_code(Slice *stream,uint64_t *value) {
    if (!stream->n) return 0;
    unsigned first=*stream->p++;
    stream->n--;
    if (first<128) { *value=first; return 1; }
    uint64_t code=first&127;
    for (unsigned shift=7;shift<=56;shift+=7) {
        if (!stream->n) return 0;
        unsigned b=*stream->p++;
        stream->n--;
        if (!b) return 0;
        code|=(uint64_t)(b&127u)<<shift;
        if (b<128) { *value=code; return 1; }
    }
    return 0;
}
static int decimal_next(DecimalVector *v,int64_t *result) {
    if (!v->left) return 0;
    v->left--;
    if (!v->mode) { *result=0; return 1; }
    uint64_t code=0;
    if (v->mode==1) {
        if (!decimal_code(&v->extra,&code)) return 0;
    } else if (v->mode) {
        code=v->codes[0];
        unsigned n=v->rows;
        if (v->width>1) code|=(uint64_t)v->codes[n]<<8;
        if (v->width>2) code|=(uint64_t)v->codes[2*n]<<16;
        if (v->width>3) code|=(uint64_t)v->codes[3*n]<<24;
        if (v->width>4) {
            for (unsigned j=4;j<v->width;j++) code|=(uint64_t)v->codes[j*n]<<(j*8);
        }
        v->codes++;
        if (v->mode>=10 && code==((UINT64_C(1)<<(8*v->width))-1)) {
            uint64_t extra;
            if (!decimal_code(&v->extra,&extra)) return 0;
            code+=extra;
        }
    }
    if (code>UINT64_C(4)*DEC_MAX) return 0;
    int64_t value=(int64_t)(code>>1)^-(int64_t)(code&1u);
    if (v->delta) value+=v->previous;
    if (value < -DEC_MAX || value > DEC_MAX) return 0;
    *result=v->previous=value;
    return 1;
}
static int decimal_done(const struct Decimal *d) {
    return !d->coarse.left && !d->residual.left && !d->coarse.extra.n && !d->residual.extra.n;
}

static const uint8_t dec_pairs[]=
    "0001020304050607080910111213141516171819"
    "2021222324252627282930313233343536373839"
    "4041424344454647484950515253545556575859"
    "6061626364656667686970717273747576777879"
    "8081828384858687888990919293949596979899";
static void dec_eight(uint8_t *dst,uint32_t a) {
    unsigned x=a/10000,y=a%10000;
    memcpy(dst,dec_pairs+2*(x/100),2);
    memcpy(dst+2,dec_pairs+2*(x%100),2);
    memcpy(dst+4,dec_pairs+2*(y/100),2);
    memcpy(dst+6,dec_pairs+2*(y%100),2);
}
static int decimal_print(uint8_t *out, size_t *pos,size_t size, uint64_t n, unsigned d, unsigned sign) {
    if (d==1 && n<1000 && size-*pos>=5) {
        unsigned a=(unsigned)n, k=1+(a>=100);
        uint8_t *dst=out+*pos;
        *dst='-';
        dst+=sign;
        memcpy(dst,dec_pairs+2*(a/10)+2-k,2);
        dst[k]='.';
        dst[k+1]=(uint8_t)('0'+a%10);
        *pos+=k+2+sign;
        return 1;
    }
    if (!d && n<100 && size-*pos>=3) {
        unsigned a=(unsigned)n, k=1+(a>=10);
        uint8_t *dst=out+*pos;
        *dst='-';
        dst+=sign;
        memcpy(dst,dec_pairs+2*a+2-k,2);
        *pos+=k+sign;
        return 1;
    }
    if (d>0 && d<=6 && n<(uint64_t)powers10[d+3] && size-*pos>=13) {
        uint8_t dst[17]={0};
        uint32_t a=(uint32_t)n;
        unsigned k=1+(a>=powers10[d+1])+(a>=powers10[d+2]);
        dst[0]=(uint8_t)('0'+a/100000000);
        dec_eight(dst+1,a%100000000);
        uint8_t *p=out+*pos;
        *p='-';
        p+=sign;
        memcpy(p,dst+9-d-k,4);
        p[k]='.';
        memcpy(p+k+1,dst+9-d,8);
        *pos+=k+(d+1)+sign;
        return 1;
    }
    uint8_t text[34]={0};
    uint64_t high=n/100000000;
    memcpy(text,dec_pairs+2*(high/100000000),2);
    dec_eight(text+2,(uint32_t)(high%100000000));
    dec_eight(text+10,(uint32_t)(n%100000000));
    unsigned first;
    if (d>=10 && d<=15 && n<UINT64_C(1000)*(uint64_t)powers10[d]) {
        first=17-d-(n>=(uint64_t)powers10[d+1])-(n>=(uint64_t)powers10[d+2]);
    } else {
        first=n<UINT64_C(10000000000) ? 8 : 0;
        if (n<(uint64_t)powers10[14-first]) first+=4;
        if (n<(uint64_t)powers10[16-first]) first+=2;
        if (n<(uint64_t)powers10[17-first]) first++;
        if (first==15 && n<100) first+=1+(n<10);
        if (first>17-d) first=17-d;
    }
    size_t prefix=18-first-d;
    size_t len=18-first+(d!=0)+sign;
    if (len>size-*pos) return 0;
    uint8_t *p=out+*pos;
    *p='-';
    p+=sign;
    if (d && d<=16 && prefix<=3 && size-*pos>=21) {
        memcpy(p,text+first,4);
        p[prefix]='.';
        memcpy(p+prefix+1,text+18-d,16);
    } else {
        memcpy(p,text+first,prefix);
        if (d) {
            p[prefix]='.';
            memcpy(p+prefix+1,text+18-d,d);
        }
    }
    *pos+=len;
    return 1;
}
static int emit_decimal(uint8_t *out,size_t *pos,size_t size,Column *c) {
    if (!c->sizes.n) return 0;
    c->sizes.n--;
    unsigned tag=*c->sizes.p++;
    if (tag==254) {
        if (size-*pos<4)return 0;
        memcpy(out+*pos,"null",4);
        *pos+=4;
        return 1;
    }
    if (tag==255) {
        Slice raw;
        if (!literal(&c->body,&raw) || !raw.n || raw.n>size-*pos) return 0;
        memcpy(out+*pos,raw.p,raw.n);
        *pos+=raw.n;
        return 1;
    }
    struct Decimal *g=c->grid;
    int64_t head, r, value;
    unsigned d=tag&31;
    int trim=g->precision && !d;
    if (g->precision) d=(d ? d : g->precision)-1;
    if (d>17 || !decimal_next(&g->coarse,&head)) return 0;
    if (!g->residual.mode) {
        /* The two vectors are initialized with the same length. */
        g->residual.left=g->coarse.left;
        r=0;
    } else if (!decimal_next(&g->residual,&r)) return 0;
    if (g->shift) {
        if (d>=g->scale) {
            if (!dec_project(head,(uint64_t)powers10[d-g->scale],g->shift,&value)) return 0;
        } else {
            /* The largest divisor is 10^9 * 2^30. Ties round toward +infinity. */
            int64_t unit=powers10[g->scale-d]<<g->shift;
            int64_t scaled=((head<0 ? -head : head)+unit/2-(head<0))/unit;
            value=head<0 ? -scaled : scaled;
        }
        value+=r;
    } else if (g->scale>17) {
        if (!dec_binary_value(g->scale,d,head,r,&value)) return 0;
    } else if (d==g->scale) {
        if (r) return 0;
        value=head;
    } else if (d>g->scale) {
        int64_t unit=powers10[d-g->scale];
        if (r<-(unit/2) || r>(unit-1)/2) return 0;
        /* A rounded head can extend past the last integer by at most one.
           Check before multiplication. Both product and sum fit in int64_t. */
        int64_t cap=powers10[18-d+g->scale];
        if (head < -cap || head > cap) return 0;
        value=head*unit+r;
    } else {
        int64_t unit=powers10[g->scale-d];
        if (r) return 0;
        value=g->scale-d<=9 ? dec_fixed(head,g->scale-d) : head/unit;
        if (value*unit!=head) return 0;
    }
    if (value< -DEC_MAX || value>DEC_MAX || ((tag&128) && value)) return 0;
    if (trim) {
        while (d && !(value%10)) {
            value/=10;
            d--;
        }
    }
    uint64_t magnitude=(uint64_t)(value<0 ? -value : value);
    if (tag&64) {
        if (*pos>=size) return 0;
        out[(*pos)++]='"';
    }
    if (!decimal_print(out,pos,size,magnitude,d,value<0 || (tag&128))) return 0;
    if (tag&32) {
        Slice length,suffix;
        if (!take(&c->body,1,&length) || !take(&c->body,length.p[0],&suffix) ||
            suffix.n<2 || suffix.n>11 || suffix.n>size-*pos ||
            (suffix.p[0]!='e' && suffix.p[0]!='E')) return 0;
        unsigned i=1+(suffix.p[1]=='-' || suffix.p[1]=='+');
        if (i==suffix.n || suffix.n-i>9) return 0;
        for (;i<suffix.n;i++) if (suffix.p[i]<'0' || suffix.p[i]>'9') return 0;
        memcpy(out+*pos,suffix.p,suffix.n);
        *pos+=suffix.n;
    }
    if (tag&64) {
        if (*pos>=size) return 0;
        out[(*pos)++]='"';
    }
    return 1;
}
