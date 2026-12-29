/* Chronological sufficient statistics for the synthetic broadcast study.
   No operating-system RNG, floating-point calculation or evidence decision here.
   PCG64 words come from the caller. Cells and symbols follow the public wire order. */
#include <stdint.h>
#include <stddef.h>

#define PILOT 12500u
#define LIMIT 60000000u
#define CELLS 96u
#define CUT ((UINT64_C(1) << 22) / 13u * 13u)

typedef struct {
    uint32_t seen, left, recent, older;
    uint64_t rejects, late[2], missing[2], flips, disagreement;
} channel_state;

/* Each column contains untargeted, one-slot memory and two-slot delay counts.
   Both adaptive modes start with empty memory just after the pilot. */
size_t broadcast(channel_state *st, const uint64_t *words, size_t n,
                 uint16_t *out, uint32_t horizon, uint8_t *packed,
                 unsigned weak, unsigned flip, unsigned visibility, unsigned outage) {
    if (horizon > LIMIT || horizon % PILOT || !horizon || st->seen > horizon ||
        weak > 2016 || flip > 16 || visibility > 64 || outage > 1)
        return SIZE_MAX;
    size_t j = 0;
    uint32_t seen = st->seen, high = st->left, prev = st->recent, old = st->older;
    uint16_t *p = out + CELLS * (seen / PILOT);
    for (; j < n && seen < horizon; j++) {
        uint64_t w = words[j];
        uint32_t scale = (uint32_t)(w >> 42);
        if (scale >= CUT) {
            st->rejects++;
            continue;
        }
        if (seen == PILOT)
            old = prev = 0;
        uint32_t x = w & 1u;
        uint32_t y = ((w >> 1) ^ (w >> 2)) & 1u;
        uint32_t z = (w >> 3) & 1u;
        uint32_t change = ((w >> 4) & 31u) < flip;
        high = seen ? high ^ change : (w >> 40) & 1u;
        st->flips += change & (seen != 0);
        uint32_t roll = (scale % 13u) * 128u + ((w >> 31) & 127u);
        uint32_t a = z ^ (x & y) ^ (roll >= 832u + visibility * (y ? 5u : 12u));
        /* In the fault control a shared link outage lasts one full block
           in every 20 in the scoring phase. No omissions or resets. */
        uint32_t down = outage && seen >= PILOT && (seen / PILOT) % 20u == 0;
        uint32_t b = z & !down & (((w >> 9) & 2047u) < (high ? 2016u : weak));
        uint32_t c = z & !down & (((w >> 20) & 2047u) < (high ? weak : 2016u));
        uint32_t lb = (z - b) & (w >> 38);
        uint32_t lc = (z - c) & (w >> 39);
        st->late[0] += lb;
        st->late[1] += lc;
        st->missing[0] += z - b - lb;
        st->missing[1] += z - c - lc;
        st->disagreement += (b ^ c);
        if (packed)
            packed[seen] = (uint8_t)((w & 7u) | (a << 3) | (b << 4) | (c << 5));
        uint32_t base = x + 2 * y + 4 * a;
        uint32_t cell = base + 8 * b + 16 * c;
        uint32_t exchanged = base + 8 * c + 16 * b;
        p[cell]++;
        if (prev)
            p[32 + (prev == 1 ? cell : exchanged)]++;
        if (old)
            p[64 + (old == 1 ? cell : exchanged)]++;
        old = prev;
        prev = (b ^ c) * (1 + c);
        if (++seen % PILOT == 0)
            p += CELLS;
    }
    st->seen = seen;
    st->left = high;
    st->recent = prev;
    st->older = old;
    return j;
}
