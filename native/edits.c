#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#if defined(_M_X64) || defined(__SSE2__) || (defined(_M_IX86_FP) && _M_IX86_FP >= 2)
#include <emmintrin.h>
#define EDIT_SSE2 1
#endif
#define MAX_INPUT (1u << 20)
#define MAX_RUNS 32768u
#define NO_POS (MAX_INPUT + 1)
#define SLOTS 4
#define LOG 17
typedef struct {
    uint32_t pos[SLOTS];
} row_t;
typedef struct {
    uint32_t x, y, length;
} run_t;

static uint32_t get16(const uint8_t *a) {
    return (uint32_t)a[0] | ((uint32_t)a[1] << 8);
}
static uint32_t get32(const uint8_t *a) {
    return get16(a) | (get16(a + 2) << 16);
}
static void put16(uint8_t *a, uint32_t v) {
    a[0] = (uint8_t)v;
    a[1] = (uint8_t)(v >> 8);
}
static void put32(uint8_t *a, uint32_t v) {
    put16(a, v);
    put16(a + 2, v >> 16);
}
static int integer(const uint8_t **p, const uint8_t *end, uint32_t *v) {
    uint32_t s = 0;
    for (unsigned shift = 0; shift <= 21; shift += 7) {
        if (*p == end)
            return 0;
        uint32_t x = *(*p)++;
        s |= (x & 127u) << shift;
        if (x < 128) {
            if (shift && !x)
                return 0;
            *v = s;
            return 1;
        }
    }
    return 0;
}
static int32_t signed_code(uint32_t v) {
    /* Integer() emits at most 28 bits. */
    return v & 1 ? -(int32_t)(v >> 1) - 1 : (int32_t)(v >> 1);
}
#define MIN_INPUT 2048u
#define GROUP_LIMIT (128u << 20)
#define SIDE_LIMIT (32u << 20)
#define COUNT_LIMIT 4096u
#define SCRIPT_HEADER 7u
#define ROW_HEADER 20u

/* Construct a zero-padded copy of the referenced rows. A fixed width
   uses no index. For lines, offsets[] holds bounded newline offsets. */
static int rows(uint8_t *dst, uint32_t m, const uint8_t *base, uint32_t n, const uint8_t *src,
                const uint8_t *end, uint32_t *offsets) {
    if (end - src < 4)
        return 0;
    uint32_t width = get16(src), k = get16(src + 2);
    if (!k || k > MAX_RUNS)
        return 0;
    uint32_t count = 0;
    if (width) {
        if (n % width || m != k * width)
            return 0;
        count = n / width;
    } else {
        uint32_t last = 0;
        offsets[0] = 0;
        while (last < n) {
            if (count == MAX_RUNS)
                return 0;
            const uint8_t *hit = (const uint8_t *)memchr(base + last, '\n', n - last);
            offsets[++count] = last = hit ? (uint32_t)(hit - base) + 1 : n;
        }
    }
    if (!count || count > MAX_RUNS)
        return 0;
    unsigned bits = 1;
    while ((1u << bits) < count)
        ++bits;
    const uint8_t *a = src + 4;
    uint32_t packed = (bits * k + 7) / 8;
    if ((size_t)(end - a) < packed)
        return 0;
    const uint8_t *p = a + packed;
    uint32_t q = 0, used = 0, written = 0;
    for (uint32_t i = 0; i < k; ++i) {
        while (used < bits) {
            q |= (uint32_t)*a++ << used;
            used += 8;
        }
        uint32_t rank = q & ((1u << bits) - 1);
        q >>= bits;
        used -= bits;
        if (rank >= count)
            return 0;
        uint32_t x = width ? rank * width : offsets[rank];
        uint32_t size = width ? width : offsets[rank + 1] - x;
        uint32_t length = size;
        if (!width) {
            uint32_t v;
            if (!integer(&p, end, &v))
                return 0;
            int32_t value = (int32_t)size + signed_code(v);
            if (value <= 0)
                return 0;
            length = (uint32_t)value;
        }
        if (length > m - written)
            return 0;
        memcpy(dst + written, base + x, length < size ? length : size);
        written += length;
    }
    return p == end && !q && written == m;
}

static int predict(uint8_t *dst, uint32_t m, const uint8_t *base, uint32_t n, unsigned kind,
                   const uint8_t *src, uint32_t length, uint32_t *offsets) {
    if (kind == 0) {
        if (length)
            return 0;
        memcpy(dst, base, n < m ? n : m);
        if (m > n)
            memset(dst + n, 0, m - n);
        return 1;
    }
    const uint8_t *end = src + length;
    memset(dst, 0, m);
    if (kind == 2)
        return rows(dst, m, base, n, src, end, offsets);
    if (kind != 1)
        return 0;
    int32_t bias = 0, start = 0;
    unsigned count = 0;
    while (src < end) {
        uint32_t amount, code;
        if (++count > MAX_RUNS || !integer(&src, end, &amount) || !integer(&src, end, &code))
            return 0;
        if (!amount || amount > m - (uint32_t)start)
            return 0;
        /* The preceding intersection constrained bias to [-m+1,n-1]. */
        bias += signed_code(code);
        int32_t stop = start + (int32_t)amount;
        int32_t x = start > -bias ? start : -bias;
        int32_t y = stop < (int32_t)n - bias ? stop : (int32_t)n - bias;
        if (x >= y)
            return 0;
        memcpy(dst + x, base + (x + bias), (size_t)(y - x));
        start = stop;
    }
    return (uint32_t)start == m;
}

static inline uint64_t raw64(const uint8_t *p) {
    uint64_t v;
    memcpy(&v, p, 8);
    return v;
}
static inline uint32_t hash8(uint64_t v) {
    v = (v ^ (v >> 31)) * UINT64_C(0x9e3779b185ebca87);
    return (uint32_t)(v >> (64 - LOG));
}
static inline uint32_t equal(const uint8_t *a, const uint8_t *b, uint32_t limit) {
    uint32_t j = 0;
    while (j + 8 <= limit && raw64(a + j) == raw64(b + j))
        j += 8;
    while (j < limit && a[j] == b[j])
        ++j;
    return j;
}
/* Select non-overlapping complete anchors. An explicit same-diagonal candidate
   avoids false references in long runs of repeated labels or zeroes. */
static int anchors(uint8_t const *base, uint32_t n, const uint8_t *src, uint32_t m, run_t *out,
                   row_t *table, uint32_t step, uint32_t keep, uint32_t merge) {
    for (uint32_t j = 0; j + 8 <= n; j += step) {
        uint64_t x = raw64(base + j);
        uint32_t *p = table[hash8(x)].pos;
        for (unsigned k = SLOTS - 1; k > 0; --k)
            p[k] = p[k - 1];
        p[0] = j + 1;
    }
    unsigned count = 0, end = 0;
    int bias = 0;
    for (uint32_t i = 0; i + 8 <= m;) {
        uint32_t y = i + (uint32_t)bias, best = 0, at = NO_POS;
        uint64_t key = raw64(src + i);
        if (y <= n - 8 && raw64(base + y) == key) {
            at = y;
            best = equal(base + y, src + i, (n - y < m - i ? n - y : m - i));
        }
        if (best < keep) {
            uint32_t *p = table[hash8(key)].pos;
            for (unsigned k = 0; k < SLOTS && p[k]; ++k) {
                uint32_t pos = p[k] - 1;
                if (raw64(base + pos) != key)
                    continue;
                uint32_t len = equal(base + pos, src + i, (n - pos < m - i ? n - pos : m - i));
                if (len > best) {
                    at = pos;
                    best = len;
                }
            }
        }
        if (best < keep) {
            ++i;
            continue;
        }
        uint32_t start = i;
        while (start > end && at > 0 && base[at - 1] == src[start - 1]) {
            --at;
            --start;
        }
        if (count && bias == (int)at - (int)start && start - end <= merge)
            out[count - 1].length = i + best - out[count - 1].x;
        else {
            if (count >= MAX_RUNS)
                return -1;
            out[count].x = start;
            out[count].y = at;
            out[count].length = i + best - start;
            ++count;
        }
        bias = (int)at - (int)start;
        i += best;
        end = i;
    }
    return (int)count;
}

PyObject *aca_edit_anchors(PyObject *self, PyObject *args) {
    const uint8_t *base, *src;
    Py_ssize_t n, m;
    int step, keep, merge;
    if (!PyArg_ParseTuple(args, "y#y#iii", &base, &n, &src, &m, &step, &keep, &merge))
        return NULL;
    if (!PyBytes_Check(PyTuple_GetItem(args, 0)) || !PyBytes_Check(PyTuple_GetItem(args, 1)) ||
        n < 8 || m < 8 || n > MAX_INPUT || m > MAX_INPUT || step < 1 || step > 32 || keep < 8 ||
        keep > 1024 || merge < 0 || merge > MAX_INPUT)
        return PyErr_Format(PyExc_ValueError, "Invalid anchor search bounds");
    row_t *table = (row_t *)calloc(1u << LOG, sizeof(row_t));
    run_t *out = (run_t *)malloc(MAX_RUNS * sizeof(run_t));
    if (!table || !out) {
        free(out);
        free(table);
        return PyErr_NoMemory();
    }
    int k;
    Py_BEGIN_ALLOW_THREADS k = anchors(base, (unsigned)n, src, (unsigned)m, out, table,
                                       (unsigned)step, (unsigned)keep, (unsigned)merge);
    Py_END_ALLOW_THREADS free(table);
    if (k < 0)
        k = 0;
    PyObject *result = PyBytes_FromStringAndSize(NULL, (Py_ssize_t)k * 12);
    if (result) {
        uint8_t *p = (uint8_t *)PyBytes_AsString(result);
        for (int i = 0; i < k; ++i, p += 12) {
            put32(p, out[i].x);
            put32(p + 4, out[i].y);
            put32(p + 8, out[i].length);
        }
    }
    free(out);
    return result;
}

static int stride(uint32_t w) {
    switch (w) {
    case 2:
    case 3:
    case 4:
    case 6:
    case 8:
    case 12:
    case 16:
    case 20:
    case 24:
    case 28:
    case 32:
    case 40:
    case 48:
    case 56:
    case 64:
        return 1;
    default:
        return 0;
    }
}

/* The sparse forms only add nonzero differences. For word residuals,
   use an initially zero scratch vector and add each complete word later. */
/* Starts of runs in power-of-two tiles. The tile counts and all lengths
   are followed by bit-packed positions inside tiles and the nonzero bytes. */
static int band_inverse(uint8_t *dst, uint32_t m, const uint8_t *src, const uint8_t *end) {
    if (src == end)
        return 0;
    unsigned k = *src++;
    if (!k || k > 16)
        return 0;
    uint32_t tiles = ((m - 1) >> k) + 1;
    if ((size_t)(end - src) < tiles)
        return 0;
    uint32_t runs = 0;
    for (uint32_t t = 0; t < tiles; ++t) {
        runs += src[t];
        if (runs > (m + 1) / 2)
            return 0;
    }
    const uint8_t *lengths = src + tiles, *p = lengths;
    uint32_t total = 0;
    for (uint32_t i = 0; i < runs; ++i) {
        uint32_t length;
        if (!integer(&p, end, &length) || !length || length > m - total)
            return 0;
        total += length;
    }
    uint32_t packed = (runs * k + 7) / 8;
    if ((size_t)(end - p) != packed + total)
        return 0;
    const uint8_t *values = p + packed;
    uint32_t stop = 0, used = 0, q = 0;
    for (uint32_t t = 0; t < tiles; ++t) {
        for (unsigned j = 0; j < src[t]; ++j) {
            uint32_t length;
            if (!integer(&lengths, end, &length))
                return 0;
            while (used < k) {
                q |= (uint32_t)*p++ << used;
                used += 8;
            }
            uint32_t start = (t << k) | (q & ((1u << k) - 1));
            q >>= k;
            used -= k;
            if ((stop && start <= stop) || start >= m || length > m - start)
                return 0;
            stop = start + length;
            for (uint32_t i = start; i < stop; ++i) {
                uint32_t d = *values++;
                if (!d)
                    return 0;
                dst[i] = (uint8_t)(dst[i] + d);
            }
        }
    }
    return q == 0 && values == end;
}

static int sparse(uint8_t *dst, uint32_t m, uint32_t code, const uint8_t *src, const uint8_t *end) {
    if (code == 5)
        return band_inverse(dst, m, src, end);
    if (code == 2) {
        uint32_t blocks = (m + 255) / 256, count = 0;
        if ((size_t)(end - src) < blocks)
            return 0;
        for (uint32_t i = 0; i < blocks; ++i)
            count += src[i];
        if ((size_t)(end - src) != blocks + 2 * count)
            return 0;
        const uint8_t *pos = src + blocks;
        for (uint32_t i = 0; i < blocks; ++i) {
            int last = -1;
            for (unsigned j = 0; j < src[i]; ++j) {
                uint32_t low = *pos, at = 256 * i + low;
                unsigned v = pos[count];
                if ((int)low <= last || at >= m || !v)
                    return 0;
                last = (int)low;
                dst[at] = (uint8_t)(dst[at] + v);
                ++pos;
            }
        }
        return 1;
    }
    if (end - src < 4)
        return 0;
    unsigned count = get32(src);
    src += 4;
    if (count > m)
        return 0;
    uint32_t offset = 0;
    if (code == 1) {
        if ((size_t)(end - src) < 2 * count)
            return 0;
        const uint8_t *values = end - count;
        for (unsigned i = 0; i < count; ++i) {
            uint32_t gap;
            if (!integer(&src, values, &gap) || gap >= m - offset || !values[i])
                return 0;
            offset += gap;
            dst[offset] = (uint8_t)(dst[offset] + values[i]);
            ++offset;
        }
        return src == values;
    }
    if (code != 3 && code != 4)
        return 0;
    const uint8_t *p = src;
    uint32_t ignored;
    for (unsigned i = 0; i < count; ++i)
        if (!integer(&p, end, &ignored))
            return 0;
    const uint8_t *low = p;
    if (code == 4) {
        if ((size_t)(end - p) < count)
            return 0;
        p += count;
    }
    const uint8_t *lengths = p;
    for (unsigned i = 0; i < count; ++i)
        if (!integer(&p, end, &ignored))
            return 0;
    for (unsigned i = 0; i < count; ++i) {
        uint32_t gap, len;
        if (!integer(&src, end, &gap) || !integer(&lengths, end, &len))
            return 0;
        if (code == 4) {
            if (gap > m / 256)
                return 0;
            gap = (gap << 8) | low[i];
        }
        if ((i && !gap) || gap >= m - offset)
            return 0;
        offset += gap;
        if (!len || len > m - offset || len > (size_t)(end - p))
            return 0;
        for (unsigned j = 0; j < len; ++j) {
            if (!p[j])
                return 0;
            dst[offset + j] = (uint8_t)(dst[offset + j] + p[j]);
        }
        p += len;
        offset += len;
    }
    return p == end;
}

/* A lane mask followed by complete planes. The remaining nonzero bytes
   use monotone gaps, disjoint from every explicitly coded plane. */
static int columns(uint8_t *tmp, uint32_t m, uint32_t width, const uint8_t *src,
                   const uint8_t *end) {
    if (!stride(width) || end - src < 12)
        return 0;
    uint64_t mask = get32(src) | ((uint64_t)get32(src + 4) << 32);
    src += 8;
    if (!mask || (width < 64 && (mask >> width)))
        return 0;
    memset(tmp, 0, m);
    for (uint32_t i = 0; i < width; ++i) {
        if (!((mask >> i) & 1))
            continue;
        uint32_t amount = (m - 1 - i) / width + 1;
        if ((size_t)(end - src) < amount)
            return 0;
        for (uint32_t j = i; j < m; j += width)
            tmp[j] = *src++;
    }
    if (end - src < 4)
        return 0;
    uint32_t count = get32(src), at = 0;
    src += 4;
    if (count > m || (size_t)(end - src) < 2 * count)
        return 0;
    const uint8_t *values = end - count;
    for (uint32_t i = 0; i < count; ++i) {
        uint32_t gap;
        if (!integer(&src, values, &gap) || gap >= m - at || !values[i])
            return 0;
        at += gap;
        if ((mask >> (at % width)) & 1)
            return 0;
        tmp[at++] = values[i];
    }
    return src == values;
}

static void inverse_words(uint8_t *dst, const uint8_t *values, uint32_t m, unsigned word) {
    uint32_t i = 0;
#ifdef EDIT_SSE2
    /* SSE2 is baseline on x86-64. Unaligned loads respect complete words.
       Other targets and the tail use the same unsigned scalar inverse. */
    const __m128i zeros = _mm_setzero_si128();
    if (word == 4) {
        const __m128i one = _mm_set1_epi32(1);
        for (; i + 16 <= m; i += 16) {
            __m128i v = _mm_loadu_si128((const __m128i *)(values + i));
            __m128i bits = _mm_sub_epi32(zeros, _mm_and_si128(v, one));
            __m128i d = _mm_xor_si128(_mm_srli_epi32(v, 1), bits);
            __m128i base = _mm_loadu_si128((const __m128i *)(dst + i));
            _mm_storeu_si128((__m128i *)(dst + i), _mm_add_epi32(base, d));
        }
    } else if (word == 2) {
        const __m128i one = _mm_set1_epi16(1);
        for (; i + 16 <= m; i += 16) {
            __m128i v = _mm_loadu_si128((const __m128i *)(values + i));
            __m128i bits = _mm_sub_epi16(zeros, _mm_and_si128(v, one));
            __m128i d = _mm_xor_si128(_mm_srli_epi16(v, 1), bits);
            __m128i base = _mm_loadu_si128((const __m128i *)(dst + i));
            _mm_storeu_si128((__m128i *)(dst + i), _mm_add_epi16(base, d));
        }
    } else {
        for (; i + 16 <= m; i += 16) {
            __m128i v = _mm_loadu_si128((const __m128i *)(values + i));
            __m128i base = _mm_loadu_si128((const __m128i *)(dst + i));
            _mm_storeu_si128((__m128i *)(dst + i), _mm_add_epi8(base, v));
        }
    }
#endif
    if (word == 4) {
        for (; i + 4 <= m; i += 4) {
            uint32_t q = get32(values + i);
            uint32_t d = (q >> 1) ^ (0u - (q & 1));
            put32(dst + i, get32(dst + i) + d);
        }
    } else if (word == 2) {
        for (; i + 2 <= m; i += 2) {
            uint32_t q = get16(values + i);
            uint32_t d = (q >> 1) ^ (0u - (q & 1));
            put16(dst + i, get16(dst + i) + d);
        }
    }
    for (; i < m; ++i)
        dst[i] = (uint8_t)(dst[i] + values[i]);
}
static int apply(uint8_t *dst, uint32_t m, const uint8_t *base, uint32_t n, const uint8_t *src,
                 uint32_t len, uint32_t *offsets, uint8_t *tmp) {
    if (len < SCRIPT_HEADER || len > 2 * m + 64)
        return 0;
    unsigned kind = src[0], word = src[1], code = src[2];
    uint32_t length = get32(src + 3);
    if ((word != 1 && word != 2 && word != 4) || length > len - SCRIPT_HEADER)
        return 0;
    if (!predict(dst, m, base, n, kind, src + SCRIPT_HEADER, length, offsets))
        return 0;
    const uint8_t *body = src + SCRIPT_HEADER + length, *end = src + len;
    if (code >= 96) {
        if (!columns(tmp, m, code - 96, body, end))
            return 0;
        body = tmp;
    } else if (!code || code >= 16) {
        if ((uint32_t)(end - body) != m)
            return 0;
        if (code) {
            uint32_t w = code - 16;
            if (!stride(w))
                return 0;
            for (uint32_t i = 0; i < w; ++i) {
                for (uint32_t j = i; j < m; j += w)
                    tmp[j] = *body++;
            }
            body = tmp;
        }
    } else {
        if (word == 1)
            return sparse(dst, m, code, body, end);
        memset(tmp, 0, m);
        if (!sparse(tmp, m, code, body, end))
            return 0;
        body = tmp;
    }
    inverse_words(dst, body, m, word);
    return 1;
}

/* One closed-group edit. The reader provides an already checked reference. */
PyObject *aca_apply_edit(PyObject *self, PyObject *args) {
    const uint8_t *base, *script;
    Py_ssize_t n, l;
    int m;
    if (!PyArg_ParseTuple(args, "y#iy#", &base, &n, &m, &script, &l))
        return NULL;
    if (!PyBytes_Check(PyTuple_GetItem(args, 0)) || !PyBytes_Check(PyTuple_GetItem(args, 2)) ||
        n < MIN_INPUT || n > MAX_INPUT || m < 0 || (unsigned)m < MIN_INPUT ||
        (unsigned)m > MAX_INPUT || n > 2 * m || m > 2 * n || l < SCRIPT_HEADER || l > 2 * m + 64)
        return PyErr_Format(PyExc_ValueError, "Invalid edit block bounds");
    PyObject *out = PyBytes_FromStringAndSize(NULL, m);
    if (!out)
        return NULL;
    uint8_t *dst = (uint8_t *)PyBytes_AsString(out);
    uint8_t *tmp = (uint8_t *)malloc((size_t)m);
    uint32_t *offsets = (uint32_t *)malloc((MAX_RUNS + 1) * sizeof(uint32_t));
    if (!tmp || !offsets) {
        Py_DECREF(out);
        free(tmp);
        free(offsets);
        return PyErr_NoMemory();
    }
    int ok;
    Py_BEGIN_ALLOW_THREADS ok =
        apply(dst, (unsigned)m, base, (unsigned)n, script, (unsigned)l, offsets, tmp);
    Py_END_ALLOW_THREADS free(tmp);
    free(offsets);
    if (!ok) {
        Py_DECREF(out);
        return PyErr_Format(PyExc_ValueError, "Invalid edit block");
    }
    return out;
}

/* Literal offsets always refer to bytes which have already been emitted.
   Source and target buffers are disjoint. No recursive references. */
static int assemble(uint8_t *dst, uint32_t size, const uint8_t *literals, uint32_t raw,
                    const uint8_t *p, const uint8_t *end, uint32_t *offsets, uint8_t *tmp) {
    uint32_t count = get16(p), at = 0, pos = 0;
    if (!count || count > COUNT_LIMIT)
        return 0;
    p += 2;
    for (uint32_t i = 0; i < count; ++i) {
        if ((size_t)(end - p) < ROW_HEADER)
            return 0;
        uint32_t start = get32(p), reference = get32(p + 4);
        uint32_t n = get32(p + 8), m = get32(p + 12), len = get32(p + 16);
        p += ROW_HEADER;
        if (n < MIN_INPUT || m < MIN_INPUT || n > MAX_INPUT || m > MAX_INPUT || n > 2 * m ||
            m > 2 * n || start < pos || start > size || m > size - start ||
            start - pos > raw - at || reference > at + start - pos ||
            n > at + start - pos - reference || len > (size_t)(end - p))
            return 0;
        memcpy(dst + pos, literals + at, start - pos);
        at += start - pos;
        if (!apply(dst + start, m, literals + reference, n, p, len, offsets, tmp))
            return 0;
        pos = start + m;
        p += len;
    }
    if (p != end || size - pos != raw - at)
        return 0;
    memcpy(dst + pos, literals + at, raw - at);
    return 1;
}

PyObject *aca_assemble_edits(PyObject *self, PyObject *args) {
    const uint8_t *base, *side;
    Py_ssize_t n, l;
    int m;
    if (!PyArg_ParseTuple(args, "y#y#i", &base, &n, &side, &l, &m))
        return NULL;
    if (!PyBytes_Check(PyTuple_GetItem(args, 0)) || !PyBytes_Check(PyTuple_GetItem(args, 1)) ||
        n < MIN_INPUT || n >= m || m < 0 || (unsigned)m > GROUP_LIMIT || l < 2 || l > SIDE_LIMIT)
        return PyErr_Format(PyExc_ValueError, "Invalid AC21 stream bounds");
    PyObject *out = PyBytes_FromStringAndSize(NULL, m);
    if (!out)
        return NULL;
    uint8_t *dst = (uint8_t *)PyBytes_AsString(out);
    uint8_t *tmp = (uint8_t *)malloc(MAX_INPUT);
    uint32_t *rows_buf = (uint32_t *)malloc((MAX_RUNS + 1) * sizeof(uint32_t));
    if (!tmp || !rows_buf) {
        Py_DECREF(out);
        free(tmp);
        free(rows_buf);
        return PyErr_NoMemory();
    }
    int ok;
    Py_BEGIN_ALLOW_THREADS ok =
        assemble(dst, (unsigned)m, base, (unsigned)n, side, side + l, rows_buf, tmp);
    Py_END_ALLOW_THREADS free(tmp);
    free(rows_buf);
    if (!ok) {
        Py_DECREF(out);
        return PyErr_Format(PyExc_ValueError, "Invalid AC21 script");
    }
    return out;
}

/* Encoder transforms. Signed differences in complete words are zigzag
   codes. The unit tail and one-byte differences use modular subtraction. */
static void forward(uint8_t *buf, const uint8_t *actual, uint32_t m, unsigned width) {
    uint32_t i = 0;
    if (width == 4) {
        for (; i + 4 <= m; i += 4) {
            uint32_t d = get32(actual + i) - get32(buf + i);
            put32(buf + i, (d << 1) ^ (0u - (d >> 31)));
        }
    } else if (width == 2) {
        for (; i + 2 <= m; i += 2) {
            uint32_t d = (get16(actual + i) - get16(buf + i)) & 65535u;
            put16(buf + i, (d << 1) ^ (0u - (d >> 15)));
        }
    }
    for (; i < m; ++i)
        buf[i] = (uint8_t)(actual[i] - buf[i]);
}

PyObject *aca_edit_bytes(PyObject *self, PyObject *args) {
    const uint8_t *base, *actual, *table;
    Py_ssize_t n, m, t;
    int kind, width;
    if (!PyArg_ParseTuple(args, "y#y#iy#i", &base, &n, &actual, &m, &kind, &table, &t, &width))
        return NULL;
    if (!PyBytes_Check(PyTuple_GetItem(args, 0)) || !PyBytes_Check(PyTuple_GetItem(args, 1)) ||
        !PyBytes_Check(PyTuple_GetItem(args, 3)) || n < MIN_INPUT || m < MIN_INPUT ||
        n > MAX_INPUT || m > MAX_INPUT || n > 2 * m || m > 2 * n || t > 2 * m + 64 ||
        (width != 1 && width != 2 && width != 4))
        return PyErr_Format(PyExc_ValueError, "Invalid AC21 transform bounds");
    PyObject *out = PyBytes_FromStringAndSize(NULL, m);
    if (!out)
        return NULL;
    uint8_t *dst = (uint8_t *)PyBytes_AsString(out);
    uint32_t *rows_buf = (uint32_t *)malloc((MAX_RUNS + 1) * sizeof(uint32_t));
    if (!rows_buf) {
        Py_DECREF(out);
        return PyErr_NoMemory();
    }
    int ok;
    Py_BEGIN_ALLOW_THREADS ok =
        predict(dst, (unsigned)m, base, (unsigned)n, (unsigned)kind, table, (unsigned)t, rows_buf);
    if (ok)
        forward(dst, actual, (unsigned)m, (unsigned)width);
    Py_END_ALLOW_THREADS free(rows_buf);
    if (!ok) {
        Py_DECREF(out);
        return PyErr_Format(PyExc_ValueError, "Invalid AC21 prediction");
    }
    return out;
}

static uint8_t *append(uint8_t *p, uint32_t value) {
    while (value >= 128) {
        *p++ = (uint8_t)(value | 128);
        value >>= 7;
    }
    *p++ = (uint8_t)value;
    return p;
}

/* At most ceil(m/2) distinct runs. One byte count per tile (<=m/2+1),
   lengths <=m, position bits <=m+1 bytes and values <=m fit 4*m+4. */
static uint32_t format_bands(uint8_t *dst, const uint8_t *src, uint32_t m, unsigned k) {
    uint32_t runs = 0, len_bytes = 0;
    for (uint32_t i = 0; i < m;) {
        if (!src[i]) {
            ++i;
            continue;
        }
        uint32_t start = i;
        do
            ++i;
        while (i < m && src[i]);
        uint32_t n = i - start;
        len_bytes += 1 + (n >= 128) + (n >= 16384);
        ++runs;
    }
    if (!runs)
        return 0;
    if (!k) {
        /* Round the average run spacing to the nearest power of two. */
        k = 1;
        while (k < 16 && (uint64_t)runs * 3 * (UINT64_C(1) << (k - 1)) <= m)
            ++k;
    }
    uint32_t tiles = ((m - 1) >> k) + 1;
    dst[0] = (uint8_t)k;
    uint8_t *counts = dst + 1, *lengths = counts + tiles, *low = lengths + len_bytes;
    uint8_t *values = low + (runs * k + 7) / 8;
    memset(counts, 0, tiles);
    uint32_t q = 0, used = 0;
    for (uint32_t i = 0; i < m;) {
        if (!src[i]) {
            ++i;
            continue;
        }
        uint32_t t = i >> k;
        if (counts[t] == 255)
            return 0;
        ++counts[t];
        q |= (i & ((1u << k) - 1)) << used;
        used += k;
        while (used >= 8) {
            *low++ = (uint8_t)q;
            q >>= 8;
            used -= 8;
        }
        uint32_t start = i;
        do {
            *values++ = src[i++];
        } while (i < m && src[i]);
        lengths = append(lengths, i - start);
    }
    if (used)
        *low = (uint8_t)q;
    return (uint32_t)(values - dst);
}
static uint32_t format_sparse(uint8_t *dst, const uint8_t *src, uint32_t m, unsigned code) {
    if (code == 2) {
        uint32_t blocks = (m + 255) / 256, k = 0;
        uint8_t *low = dst + blocks, *values = low + m;
        memset(dst, 0, blocks);
        for (uint32_t i = 0; i < m; ++i) {
            if (!src[i])
                continue;
            if (dst[i >> 8] == 255)
                return 0;
            dst[i >> 8]++;
            low[k] = (uint8_t)i;
            values[k++] = src[i];
        }
        memmove(low + k, values, k);
        return blocks + 2 * k;
    }
    /* Each positive run length takes at most that many bytes.
       Each preceding gap takes at most its length plus one byte.
       Thus gaps, lengths, low bytes, values each fit m bytes. */
    uint8_t *gaps = dst + 4, *low = gaps + m, *sizes = low + m, *values = sizes + m;
    uint8_t *pg = gaps, *ps = sizes;
    uint32_t i = 0, k = 0, v = 0;
    while (i < m) {
        uint32_t start = i;
        while (i < m && !src[i])
            ++i;
        if (i == m)
            break;
        uint32_t gap = i - start;
        if (code == 4) {
            low[k] = (uint8_t)gap;
            gap >>= 8;
        }
        pg = append(pg, gap);
        ++k;
        start = i;
        do {
            values[v++] = src[i++];
        } while (code != 1 && i < m && src[i]);
        if (code != 1)
            ps = append(ps, i - start);
    }
    put32(dst, k);
    if (code == 4) {
        memmove(pg, low, k);
        pg += k;
    }
    if (code == 3 || code == 4) {
        memmove(pg, sizes, (size_t)(ps - sizes));
        pg += ps - sizes;
    }
    memmove(pg, values, v);
    return (uint32_t)(pg - dst) + v;
}
PyObject *aca_edit_sparse(PyObject *self, PyObject *args) {
    const uint8_t *src;
    Py_ssize_t m;
    int code, shift = 0;
    if (!PyArg_ParseTuple(args, "y#i|i", &src, &m, &code, &shift))
        return NULL;
    if (!PyBytes_Check(PyTuple_GetItem(args, 0)) || m <= 0 || m > MAX_INPUT || code < 1 ||
        code > 5 || shift < 0 || shift > 16 || (code != 5 && shift))
        return PyErr_Format(PyExc_ValueError, "Invalid sparse encoding options");
    uint8_t *buf = (uint8_t *)malloc(4 + (size_t)m * 4);
    if (!buf)
        return PyErr_NoMemory();
    uint32_t used;
    Py_BEGIN_ALLOW_THREADS used = code == 5 ? format_bands(buf, src, (unsigned)m, (unsigned)shift)
                                            : format_sparse(buf, src, (unsigned)m, (unsigned)code);
    Py_END_ALLOW_THREADS PyObject *out = PyBytes_FromStringAndSize((const char *)buf, used);
    free(buf);
    return out;
}
