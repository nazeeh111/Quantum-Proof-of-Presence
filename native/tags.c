/* Optional C11 decoder for complete Bell-XOR/2 packets. No IO, scoring,
 * crypto or storage. An error invalidates the entire packet.
 * Wire layout matches qpv/lab.py. Source bytes may be unaligned.
 */
#include <stddef.h>
#include <stdint.h>

static uint32_t little32(const uint8_t *p) {
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 |
           (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

static int64_t signed_tag(const uint8_t *p) {
    /* Use well-defined widening and subtraction, including INT32_MIN. */
    return (int64_t)(little32(p) ^ UINT32_C(0x80000000)) - INT64_C(2147483648);
}

/* out must point to 32 counters, g to six validated, nonnegative bounds. */
int bell_tags(const uint8_t *data, size_t bytes, uint64_t first,
              const int64_t g[6], uint32_t out[32]) {
    enum { WIDTH = 38, LIMIT = 60000000 };
    if (!data || !out || !g || !bytes || bytes % WIDTH ||
        first > LIMIT || bytes / WIDTH > LIMIT - first) {
        return 1;
    }
    for (size_t j = 0; j < 32; ++j) out[j] = 0;
    for (size_t off = 0; off < bytes; off += WIDTH, ++first) {
        const uint8_t *p = data + off;
        if (little32(p) != first || little32(p + 4) != 0) return 2;
        if ((p[8] | p[9] | p[10] | p[11] | p[12] | p[13]) > 1) return 3;
        const int64_t a = signed_tag(p + 14), b = signed_tag(p + 18);
        const int64_t start = signed_tag(p + 22), end = signed_tag(p + 26);
        const int64_t u = signed_tag(p + 30), v = signed_tag(p + 34);
        if (a < g[0] || a > g[2] || b < g[1] || b > g[3] ||
            start < g[4] || start > end || end > g[5] ||
            u < -1 || v < -1) {
            return 4;
        }
        /* Each port is gated independently, including a reply at the deadline. */
        const unsigned z1 = p[12] & (unsigned)(u >= 0 && u <= g[2]);
        const unsigned z2 = p[13] & (unsigned)(v >= 0 && v <= g[3]);
        const unsigned i = (unsigned)p[8] | ((unsigned)(p[9] ^ p[10]) << 1) |
                           ((unsigned)p[11] << 2) | (z1 << 3) | (z2 << 4);
        ++out[i];
    }
    return 0;
}
