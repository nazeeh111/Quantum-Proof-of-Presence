/* Integer lower bounds on overlap for a single peak interval at a time.
 * Input knots are in increasing order. A zero action copies the old row.
 * Each other action uses at most 2^31 mass and every knot is at most
 * 2^31, so each partial sum is at most 2^62. No signed shifts. */
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { PAD = 128 };
#define ONE (UINT32_C(1) << 31)

typedef struct {
    int a, b;
    uint32_t x, y, z, w;
} Rule;

static int action(Rule *p) {
    if (scanf("%d%" SCNu32 "%" SCNu32 "%d%" SCNu32 "%" SCNu32,
              &p->a, &p->x, &p->y, &p->b, &p->z, &p->w) != 6) return 0;
    return p->a >= -PAD && p->a < 0 && p->b >= 0 && p->b < PAD &&
           (uint64_t)p->x + p->y + p->z + p->w <= ONE;
}

static int propagate(int d, int n, int k, const uint32_t *initial,
                     uint32_t *v, uint32_t *w) {
    Rule moves[32];
    int step = 0;
    for (int j=0; j<k; ++j) {
        if (!action(&moves[j])) return 0;
        if (step < moves[j].b + 1) step = moves[j].b + 1;
    }
    memset(v-PAD, 0, (size_t)(n+2*PAD)*sizeof(*v));
    memset(w-PAD, 0, (size_t)(n+2*PAD)*sizeof(*v));
    memcpy(v, initial, (size_t)n * sizeof(*v));
    int start = 0;
    for (int t=0; t<d; ++t) {
        /* Below the first nonzero entry minus the largest upward jump
           every action is zero. Holding implies the support only grows. */
        while (start < n && !v[start]) ++start;
        start = start > step ? start-step : 0;
        for (int i=0; i<step; ++i) v[n+i] = v[n-1];
        memcpy(w+start, v+start, (size_t)(n-start) * sizeof(*v));
        for (int j=0; j<k; ++j) {
            const Rule m = moves[j];
            const uint32_t *a = v + m.a, *b = v + m.b;
            for (int i=start; i<n; ++i) {
                uint64_t s = (uint64_t)m.x*a[i] + (uint64_t)m.y*a[i+1]
                           + (uint64_t)m.z*b[i] + (uint64_t)m.w*b[i+1];
                uint32_t y = (uint32_t)(s >> 31);
                if (y > w[i]) w[i] = y;
            }
        }
        uint32_t *tmp = v; v = w; w = tmp;
    }
    for (int i=0; i<n; ++i)
        if (printf("%" PRIu32 "%c", v[i], i+1==n?'\n':' ') < 0) return 0;
    return 1;
}

int main(void) {
    int m, d, n, k;
    if (scanf("%d%d%d%d",&m,&d,&n,&k)!=4 || m<1 || m>2400 || d<0 ||
        d>2400 || n<1 || n>16000 || k<1 || k>32) return 2;
    size_t size = (size_t)(n+2*PAD)*sizeof(uint32_t);
    uint32_t *initial=malloc(size), *v=malloc(size), *w=malloc(size);
    if (!initial || !v || !w) return 3;
    for (int i=0; i<n; ++i)
        if (scanf("%" SCNu32, &initial[i])!=1 || initial[i]>ONE) return 4;
    for (int r=0; r<m; ++r)
        if (!propagate(d,n,k,initial,v+PAD,w+PAD)) return 5;
    free(w); free(v); free(initial);
    char extra;
    if (scanf(" %c",&extra)!=EOF || fflush(stdout)) return 6;
    return 0;
}
