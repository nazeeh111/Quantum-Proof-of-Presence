/*
 * Private checker kernel for six-bit Bell-XOR/2 bytes. No producer dependency.
 * The block size bounds each uint32_t accumulator and every array index.
 */
#include <stdint.h>
#include <stddef.h>

int packed_counts(const uint8_t *data, size_t n, uint32_t out[32]) {
    if (!data || !out || n == 0 || n > 15000000) return 1;
    for (unsigned i = 0; i < 32; ++i) out[i] = 0;
    for (size_t i = 0; i < n; ++i) {
        const unsigned raw = data[i];
        if (raw >= 64) return 2;
        const unsigned setting = raw % 8;
        const unsigned parity = (setting >= 2 && setting < 6);
        const unsigned category = 4 * (raw / 8) + 2 * parity + setting % 2;
        ++out[category];
    }
    return 0;
}
