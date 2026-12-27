/* Nonnegative fixed-point recursion for the hidden-mark comparison.
   The front end supplies lower knot values and substochastic rows.
   A value and a row sum are each <= 2^31. No sum exceeds 2^62. */
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { PAD = 128 };
#define ONE (UINT64_C(1) << 31)

typedef struct {
    int jump[3];
    uint64_t weight[6];
} Move;

static int load(Move *a, int last) {
    uint64_t sum = 0;
    for (int k = 0; k < 3; ++k) {
        if (scanf("%d", &a->jump[k]) != 1) return 0;
        if (a->jump[k] < -PAD || a->jump[k] >= PAD) return 0;
        for (int i = 2*k; i < 2*k + 2; ++i) {
            if (scanf("%" SCNu64, &a->weight[i]) != 1 || a->weight[i] > ONE)
                return 0;
            sum += a->weight[i];
        }
    }
    return sum <= ONE && (!last || (a->weight[2] == 0 && a->weight[3] == 0));
}

int main(void) {
    int n, rows, knots, choices;
    if (scanf("%d%d%d%d", &n, &rows, &knots, &choices) != 4 ||
        n < 0 || n > 600 || rows < 1 || rows > 300 ||
        knots < 2 || knots > 8000 || choices < 1 || choices > 36) return 2;
    int stride = knots + 2*PAD;
    uint64_t *v = calloc((size_t)stride*rows, sizeof(*v));
    uint64_t *w = calloc((size_t)stride*rows, sizeof(*w));
    Move *moves = calloc((size_t)rows*choices, sizeof(*moves));
    if (!v || !w || !moves) return 3;
    for (int i = 0; i < knots; i++) {
        if (scanf("%" SCNu64, v+PAD+i) != 1 || v[PAD+i] > ONE) return 4;
    }
    for (int r = 0; r < rows; ++r) {
        if (r) memcpy(v + r*stride + PAD, v + PAD, (size_t)knots*sizeof(*v));
        int last = r+1 == rows;
        for (int j = 0; j < (last ? 1 : choices); ++j)
            if (!load(&moves[r*choices+j], last)) return 5;
    }
    char extra;
    if (scanf(" %c", &extra) != EOF) return 6;
    for (int t = 1; t <= n; ++t) {
        for (int r = 0; r < rows; ++r) {
            uint64_t *start = v + r*stride + PAD;
            /* The lower exterior stays zero. Clip large inputs from below. */
            for (int i = 0; i < PAD; i++) start[knots+i] = start[knots-1];
        }
        for (int r = 0; r < rows; ++r) {
            int last = r+1 == rows;
            const uint64_t *p = v + r*stride + PAD;
            uint64_t *out = w + r*stride + PAD;
            for (int j = 0; j < (last ? 1 : choices); ++j) {
                const Move *a = &moves[r*choices+j];
                const uint64_t *u = p + a->jump[0];
                const uint64_t *f = p + (last ? 0 : stride) + a->jump[1];
                const uint64_t *l = p + a->jump[2];
                const uint64_t *c = a->weight;
                for (int i = 0; i < knots; ++i) {
                    uint64_t value = (u[i]*c[0] + u[i+1]*c[1] +
                                      f[i]*c[2] + f[i+1]*c[3] +
                                      l[i]*c[4] + l[i+1]*c[5]) >> 31;
                    if (!j || out[i] < value) out[i] = value;
                }
            }
        }
        uint64_t *tmp = v;
        v = w;
        w = tmp;
    }
    for (int i = 0; i < knots; ++i) printf("%" PRIu64 "\n", v[PAD+i]);
    free(v); free(w); free(moves);
    return 0;
}
