/* AC22. Treat words as unsigned bit patterns. Every operation is modular,
   including differencing of NaNs and signed zeros. No floating point. */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#ifdef _MSC_VER
#include <intrin.h>
#define INLINE static __forceinline
#else
#define INLINE static inline
#endif
#define MAX_BYTES (64u << 20)
#define MAX_LAG 4096u
#define SYMS 252u
#define NBITS 13u
#define TOTAL (1u << NBITS)
#define LOWER 65536u
#define MODEL (2 * SYMS)
#define HEAD 20u

typedef struct {
    unsigned w, big, op, rot, lag, scale, columns, unit;
    const uint8_t *model;
} Spec;
INLINE unsigned lg(uint64_t x) {
#ifdef _MSC_VER
    unsigned long b;
#if defined(_M_X64) || defined(_M_ARM64)
    if (_BitScanReverse64(&b, x))
        return (unsigned)b + 1;
#else
    if (_BitScanReverse(&b, (unsigned long)(x >> 32)))
        return (unsigned)b + 33;
    if (_BitScanReverse(&b, (unsigned long)x))
        return (unsigned)b + 1;
#endif
    return 0;
#else
    return x ? 64u - (unsigned)__builtin_clzll(x) : 0;
#endif
}
INLINE unsigned r16(const uint8_t *p) {
    return (unsigned)p[0] + ((unsigned)p[1] << 8);
}
INLINE void w16(uint8_t *p, unsigned x) {
    p[0] = (uint8_t)x;
    p[1] = (uint8_t)(x >> 8);
}
#if defined(_WIN32) || (defined(__BYTE_ORDER__) && __BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__)
INLINE uint32_t r32(const uint8_t *p) {
    uint32_t x;
    memcpy(&x, p, 4);
    return x;
}
INLINE uint64_t r64(const uint8_t *p) {
    uint64_t x;
    memcpy(&x, p, 8);
    return x;
}
INLINE void w32(uint8_t *p, uint32_t x) {
    memcpy(p, &x, 4);
}
INLINE void w64(uint8_t *p, uint64_t x) {
    memcpy(p, &x, 8);
}
#else
INLINE uint32_t r32(const uint8_t *p) {
    return (uint32_t)r16(p) | ((uint32_t)r16(p + 2) << 16);
}
INLINE uint64_t r64(const uint8_t *p) {
    return (uint64_t)r32(p) | ((uint64_t)r32(p + 4) << 32);
}
INLINE void w32(uint8_t *p, uint32_t x) {
    w16(p, (unsigned)x);
    w16(p + 2, (unsigned)(x >> 16));
}
INLINE void w64(uint8_t *p, uint64_t x) {
    w32(p, (uint32_t)x);
    w32(p + 4, (uint32_t)(x >> 32));
}
#endif
INLINE uint64_t swap_word(uint64_t x, unsigned w) {
#ifdef _MSC_VER
    return w == 4 ? _byteswap_ulong((uint32_t)x) : _byteswap_uint64(x);
#else
    return w == 4 ? __builtin_bswap32((uint32_t)x) : __builtin_bswap64(x);
#endif
}
INLINE uint64_t get(const uint8_t *p, unsigned w) {
    return w == 4 ? r32(p) : r64(p);
}
INLINE void put(uint8_t *p, unsigned w, uint64_t x) {
    if (w == 4)
        w32(p, (uint32_t)x);
    else
        w64(p, x);
}
INLINE uint64_t rot(uint64_t x, unsigned bits, unsigned by) {
    return (x >> by) | (x << ((bits - by) & (bits - 1)));
}
static int spec(const uint8_t *p, Py_ssize_t len, Spec *s) {
    if (len < 6)
        return 0;
    s->w = p[0];
    s->big = p[1] & 1;
    s->scale = p[1] >> 4;
    s->columns = p[2] & 32u;
    s->op = p[2] & ~32u;
    s->rot = p[3];
    s->lag = r16(p + 4);
    unsigned start = 6;
    s->unit = 0;
    if (s->scale == 15) {
        if (len < 8)
            return 0;
        start += 2;
        s->unit = r16(p + 6);
        if (s->unit < 2 || s->unit > (s->w == 4 ? 230u : 1993u))
            return 0;
    } else if (s->scale > (s->w == 4 ? 10u : 5u))
        return 0;
    s->model = p + start;
    return (s->w == 4 || s->w == 8) && (p[1] & 15u) < s->w * 2 && s->rot < s->w * 8 &&
           s->op <= 10 && s->lag >= 1 && s->lag <= MAX_LAG && (s->op || s->lag == 1) &&
           (!s->columns || (s->lag >= 2 && s->lag <= 16)) &&
           (s->op < 5 || s->op == 10 || s->lag > 1) &&
           (s->op == 10 ? s->lag <= 16 && len == (Py_ssize_t)(start + 2 * s->w * s->lag)
                        : len == (Py_ssize_t)start);
}
static int immutable(PyObject *args, int i) {
    return PyBytes_Check(PyTuple_GetItem(args, i));
}

/* A reversible swap, even for words that are not floating-point values.
   Exchange a nonzero signed integer q with the bits of the nearest binary
   value for q / 10^places. Restrict |q| to 2^m - 1 so these sets are disjoint
   and rounding back to the nearest integer gives q. The odd divisor 5^k
   eliminates halfway ties in the forward conversion. With m = 23/52 and
   k <= 9/4 both the shifted numerator and the reverse product fit in 64 bits. */
static const unsigned fives[] = {1, 5, 25, 125, 625, 3125, 15625, 78125, 390625, 1953125};
INLINE uint64_t decimal_bits(uint64_t q, unsigned m, int bias, int places, uint64_t d) {
    int e = (int)lg(q) - (int)lg(d);
    if (e >= 0 ? (q < (d << e)) : ((q << (-e)) < d))
        e--;
    unsigned r = (unsigned)((int)m - e);
    uint64_t sig = ((q << r) + (d >> 1)) / d;
    return ((uint64_t)(bias + e - places - 1) << m) + sig;
}
INLINE uint64_t exchange(uint64_t x, unsigned w, unsigned scale) {
    if (!x)
        return 0;
    unsigned m = w == 4 ? 23 : 52;
    int bias = w == 4 ? 127 : 1023;
    uint64_t sign = (uint64_t)1 << (8 * w - 1);
    uint64_t mask = w == 4 ? UINT32_MAX : UINT64_MAX;
    uint64_t unit = (uint64_t)1 << m;
    uint64_t d = fives[scale - 1];
    int places = (int)scale - 1;
    uint64_t q = x & sign ? (0 - x) & mask : x;
    if (q < unit)
        return (x & sign) | decimal_bits(q, m, bias, places, d);
    uint64_t a = x & (sign - 1);
    int shift = bias + (int)m - (int)(a >> m) - places;
    if (shift <= 0 || shift >= 64)
        return x;
    uint64_t prod = ((a & (unit - 1)) | unit) * d;
    q = (prod >> shift) + ((prod >> (shift - 1)) & 1);
    if (q && q < unit && decimal_bits(q, m, bias, places, d) == a)
        return (x & sign) ? (0 - q) & mask : q;
    return x;
}

/* Binary grids often contain exact multiples of powers of two. Exchange
   nonzero integer q and the IEEE representation of q * 2^(u-bias).
   |q| < 2^(m+1). Raw integer words occupy exponent fields 0, 1 and
   the top two fields. The allowed u keeps every image strictly between
   them. Inexact multiples, nonfinite values and all other words stay put
   unless they are the integer side of this bijection. */
INLINE uint64_t binary_grid(uint64_t x, unsigned w, unsigned u) {
    if (!x)
        return 0;
    unsigned m = w == 4 ? 23u : 52u;
    uint64_t sign = (uint64_t)1 << (w * 8 - 1), mask = w == 4 ? UINT32_MAX : UINT64_MAX;
    uint64_t unit = (uint64_t)1 << m;
    uint64_t q = (x & sign) ? (0 - x) & mask : x;
    if (q < 2 * unit) {
        unsigned k = lg(q) - 1;
        return (x & sign) | (((uint64_t)(u + k - 1) << m) + (q << (m - k)));
    }
    uint64_t a = x & (sign - 1);
    unsigned top = (unsigned)(a >> m) - u;
    if (top <= m) {
        unsigned shift = m - top;
        if (!(a & (((uint64_t)1 << shift) - 1))) {
            q = ((a & (unit - 1)) | unit) >> shift;
            return x & sign ? (0 - q) & mask : q;
        }
    }
    return x;
}

/* ops 0 and 1 store words or XORs. 2 through 4 use one lag. Ops 5
   through 9 are separable mixed differences across rows and columns. */
static const unsigned horizontal[11] = {0, 0, 0, 0, 0, 1, 2, 1, 2, 3, 0};
static const unsigned vertical[11] = {0, 0, 1, 2, 3, 1, 1, 2, 2, 1, 0};

/* The optional two-word coefficients are part of the predictor header.
   Walk in physical order with independent modular accumulators per channel. */
INLINE void linear(uint8_t *out, unsigned size, const Spec *s, unsigned w, int subtract) {
    uint64_t level[16], slope[16];
    for (unsigned i = 0; i < s->lag; i++) {
        uint64_t a = get(s->model + 2 * i * w, w), b = get(s->model + (2 * i + 1) * w, w);
        level[i] = subtract ? 0 - a : a;
        slope[i] = subtract ? 0 - b : b;
    }
    /* A one-channel intercept or ramp has no indirect lane dependency. */
    if (s->lag == 1) {
        uint64_t x = level[0], dx = slope[0];
        for (unsigned i = 0; i < size; i += w) {
            put(out + i, w, get(out + i, w) + x);
            x += dx;
        }
        return;
    }
    unsigned channel = 0;
    for (unsigned i = 0; i < size; i += w) {
        put(out + i, w, get(out + i, w) + level[channel]);
        level[channel] += slope[channel];
        if (++channel == s->lag)
            channel = 0;
    }
}

INLINE void forward(uint8_t *out, const uint8_t *src, unsigned size, const Spec *s, unsigned w) {
    unsigned step = w * s->lag, bits = w * 8;
    for (unsigned i = 0; i < size; i += w) {
        uint64_t x = get(src + i, w);
        if (s->big)
            x = swap_word(x, w);
        if (s->scale)
            x = s->unit ? binary_grid(x, w, s->unit) : exchange(x, w, s->scale);
        put(out + i, w, rot(x, bits, s->rot));
    }
    if (s->op == 1) {
        for (unsigned i = size; i > step; i -= w)
            put(out + i - w, w, get(out + i - w, w) ^ get(out + i - w - step, w));
        return;
    }
    if (!s->op)
        return;
    if (s->op == 10)
        linear(out, size, s, w, 1);
    for (unsigned v = 0; v < vertical[s->op]; v++) {
        for (unsigned i = size; i > step; i -= w)
            put(out + i - w, w, get(out + i - w, w) - get(out + i - w - step, w));
    }
    for (unsigned v = 0; v < horizontal[s->op]; v++) {
        for (unsigned i = size; i > w; i -= w)
            put(out + i - w, w, get(out + i - w, w) - get(out + i - 2 * w, w));
    }
    for (unsigned i = 0; i < size; i += w) {
        uint64_t x = get(out + i, w);
        put(out + i, w, (x << 1) ^ (0 - (x >> (bits - 1))));
    }
}
#if !defined(ACA_NO_SIMD) && (defined(__SSE2__) || defined(_M_X64))
#include <emmintrin.h>
#define AC22_SSE2
INLINE __m128i vget(const uint8_t *a) {
    return _mm_loadu_si128((const __m128i *)a);
}
INLINE void vput(uint8_t *a, __m128i v) {
    _mm_storeu_si128((__m128i *)a, v);
}
INLINE __m128i plus(__m128i a, __m128i b, unsigned w, int isxor) {
    if (isxor)
        return _mm_xor_si128(a, b);
    return w == 4 ? _mm_add_epi32(a, b) : _mm_add_epi64(a, b);
}
INLINE void interleave4(__m128i *x, const uint8_t *p, unsigned n) {
    __m128i a = vget(p), b = vget(p + n), c = vget(p + 2 * n), d = vget(p + 3 * n);
    __m128i ab = _mm_unpacklo_epi8(a, b), cd = _mm_unpacklo_epi8(c, d);
    x[0] = _mm_unpacklo_epi16(ab, cd);
    x[1] = _mm_unpackhi_epi16(ab, cd);
    ab = _mm_unpackhi_epi8(a, b);
    cd = _mm_unpackhi_epi8(c, d);
    x[2] = _mm_unpacklo_epi16(ab, cd);
    x[3] = _mm_unpackhi_epi16(ab, cd);
}
#endif
INLINE void gather(uint8_t *a, const uint8_t *src, unsigned size, unsigned w) {
    unsigned count = size / w, i = 0;
#ifdef AC22_SSE2
    for (; i + 16 <= count; i += 16) {
        uint8_t *p = a + i * w;
        __m128i low[4], high[4];
        interleave4(low, src + i, count);
        if (w == 4) {
            for (unsigned j = 0; j < 4; j++)
                vput(p + 16 * j, low[j]);
        } else {
            interleave4(high, src + i + 4 * count, count);
            for (unsigned j = 0; j < 4; j++) {
                vput(p + 32 * j, _mm_unpacklo_epi32(low[j], high[j]));
                vput(p + 32 * j + 16, _mm_unpackhi_epi32(low[j], high[j]));
            }
        }
    }
#endif
    for (; i < count; i++)
        for (unsigned k = 0; k < w; k++)
            a[i * w + k] = src[i + k * count];
}
INLINE void scan(uint8_t *a, unsigned size, unsigned w, unsigned step, int isxor) {
    if (step == w) {
        unsigned i = 0;
#ifdef AC22_SSE2
        __m128i carry = _mm_setzero_si128();
        for (; i + 16 <= size; i += 16) {
            __m128i x = vget(a + i);
            if (w == 4)
                x = plus(x, _mm_slli_si128(x, 4), w, isxor);
            x = plus(x, _mm_slli_si128(x, 8), w, isxor);
            x = plus(x, carry, w, isxor);
            carry = w == 4 ? _mm_shuffle_epi32(x, 255) : _mm_unpackhi_epi64(x, x);
            vput(a + i, x);
        }
#endif
        uint64_t x = i ? get(a + i - w, w) : 0;
        for (; i < size; i += w) {
            uint64_t y = get(a + i, w);
            x = isxor ? x ^ y : x + y;
            put(a + i, w, x);
        }
    } else {
        unsigned i = 0;
#ifdef AC22_SSE2
        if (step == 16 || step == 32) {
            __m128i a0 = _mm_setzero_si128(), a1 = a0;
            for (; i + step <= size; i += step) {
                a0 = plus(a0, vget(a + i), w, isxor);
                vput(a + i, a0);
                if (step == 32) {
                    a1 = plus(a1, vget(a + i + 16), w, isxor);
                    vput(a + i + 16, a1);
                }
            }
        } else if (step == 8 && w == 4) {
            __m128i carry = _mm_setzero_si128();
            for (; i + 16 <= size; i += 16) {
                __m128i x = vget(a + i);
                x = plus(x, _mm_slli_si128(x, 8), w, isxor);
                x = plus(x, carry, w, isxor);
                carry = _mm_unpackhi_epi64(x, x);
                vput(a + i, x);
            }
        } else
#endif
            if (step == 3 * w) {
            uint64_t x = 0, y = 0, z = 0;
            for (; i + 3 * w <= size; i += 3 * w) {
                uint64_t u = get(a + i, w), v = get(a + i + w, w), t = get(a + i + 2 * w, w);
                x = isxor ? x ^ u : x + u;
                y = isxor ? y ^ v : y + v;
                z = isxor ? z ^ t : z + t;
                put(a + i, w, x);
                put(a + i + w, w, y);
                put(a + i + 2 * w, w, z);
            }
        }
        if (i < step)
            i = step;
#ifdef AC22_SSE2
        if (step >= 16)
            for (; i + 16 <= size; i += 16) {
                vput(a + i, plus(vget(a + i), vget(a + i - step), w, isxor));
            }
#endif
        for (; i < size; i += w) {
            uint64_t left = get(a + i - step, w), x = get(a + i, w);
            put(a + i, w, isxor ? left ^ x : left + x);
        }
    }
}
INLINE void unzig(uint8_t *a, unsigned size, unsigned w) {
    unsigned i = 0;
#ifdef AC22_SSE2
    __m128i mask = w == 4 ? _mm_set1_epi32(1) : _mm_set_epi32(0, 1, 0, 1);
    for (; i + 16 <= size; i += 16) {
        __m128i v = vget(a + i), sgn = _mm_and_si128(v, mask), zero = _mm_setzero_si128();
        v = w == 4 ? _mm_xor_si128(_mm_srli_epi32(v, 1), _mm_sub_epi32(zero, sgn))
                   : _mm_xor_si128(_mm_srli_epi64(v, 1), _mm_sub_epi64(zero, sgn));
        vput(a + i, v);
    }
#endif
    for (; i < size; i += w) {
        uint64_t x = get(a + i, w);
        put(a + i, w, (x >> 1) ^ (0 - (x & 1)));
    }
}
INLINE void inverse(uint8_t *a, unsigned size, const Spec *s, unsigned w) {
    unsigned step = s->lag * w, bits = w * 8;
    if (s->op == 1)
        scan(a, size, w, step, 1);
    else if (s->op >= 2) {
        unzig(a, size, w);
        if (s->op == 10)
            linear(a, size, s, w, 0);
        for (unsigned j = 0; j < horizontal[s->op]; j++)
            scan(a, size, w, w, 0);
        for (unsigned j = 0; j < vertical[s->op]; j++)
            scan(a, size, w, step, 0);
    }
    if (s->big || s->rot || s->scale) {
        unsigned i = 0;
#ifdef AC22_SSE2
        if (s->rot && !s->big && !s->scale) {
            __m128i left = _mm_cvtsi32_si128((int)s->rot),
                    right = _mm_cvtsi32_si128((int)(bits - s->rot));
            for (; i + 16 <= size; i += 16) {
                __m128i q = vget(a + i);
                q = w == 4 ? _mm_or_si128(_mm_sll_epi32(q, left), _mm_srl_epi32(q, right))
                           : _mm_or_si128(_mm_sll_epi64(q, left), _mm_srl_epi64(q, right));
                vput(a + i, q);
            }
        }
#endif
        for (; i < size; i += w) {
            uint64_t x = get(a + i, w);
            if (s->rot)
                x = rot(x, bits, bits - s->rot) & (w == 4 ? UINT32_MAX : UINT64_MAX);
            if (s->scale)
                x = s->unit ? binary_grid(x, w, s->unit) : exchange(x, w, s->scale);
            if (s->big)
                x = swap_word(x, w);
            put(a + i, w, x);
        }
    }
}
/* A symbol keeps the leading three bits of a nonzero value. The suffix
   is a single little-endian bit string in forward order. */
typedef struct {
    unsigned start, freq;
} Freq;
INLINE unsigned code(uint64_t x, unsigned *take) {
    unsigned l = lg(x);
    *take = l > 3 ? l - 3 : 0;
    return (*take << 2) + (unsigned)(x >> *take);
}
static int model(const unsigned *hist, Freq *rows, uint8_t *out, unsigned n) {
    unsigned bins = TOTAL, cutoff = 0;
    while (bins) {
        unsigned top = n / bins;
        if (top <= cutoff)
            break;
        unsigned used = 0;
        for (unsigned i = 0; i < SYMS; i++)
            if (hist[i] > cutoff && hist[i] <= top) {
                used++;
                n -= hist[i];
            }
        cutoff = top;
        if (!used)
            break;
        bins -= used;
    }
    unsigned index = 0, remainder = n / 2;
    for (unsigned i = 0; i < SYMS; i++) {
        unsigned f = 0;
        if (hist[i] > cutoff) {
            if (!n)
                return 0;
            uint64_t z = (uint64_t)bins * hist[i] + remainder;
            f = (unsigned)(z / n);
            remainder = (unsigned)(z % n);
        } else if (hist[i])
            f = 1;
        if ((hist[i] && !f) || f > TOTAL - index)
            return 0;
        rows[i].start = index;
        rows[i].freq = f;
        w16(out + 2 * i, f);
        index += f;
    }
    return index == TOTAL;
}

/* Return whether a 16-bit renormalization word must be written. The
   estimator and the real writer use exactly the same state transitions. */
INLINE unsigned push_symbol(uint32_t *lane, Freq f) {
    uint32_t x = *lane;
    unsigned flush = (x >> 16) >= (LOWER >> NBITS) * f.freq;
    if (flush)
        x >>= 16;
    *lane = ((x / f.freq) << NBITS) + x % f.freq + f.start;
    return flush;
}

/* Score both entropy formats in one pass over the residuals. No low-bit
   buffer is materialized for the hundreds of bounded trial encodes. */
PyObject *aca_precision_measure(PyObject *self, PyObject *args) {
    const uint8_t *src;
    Py_ssize_t size;
    int width;
    if (!PyArg_ParseTuple(args, "y#i", &src, &size, &width))
        return NULL;
    if (!immutable(args, 0) || (width != 4 && width != 8) || size < 1 || size > (1 << 20) ||
        size % width)
        return PyErr_Format(PyExc_ValueError, "Invalid numeric sample");
    unsigned w = (unsigned)width, n = (unsigned)size / w;
    PyObject *heads = PyBytes_FromStringAndSize(NULL, n);
    if (!heads)
        return NULL;
    uint8_t *symbols = (uint8_t *)PyBytes_AsString(heads);
    unsigned hist[SYMS] = {0}, low = 0, extra = 0;
    uint8_t table[MODEL];
    Freq rows[SYMS];
    int ok;
    Py_BEGIN_ALLOW_THREADS
    for (unsigned i = 0; i < n; i++) {
        unsigned take = 0, k = code(get(src + i * w, w), &take);
        hist[k]++;
        symbols[i] = (uint8_t)k;
        low += take;
    }
    ok = model(hist, rows, table, n);
    if (ok) {
        uint32_t states[4] = {LOWER, LOWER, LOWER, LOWER};
        for (unsigned i = n; i-- > 0;) {
            extra += 2 * push_symbol(&states[i & 3], rows[symbols[i]]);
        }
    }
    Py_END_ALLOW_THREADS
    if (!ok) {
        Py_DECREF(heads);
        return PyErr_Format(PyExc_ValueError, "Invalid numeric sample model");
    }
    unsigned suffix = 4 + (low + 7) / 8;
    return Py_BuildValue("(y#NII)", (const char *)table, (Py_ssize_t)MODEL, heads, suffix,
                         suffix + 16 + extra);
}

static size_t emit(uint8_t *out, const uint8_t *src, unsigned size, unsigned w, int heads) {
    unsigned hist[SYMS] = {0};
    Freq rows[SYMS];
    unsigned n = size / w, low = 0;
    uint8_t *bits = out + (heads ? n : MODEL) + 4;
    memset(bits, 0, size + 8);
    for (unsigned i = 0; i < size; i += w) {
        uint64_t x = get(src + i, w);
        unsigned count = 0, k = code(x, &count);
        if (heads)
            out[i / w] = (uint8_t)k;
        else
            hist[k]++;
        if (count) {
            unsigned shift = low & 7;
            uint8_t *p = bits + (low >> 3);
            uint64_t part = x & (((uint64_t)1 << count) - 1);
            w64(p, (part << shift) | p[0]);
            if (shift + count > 64)
                p[8] = (uint8_t)(part >> (64 - shift));
            low += count;
        }
    }
    if (heads) {
        w32(out + n, low);
        return n + 4 + ((low + 7) >> 3);
    }
    if (!model(hist, rows, out, n))
        return 0;
    w32(out + MODEL, low);
    uint8_t *state = bits + ((low + 7) >> 3);
    uint8_t *end = state + 16 + 2 * n, *cur = end;
    uint32_t states[4] = {LOWER, LOWER, LOWER, LOWER};
    for (unsigned i = n; i-- > 0;) {
        unsigned count = 0, sym = code(get(src + i * w, w), &count);
        Freq f = rows[sym];
        uint32_t previous = states[i & 3];
        if (push_symbol(&states[i & 3], f)) {
            cur -= 2;
            w16(cur, previous);
        }
    }
    for (unsigned i = 0; i < 4; i++)
        w32(state + 4 * i, states[i]);
    memmove(state + 16, cur, (size_t)(end - cur));
    return (size_t)(state + 16 - out) + (size_t)(end - cur);
}

typedef struct {
    uint16_t freq, index;
    uint8_t top, extra;
} Slot;
static int make_table(const uint8_t *weights, Slot *slots, unsigned width) {
    unsigned count = 0;
    for (unsigned i = 0; i < SYMS; i++) {
        unsigned f = r16(weights + i * 2);
        if (f > TOTAL - count)
            return 0;
        unsigned shift = i >= 8 ? (i >> 2) - 1 : 0;
        unsigned lead = i - (shift << 2);
        if (f && shift + 3 > 8 * width)
            return 0;
        for (unsigned j = 0; j < f; j++) {
            Slot *s = slots + count++;
            s->freq = (uint16_t)f;
            s->index = (uint16_t)j;
            s->top = (uint8_t)lead;
            s->extra = (uint8_t)shift;
        }
    }
    return count == TOTAL;
}
INLINE int read_codes(uint8_t *out, unsigned size, unsigned w, Slot *slots, const uint8_t *src,
                      unsigned length) {
    if (length < HEAD)
        return 0;
    unsigned limit = r32(src);
    if (limit > size * 8u)
        return 0;
    unsigned bytes = (limit + 7) >> 3;
    if (bytes > length - HEAD || ((length - HEAD - bytes) & 1))
        return 0;
    const uint8_t *bits = src + 4, *states = bits + bytes, *cur = states + 16, *end = src + length;
    if ((limit & 7) && (bits[bytes - 1] >> (limit & 7)))
        return 0;
    uint32_t x[4];
    for (unsigned j = 0; j < 4; j++) {
        x[j] = r32(states + 4 * j);
        if (x[j] < LOWER)
            return 0;
    }
    unsigned low = 0;
    for (unsigned i = 0, j = 0; i < size; i += w, j = (j + 1) & 3) {
        uint32_t z = x[j];
        Slot s = slots[z & (TOTAL - 1)];
        z = (z >> NBITS) * s.freq + s.index;
        if (z < LOWER) {
            if (cur == end)
                return 0;
            z = (z << 16) | r16(cur);
            cur += 2;
        }
        x[j] = z;
        unsigned t = s.extra, shift = low & 7;
        if (t > limit - low)
            return 0;
        /* The low stream always ends in 16 bytes of initial states.
           Eight-byte lookahead and the optional ninth byte stay in bounds. */
        const uint8_t *p = bits + (low >> 3);
        uint64_t q = r64(p) >> shift;
        if (shift + t > 64)
            q |= (uint64_t)p[8] << (64 - shift);
        q = (q & (((uint64_t)1 << t) - 1)) | ((uint64_t)s.top << t);
        put(out + i, w, q);
        low += t;
    }
    return cur == end && low == limit && x[0] == LOWER && x[1] == LOWER && x[2] == LOWER &&
           x[3] == LOWER;
}
/* Restore a separate byte plane for each component of interleaved words.
   A partial final record contributes only its complete channels. */
INLINE void gather_columns(uint8_t *dst, const uint8_t *src, unsigned size, unsigned w,
                           unsigned lag) {
    unsigned count = size / w, rows = count / lag, last = count % lag;
    /* Tile the channel writes so one pass touches each output cache line. */
    const unsigned stride_rows = 256;
    const uint8_t *base = src;
    for (unsigned start = 0; start < rows + (unsigned)(last != 0); start += stride_rows) {
        src = base;
        for (unsigned ch = 0; ch < lag; ch++) {
            unsigned n = rows + (unsigned)(ch < last);
            unsigned i = start, end = start + stride_rows;
            if (end > n)
                end = n;
#ifdef AC22_SSE2
            unsigned stride = lag * w;
            for (; i + 16 <= end; i += 16) {
                __m128i lo[4], hi[4];
                interleave4(lo, src + i, n);
                if (w == 8)
                    interleave4(hi, src + i + 4 * n, n);
                for (unsigned j = 0; j < 4; j++) {
                    uint8_t *p = dst + ((i + 4 * j) * lag + ch) * w;
                    if (w == 4) {
                        w32(p, (uint32_t)_mm_cvtsi128_si32(lo[j]));
                        w32(p + stride, (uint32_t)_mm_cvtsi128_si32(_mm_srli_si128(lo[j], 4)));
                        w32(p + 2 * stride, (uint32_t)_mm_cvtsi128_si32(_mm_srli_si128(lo[j], 8)));
                        w32(p + 3 * stride, (uint32_t)_mm_cvtsi128_si32(_mm_srli_si128(lo[j], 12)));
                    } else {
                        __m128i a = _mm_unpacklo_epi32(lo[j], hi[j]),
                                b = _mm_unpackhi_epi32(lo[j], hi[j]);
                        _mm_storel_epi64((__m128i *)p, a);
                        _mm_storel_epi64((__m128i *)(p + stride), _mm_srli_si128(a, 8));
                        _mm_storel_epi64((__m128i *)(p + 2 * stride), b);
                        _mm_storel_epi64((__m128i *)(p + 3 * stride), _mm_srli_si128(b, 8));
                    }
                }
            }
#endif
            for (; i < end; i++)
                for (unsigned j = 0; j < w; j++)
                    dst[(ch + i * lag) * w + j] = src[i + j * n];
            src += w * n;
        }
    }
}
/* An alternative to the frequency table: the high symbols come from
   one Zstd frame, optionally split by channel. The suffix is unchanged. */
INLINE int read_heads(uint8_t *out, unsigned size, unsigned w, const uint8_t *heads,
                      const uint8_t *src, unsigned length) {
    if (length < 4)
        return 0;
    unsigned limit = r32(src), bytes = length - 4, count = size / w, low = 0;
    const uint8_t *bits = src + 4;
    if (limit > size * 8u || (limit + 7) / 8 != bytes ||
        ((limit & 7) && (bits[bytes - 1] >> (limit & 7))))
        return 0;
    /* A single bounded copy protects unaligned loads at the end, including
       the case in which all words consume zero suffix bits. */
    uint8_t tail[17] = {0};
    unsigned cut = bytes > 8 ? bytes - 8 : 0;
    memcpy(tail, bits + cut, bytes - cut);
    for (unsigned i = 0; i < count; i++) {
        unsigned h = heads[i], t = h >= 8 ? (h >> 2) - 1 : 0;
        if (t + 3 > w * 8 || t > limit - low)
            return 0;
        unsigned start = low >> 3, shift = low & 7;
        const uint8_t *p = start < cut ? bits + start : tail + (start - cut);
        uint64_t q = r64(p) >> shift;
        if (w == 8 && shift + t > 64)
            q |= (uint64_t)p[8] << (64 - shift);
        q = (q & (((uint64_t)1 << t) - 1)) | ((uint64_t)(h - (t << 2)) << t);
        put(out + i * w, w, q);
        low += t;
    }
    return low == limit;
}

PyObject *aca_precision_map(PyObject *self, PyObject *args) {
    const uint8_t *src, *params;
    Py_ssize_t size, len;
    Spec s;
    if (!PyArg_ParseTuple(args, "y#y#", &src, &size, &params, &len))
        return NULL;
    if (!immutable(args, 0) || !immutable(args, 1) || !spec(params, len, &s) || size < 1 ||
        size > MAX_BYTES || size % s.w)
        return PyErr_Format(PyExc_ValueError, "Invalid numeric transform");
    PyObject *result = PyBytes_FromStringAndSize(NULL, size);
    if (!result)
        return NULL;
    uint8_t *out = (uint8_t *)PyBytes_AsString(result);
    Py_BEGIN_ALLOW_THREADS
    if (s.w == 4)
        forward(out, src, (unsigned)size, &s, 4);
    else
        forward(out, src, (unsigned)size, &s, 8);
    Py_END_ALLOW_THREADS
    return result;
}

PyObject *aca_precision_ans(PyObject *self, PyObject *args) {
    const uint8_t *src;
    Py_ssize_t size;
    int width, heads = 0;
    if (!PyArg_ParseTuple(args, "y#i|p", &src, &size, &width, &heads))
        return NULL;
    if (!immutable(args, 0) || (width != 4 && width != 8) || size < 1 || size > MAX_BYTES ||
        size % width)
        return PyErr_Format(PyExc_ValueError, "Invalid numeric residuals");
    uint8_t *buf = malloc(MODEL + HEAD + (size_t)size + 2 * (size_t)(size / width));
    if (!buf)
        return PyErr_NoMemory();
    size_t len;
    Py_BEGIN_ALLOW_THREADS
    len = emit(buf, src, (unsigned)size, (unsigned)width, heads);
    Py_END_ALLOW_THREADS
    if (!len) {
        free(buf);
        return PyErr_Format(PyExc_ValueError, "Invalid numeric model");
    }
    PyObject *a = PyBytes_FromStringAndSize((const char *)buf, (Py_ssize_t)len);
    free(buf);
    return a;
}

PyObject *aca_unprecision(PyObject *self, PyObject *args) {
    const uint8_t *src, *params, *weights;
    Py_ssize_t size, len, length, table_size;
    Spec s;
    int heads = 0;
    if (!PyArg_ParseTuple(args, "y#y#y#n|p", &src, &length, &params, &len, &weights, &table_size,
                          &size, &heads))
        return NULL;
    if (!immutable(args, 0) || !immutable(args, 1) || !immutable(args, 2) ||
        !spec(params, len, &s) || size < 1 || size > MAX_BYTES || size % s.w ||
        (heads        ? (table_size != size / s.w || length < 4 || length > 4 + size)
         : table_size ? (s.columns || table_size != MODEL || length < HEAD ||
                         length > HEAD + size + 2 * (size / s.w))
                      : size != length))
        return PyErr_Format(PyExc_ValueError, "Invalid numeric input");
    PyObject *result = PyBytes_FromStringAndSize(NULL, size);
    if (!result)
        return NULL;
    uint8_t *out = (uint8_t *)PyBytes_AsString(result);
    Slot *slots = table_size && !heads ? malloc(TOTAL * sizeof(Slot)) : NULL;
    if (table_size && !heads && !slots) {
        Py_DECREF(result);
        return PyErr_NoMemory();
    }
    int ok = 1;
    Py_BEGIN_ALLOW_THREADS
    if (heads) {
        if (s.w == 4)
            ok = read_heads(out, (unsigned)size, 4, weights, src, (unsigned)length);
        else
            ok = read_heads(out, (unsigned)size, 8, weights, src, (unsigned)length);
    } else if (slots) {
        ok = make_table(weights, slots, s.w);
        if (ok) {
            if (s.w == 4)
                ok = read_codes(out, (unsigned)size, 4, slots, src, (unsigned)length);
            else
                ok = read_codes(out, (unsigned)size, 8, slots, src, (unsigned)length);
        }
    } else if (s.columns) {
        if (s.w == 4)
            gather_columns(out, src, (unsigned)size, 4, s.lag);
        else
            gather_columns(out, src, (unsigned)size, 8, s.lag);
    } else if (s.w == 4)
        gather(out, src, (unsigned)size, 4);
    else
        gather(out, src, (unsigned)size, 8);
    if (ok) {
        if (s.w == 4)
            inverse(out, (unsigned)size, &s, 4);
        else
            inverse(out, (unsigned)size, &s, 8);
    }
    Py_END_ALLOW_THREADS
    free(slots);
    if (!ok) {
        Py_DECREF(result);
        return PyErr_Format(PyExc_ValueError, "Invalid numeric code stream");
    }
    return result;
}

/* Factor a repeated raw pattern out of the word stream. One bits mark
   the entries left for the predictor. Never reserve a sentinel word. */
INLINE unsigned bitmap(uint8_t *map, const uint8_t *src, uint64_t value, unsigned n, unsigned w) {
    unsigned count = 0;
    for (unsigned i = 0; i < n; i += 8) {
        unsigned b = 0;
        unsigned limit = n - i < 8 ? n - i : 8;
        for (unsigned j = 0; j < limit; j++) {
            unsigned active = get(src + (i + j) * w, w) != value;
            b |= active << j;
            count += active;
        }
        map[i >> 3] = (uint8_t)b;
    }
    return count;
}

INLINE void filter(uint8_t *dst, const uint8_t *src, const uint8_t *map, unsigned n, unsigned w) {
    for (unsigned i = 0; i < n; i += 8) {
        unsigned b = map[i >> 3];
        if (!b)
            continue;
        if (b == 255) {
            memcpy(dst, src + i * w, 8 * w);
            dst += 8 * w;
        } else {
            for (unsigned j = 0; b; j++, b >>= 1)
                if (b & 1) {
                    put(dst, w, get(src + (i + j) * w, w));
                    dst += w;
                }
        }
    }
}

PyObject *aca_precision_split(PyObject *self, PyObject *args) {
    const uint8_t *src, *pattern;
    Py_ssize_t size, width;
    if (!PyArg_ParseTuple(args, "y#y#", &src, &size, &pattern, &width))
        return NULL;
    if (!immutable(args, 0) || !immutable(args, 1) || (width != 4 && width != 8) || size <= 0 ||
        size > MAX_BYTES || size % width)
        return PyErr_Format(PyExc_ValueError, "Invalid numeric pattern");
    unsigned w = (unsigned)width, n = (unsigned)(size / width), count;
    PyObject *bits = PyBytes_FromStringAndSize(NULL, (n + 7) / 8);
    if (!bits)
        return NULL;
    uint8_t *map = (uint8_t *)PyBytes_AsString(bits);
    Py_BEGIN_ALLOW_THREADS
    count =
        w == 4 ? bitmap(map, src, get(pattern, 4), n, 4) : bitmap(map, src, get(pattern, 8), n, 8);
    Py_END_ALLOW_THREADS
    PyObject *body = PyBytes_FromStringAndSize(NULL, count * w);
    if (!body) {
        Py_DECREF(bits);
        return NULL;
    }
    uint8_t *dst = (uint8_t *)PyBytes_AsString(body);
    if (count) {
        Py_BEGIN_ALLOW_THREADS
        if (w == 4)
            filter(dst, src, map, n, 4);
        else
            filter(dst, src, map, n, 8);
        Py_END_ALLOW_THREADS
    }
    return Py_BuildValue("(NN)", bits, body);
}

INLINE int fill(uint8_t *dst, const uint8_t *src, const uint8_t *map, uint64_t value, unsigned n,
                unsigned count, unsigned w) {
    unsigned read = 0;
    for (unsigned i = 0; i < n; i += 8) {
        unsigned b = map[i >> 3], limit = n - i < 8 ? n - i : 8;
        if (b == 255 && limit == 8) {
            if (read + 8 > count)
                return 0;
            memcpy(dst + i * w, src + read * w, w * 8);
            read += 8;
        } else if (!b && !value) {
            memset(dst + i * w, 0, w * limit);
        } else {
            for (unsigned j = 0; j < limit; j++, b >>= 1) {
                uint64_t x = value;
                if (b & 1) {
                    if (read == count)
                        return 0;
                    x = get(src + (read++) * w, w);
                }
                put(dst + (i + j) * w, w, x);
            }
            if (b)
                return 0;
        }
    }
    return read == count;
}

PyObject *aca_precision_fill(PyObject *self, PyObject *args) {
    const uint8_t *src, *bits, *pattern;
    Py_ssize_t size, length, width, raw;
    if (!PyArg_ParseTuple(args, "y#y#y#n", &src, &length, &bits, &size, &pattern, &width, &raw))
        return NULL;
    if (!immutable(args, 0) || !immutable(args, 1) || !immutable(args, 2) ||
        (width != 4 && width != 8) || raw <= 0 || raw > MAX_BYTES || raw % width ||
        length % width || length > raw || size != (raw / width + 7) / 8)
        return PyErr_Format(PyExc_ValueError, "Invalid numeric mask");
    PyObject *result = PyBytes_FromStringAndSize(NULL, raw);
    if (!result)
        return NULL;
    uint8_t *dst = (uint8_t *)PyBytes_AsString(result);
    unsigned n = (unsigned)(raw / width), count = (unsigned)(length / width);
    int ok;
    Py_BEGIN_ALLOW_THREADS
    if (width == 4)
        ok = fill(dst, src, bits, get(pattern, 4), n, count, 4);
    else
        ok = fill(dst, src, bits, get(pattern, 8), n, count, 8);
    Py_END_ALLOW_THREADS
    if (!ok) {
        Py_DECREF(result);
        return PyErr_Format(PyExc_ValueError, "Inconsistent numeric mask");
    }
    return result;
}

/* Search displacements independent of file type. All comparisons have
   the same number of valid samples. Favor small lags in exact ties. */
INLINE unsigned depth(uint64_t u, unsigned w) {
    unsigned bits = w * 8;
    uint64_t q = (u << 1) ^ (0 - ((u >> (bits - 1)) & 1));
    return lg(w == 4 ? (uint32_t)q : q);
}
PyObject *aca_precision_lags(PyObject *self, PyObject *args) {
    const uint8_t *src, *params;
    Py_ssize_t size, len;
    Spec s;
    if (!PyArg_ParseTuple(args, "y#y#", &src, &size, &params, &len))
        return NULL;
    if (!immutable(args, 0) || !immutable(args, 1) || !spec(params, len, &s) || size < 256 ||
        size > (1u << 20) || size % s.w)
        return PyErr_Format(PyExc_ValueError, "Invalid numeric probe");
    unsigned n = (unsigned)size / s.w, max = (n - 1) / 3;
    if (max > MAX_LAG)
        max = MAX_LAG;
    uint64_t *x = malloc(n * sizeof(uint64_t));
    if (!x)
        return PyErr_NoMemory();
    unsigned best[3] = {UINT32_MAX, UINT32_MAX, UINT32_MAX}, gaps[3] = {2, 2, 2};
    unsigned shift = 0;
    Py_BEGIN_ALLOW_THREADS
    uint64_t varied = 0;
    for (unsigned i = 0; i < n; i++) {
        uint64_t v = get(src + i * s.w, s.w);
        if (s.big)
            v = swap_word(v, s.w);
        if (s.scale)
            v = s.unit ? binary_grid(v, s.w, s.unit) : exchange(v, s.w, s.scale);
        x[i] = rot(v, s.w * 8, s.rot) & (s.w == 4 ? UINT32_MAX : UINT64_MAX);
        varied |= x[i] ^ x[0];
    }
    if (varied)
        shift = lg(varied & (0 - varied)) - 1;
    unsigned picks[128];
    unsigned start = 2 * max + 1;
    for (unsigned j = 0; j < 128; j++)
        picks[j] = start + (n - start) * (2 * j + 1) / 256;
    for (unsigned k = 2; k <= max; k++) {
        unsigned current[3] = {0, 0, 0};
        for (unsigned j = 0; j < 128; j++) {
            unsigned i = picks[j];
            uint64_t y = x[i] - x[i - k];
            current[0] += depth(y, s.w);
            current[1] += depth(y - (x[i - 1] - x[i - 1 - k]), s.w);
            current[2] += depth(y - (x[i - k] - x[i - 2 * k]), s.w);
        }
        for (unsigned z = 0; z < 3; z++)
            if (current[z] < best[z]) {
                gaps[z] = k;
                best[z] = current[z];
            }
    }
    Py_END_ALLOW_THREADS
    free(x);
    return Py_BuildValue("(IIII)", gaps[0], gaps[1], gaps[2], shift);
}
