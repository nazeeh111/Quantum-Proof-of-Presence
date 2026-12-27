/* Independent propagation. The caller checks affordability of the actions.
 * Traverse the grid in reverse, evaluate every action at each knot, then
 * floor once. The largest intermediate is at most 2^31 times 2^31. */
#include <stdint.h>
#include <inttypes.h>
#include <stdio.h>
#include <string.h>

enum { SCALE_BITS = 31, SIDE = 128, LIMIT = 16000 };
typedef struct {
    int offset[2];
    uint32_t lower[2], upper[2];
} Move;
static uint32_t initial[LIMIT], buf[2][LIMIT+SIDE*2];

static int read_move(Move *move) {
    uint64_t count = 0;
    for (int j = 0; j != 2; ++j) {
        int k;
        uint32_t x, y;
        if (scanf("%d%" SCNu32 "%" SCNu32, &k, &x, &y) != 3) return 0;
        if (k < -SIDE || k >= SIDE) return 0;
        count += (uint64_t)x + y;
        move->offset[j] = -k;
        move->lower[j] = x;
        move->upper[j] = y;
    }
    return count <= (UINT64_C(1) << SCALE_BITS);
}

static int advance(int height, int width, int alternatives) {
    Move actions[32];
    for (int j=0; j<alternatives; ++j)
        if (!read_move(&actions[j])) return 0;
    /* Beyond unity keep its value. Beyond the smallest knot use zero. */
    memset(buf, 0, sizeof buf);
    for (int i=0; i<width; ++i)
        buf[0][SIDE+i] = initial[width-1-i];
    for (int t=0; t<height; ++t) {
        const int r = t & 1;
        for (int h=0; h<SIDE; ++h) buf[r][h] = buf[r][SIDE];
        for (int i=0; i<width; ++i) {
            const uint32_t *center = buf[r] + SIDE + i;
            uint64_t best = (uint64_t)*center << SCALE_BITS;
            for (int j=0; j<alternatives; ++j) {
                const Move *a = &actions[j];
                uint64_t sum = 0;
                for (int s=0; s<2; ++s) {
                    const uint32_t *p = center + a->offset[s];
                    sum += (uint64_t)a->lower[s] * *p + (uint64_t)a->upper[s] * p[-1];
                }
                if (sum > best) best = sum;
            }
            buf[r^1][SIDE+i] = (uint32_t)(best >> SCALE_BITS);
        }
    }
    for (int i=width-1; i>=0; --i)
        if (printf("%" PRIu32 "%c",buf[height&1][SIDE+i],i?' ':'\n')<0) return 0;
    return 1;
}

int main(void) {
    int count, d, n, a;
    if (scanf("%d%d%d%d", &count,&d,&n,&a)!=4 || count<=0 || count>2400 ||
        d<0 || d>2400 || n<=0 || n>LIMIT || a<1 || a>32) return 1;
    for (int j=0; j<n; ++j) {
        if (scanf("%" SCNu32, &initial[j])!=1 ||
            initial[j] > (UINT32_C(1)<<SCALE_BITS)) return 2;
    }
    for (int m=0; m<count; ++m)
        if (!advance(d,n,a)) return 3;
    char c;
    return scanf(" %c",&c)==EOF && !fflush(stdout) ? 0 : 4;
}
