/* Independent direct indexing of the ETH station files. No I/O or Julia reader.
   Each consecutive group of 128 input and output pairs is in reverse order. */
#include <stddef.h>
#include <stdint.h>

static unsigned pair(const uint8_t *station, size_t i) {
    size_t k = (i & ~(size_t)127) + 127 - (i & 127);
    return (station[k / 4] >> (6 - (k % 4) * 2)) & 3u;
}

/* The Python binding first checks the sizes of all four input buffers.
   Return the one-based location of the first discrepancy, or zero. */
size_t eth_rows(size_t n, const uint8_t *alice, const uint8_t *bob,
                const uint8_t *split, const uint8_t *packed, uint64_t *bins) {
    if (!n || n % 128) return SIZE_MAX;
    for (size_t i = 0; i < n; ++i) {
        unsigned a = pair(alice, i), b = pair(bob, i) ^ 3;
        unsigned x = a / 2, y = b / 2, j = packed[i];
        unsigned u = (split[i / 8] >> (i % 8)) & 1u;
        if ((j & 1) != x || ((j >> 1) & 1) != u ||
            ((j >> 2) & 1) != (u ^ y) || ((j >> 3) & 1) != (a & 1) ||
            (j >> 4) != 3 * (b & 1)) return i + 1;
        ++bins[x + 2*y + 4*(a & 1) + 8*(b & 1)];
    }
    return 0;
}
