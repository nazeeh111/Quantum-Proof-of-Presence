/* Reproduce the two public simulation seeds. No instrument random bits.
 * This check is additional to verification of the original fields, XOR
 * and byte commitments. NumPy 2.3.5 conventions and sources are linked in
 * docs/march2017-results.md. Only the registered uint8 draws are covered.
 */
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#if !defined(__SIZEOF_INT128__)
#error "The independent PCG64 readout requires unsigned 128-bit arithmetic."
#endif

typedef unsigned __int128 wide;
static const wide multiplier =
    ((wide)UINT64_C(2549297995355413924) << 64) | UINT64_C(4865540595714422341);

static uint32_t fold(uint32_t value) {
    return value ^ (value >> 16);
}

/* One scalar seed, four pool elements, one round of cross-mixing. */
static uint32_t step(uint32_t v, uint32_t *salt, uint32_t factor) {
    uint32_t u = v ^ *salt;
    *salt *= factor;
    return fold(u * *salt);
}

static wide seed_words(uint32_t pool[4], uint32_t *salt) {
    wide value = 0;
    const unsigned place[4] = {64, 96, 0, 32};
    for (unsigned j = 0; j < 4; j++)
        value |= (wide)step(pool[j], salt, UINT32_C(0x58f38ded)) << place[j];
    return value;
}

struct stream { wide s, add; };

static struct stream start(uint32_t seed) {
    uint32_t salt = UINT32_C(0x43b0d7e5), pool[4];
    const uint32_t factor = UINT32_C(0x931e8875);
    for (unsigned i = 0; i < 4; i++)
        pool[i] = step(i ? 0 : seed, &salt, factor);
    for (unsigned i = 0; i < 4; i++) {
        for (unsigned j = 0; j < 4; j++) {
            if (i == j) continue;
            const uint32_t z = step(pool[i], &salt, factor);
            const uint32_t sum = UINT32_C(0xca01f9dd) * pool[j]
                               - UINT32_C(0x4973f715) * z;
            pool[j] = fold(sum);
        }
    }
    salt = UINT32_C(0x8b51f9dd);
    const wide base = seed_words(pool, &salt);
    const wide add = 2 * seed_words(pool, &salt) + 1;
    return (struct stream){(base + add) * multiplier + add, add};
}

static uint64_t draw(struct stream *p) {
    p->s = multiplier * p->s + p->add;
    const uint64_t z = (uint64_t)(p->s ^ (p->s >> 64));
    const unsigned k = (unsigned)(p->s >> 122);
    return k ? ((z >> k) | (z << (64 - k))) : z;
}

/* Each full 250000-slot packet consumes a whole number of 64-bit words.
 * The March sequence ends with two used bytes of the final word. */
static int verify(FILE *f, uint32_t seed, size_t slots) {
    struct stream generator = start(seed);
    unsigned char block[32768];
    for (size_t at = 0; at < slots;) {
        const size_t n = slots - at < sizeof block ? slots - at : sizeof block;
        if (fread(block, 1, n, f) != n) return 1;
        for (size_t j = 0; j < n; j += 8) {
            uint64_t x = draw(&generator);
            for (size_t r = 0; r < 8 && j + r < n; r++, x >>= 8) {
                const unsigned byte = block[j + r];
                if (byte >= 64 || ((byte >> 1) & 1) != ((x >> 7) & 1)) {
                    fprintf(stderr, "Synthetic split differs at zero-based index %zu\n",
                            at + j + r);
                    return 1;
                }
            }
        }
        at += n;
    }
    return fgetc(f) != EOF || ferror(f);
}

int main(int argc, char **argv) {
    if (argc != 3) return 2;
    const int march = strcmp(argv[1], "march") == 0;
    if (!march && strcmp(argv[1], "colorado") != 0) return 2;
    const size_t slots = march ? 55110210u : 60000000u;
    FILE *f = fopen(argv[2], "rb");
    if (!f) return 2;
    const int status = verify(f, march ? 2026122647u : 2026122042u, slots);
    if (fclose(f)) return 2;
    if (!status) printf("Verified %zu synthetic U bits and exact end of file.\n", slots);
    return status;
}
