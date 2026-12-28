/* MIT. Shared numeric plane cursor for ordinary and fused AC11 decoding. */
#ifndef ACA_NUMBER_CURSOR
#define ACA_NUMBER_CURSOR
#include <stdint.h>
#include <string.h>
#include <stddef.h>
typedef struct {
    const uint8_t *column;
    size_t total,index,growth;
    uint32_t history[4];
} NumberCursor;

/* Return the number of bytes produced, or 0 on a bad reference. */
static inline size_t put_number(NumberCursor *r,uint8_t *out,size_t left) {
    size_t i=r->index, n=r->total;
    if (i>=n)return 0;
    unsigned step=r->column[i>>10];
    const uint8_t *p=r->column+((n+1023)>>10)+i;
    uint32_t v=(uint32_t)p[0]|(uint32_t)p[n]<<8|(uint32_t)p[2*n]<<16|(uint32_t)p[3*n]<<24;
    if (step) {
        if (step!=1 && step!=2 && step!=4)return 0;
        uint32_t b=(i&1023)>=step ? r->history[(i-step)&3]:0;
        v=b+((v>>1)^(0u-(v&1)));
    }
    if (v>999999999u)return 0;
    r->history[i&3]=v;
    r->index=i+1;
    /* Common small fields need one or two digit-pair copies. If the
       remaining output is short, the scalar path checks the exact length. */
    static const char digits[]=
        "00010203040506070809101112131415161718192021222324"
        "25262728293031323334353637383940414243444546474849"
        "50515253545556575859606162636465666768697071727374"
        "75767778798081828384858687888990919293949596979899";
    if (v<10 && left) {
        out[0]=(uint8_t)('0'+v);
        return 1;
    }
    if (v<100 && left>=2) {
        memcpy(out,digits+2*v,2);
        r->growth++;
        return 2;
    }
    if (v<10000 && left>=4) {
        uint32_t hi=v/100, lo=v-hi*100;
        if (hi<10) out[0]=(uint8_t)('0'+hi);
        else memcpy(out,digits+2*hi,2);
        memcpy(out+1+(hi>=10),digits+2*lo,2);
        r->growth+=2+(hi>=10);
        return 3+(hi>=10);
    }
    uint8_t buf[10];
    size_t z=0;
    do {
        buf[9-z++]=(uint8_t)('0'+v%10);
        v/=10;
    } while(v);
    if (z>left)return 0;
    memcpy(out,buf+10-z,z);
    r->growth+=z-1;
    return z;
}
#endif
