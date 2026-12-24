/* Joint terminal events on one stream of four ordered win/loss lists.
 *
 * Usage: two_dates n extra first_count second_count
 * stdin contains four consecutive 0/1 byte strings of length n + extra.
 * Output order: neither, first only, second only, both. Every entry is
 * rounded DOWN in units of 2^-62. The complement of the other entries
 * gives a rigorous upper bound, even when probability tails were dropped.
 * No compiler extension or floating-point computation is required.
 */
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

#define LIMIT 22500
#define UNIT (UINT64_C(1) << 31)
#define FULL (UNIT * UNIT)
#define MASK (UNIT - 1)

typedef uint64_t mass;
typedef struct {
    int lo, hi;
    uint32_t *p;
} Binomial;
typedef struct {
    int x0, y0, nx, ny;
    mass *cell;
} Grid;

static int wins[4][LIMIT + 1];
static mass center[LIMIT + 1];
static Binomial laws[LIMIT + 1];

static void need(int condition, const char *why) {
    if (!condition) {
        fprintf(stderr, "two_dates: %s\n", why);
        exit(EXIT_FAILURE);
    }
}

static int number(const char *s, int low, int high) {
    char *end;
    long x = strtol(s, &end, 10);
    need(*s && *end == 0 && low <= x && x <= high, "invalid count");
    return (int)x;
}

/* Exact floor(x*y / 2^62) for x,y <= 2^62. The middle sum is bounded
 * by 2*2^31*(2^31-1)+2^31-1, so an unsigned 64-bit word suffices. */
static mass product(mass x, mass y) {
    const mass a = x >> 31, b = x & MASK, c = y >> 31, d = y & MASK;
    return a*c + ((a*d + b*c + ((b*d) >> 31)) >> 31);
}

static mass *allocate(size_t n) {
    need(n > 0 && n <= SIZE_MAX / sizeof(mass), "size");
    mass *a = calloc(n, sizeof(*a));
    need(a != NULL, "allocation failed");
    return a;
}

/* Central masses are downward integers at 2^48. Reflect the left half
 * after flooring again to 2^31. All omitted entries have weight zero. */
static Binomial law(int n) {
    need(0 <= n && n <= LIMIT, "binomial size");
    if (!laws[n].p) {
        int mid = n/2, i = mid;
        mass v = center[n];
        while (i > 0 && ((v*i/(n-i+1)) >> 17)) {
            v = v*i/(n-i+1);
            --i;
        }
        Binomial b = {i, n-i, NULL};
        b.p = calloc((size_t)(b.hi-b.lo+1), sizeof(*b.p));
        need(b.p != NULL, "weight allocation");
        mass total = 0;
        v = center[n];
        for (int j = mid; j >= i; --j) {
            uint32_t m = (uint32_t)(v >> 17);
            b.p[j-i] = m;
            if (n-j != j) b.p[n-j-i] = m;
            total += (n-j == j ? 1ull : 2ull)*m;
            v = v*j/(n-j+1);
        }
        need(total <= UNIT && total > 0, "mass");
        laws[n] = b;
    }
    return laws[n];
}

/* At two dates, the first list consumes i, then i+j. The other list
 * consumes n-i, then n+d-i-j. Tabulate attainable wins in each pair. */
static int axis(int r, int n, int lo, int hi, int *values) {
    need(0 <= lo && lo <= hi && hi <= n && n <= LIMIT, "axis extent");
    int mn = n+1;
    for (int k = lo; k <= hi; ++k) {
        int w = wins[r][k] + wins[r+1][n-k];
        values[k-lo] = w;
        if (w < mn) mn = w;
    }
    return mn;
}

static int shift(int *a, int m, int n) {
    int max = 0;
    for (int k = 0; k < n; ++k) {
        a[k] -= m;
        if (a[k] > max) max = a[k];
    }
    return max+1;
}

static Grid hist(int r, int n, int d) {
    static int x[LIMIT+1], y[LIMIT+1];
    Binomial a = law(n), b = law(d);
    int len = a.hi-a.lo+1, add = b.hi-b.lo+1;
    int u = axis(r,n,a.lo,a.hi,x);
    int v = axis(r,n+d,a.lo+b.lo,a.hi+b.hi,y);
    int nx = shift(x,u,len);
    int ny = shift(y,v,len+add-1);
    Grid g = {u,v,nx,ny,allocate((size_t)nx*ny)};
    for (int i = 0; i < len; ++i) {
        mass *row = g.cell + (size_t)x[i]*ny;
        mass p = a.p[i];
        for (int j = 0; j < add; ++j) row[y[i+j]] += p*b.p[j];
    }
    return g;
}

/* CDF in both coordinates, with inclusive boundaries. */
static mass cumulative(Grid b) {
    for (int i = 0; i < b.nx; ++i) {
        mass *v = b.cell+(size_t)i*b.ny;
        mass s = 0;
        for (int j = 0; j < b.ny; ++j) {
            s += v[j];
            v[j] = s+(i ? v[j-b.ny] : 0);
        }
    }
    mass total = b.cell[(size_t)b.nx*b.ny-1];
    need(total <= FULL, "CDF mass");
    return total;
}

static mass lookup(Grid g, int x, int y) {
    x -= g.x0;
    y -= g.y0;
    if (x < 0 || y < 0) return 0;
    if (x >= g.nx) x = g.nx-1;
    if (y >= g.ny) y = g.ny-1;
    return g.cell[(size_t)x*g.ny+y];
}

static void combine(Grid a, Grid b, int k, int h, mass factor, mass out[4]) {
    const mass total = cumulative(b);
    mass parts[4] = {0,0,0,0};
    for (int i = 0; i < a.nx; ++i) {
        int x = k-1-a.x0-i;
        const mass miss1 = lookup(b,x,LIMIT);
        for (int j = 0; j < a.ny; ++j) {
            mass p = a.cell[(size_t)i*a.ny+j];
            if (!p) continue;
            int y = h-1-a.y0-j;
            mass miss2 = lookup(b,LIMIT,y);
            mass neither = lookup(b,x,y);
            mass first = miss2-neither;
            mass second = miss1-neither;
            mass both = total-miss1-first;
            parts[0] += product(p,neither);
            parts[1] += product(p,first);
            parts[2] += product(p,second);
            parts[3] += product(p,both);
        }
    }
    mass sum = 0;
    for (int j = 0; j < 4; ++j) {
        need(parts[j] <= FULL-sum, "joint mass");
        sum += parts[j];
        out[j] += product(parts[j],factor);
    }
    free(a.cell);
    free(b.cell);
}

int main(int argc, char **argv) {
    need(argc == 5, "need two lengths and win counts");
    int n = number(argv[1],1,LIMIT-1);
    int d = number(argv[2],1,LIMIT-n);
    int k = number(argv[3],0,n+1);
    int h = number(argv[4],0,n+d+1);
    for (int r = 0; r < 4; ++r) {
        for (int i = 1; i <= n+d; ++i) {
            int x = getchar();
            need(x == 0 || x == 1, "win bit");
            wins[r][i] = wins[r][i-1]+x;
        }
    }
    need(getchar() == EOF && !ferror(stdin), "extra or unreadable data");
    center[0] = UINT64_C(1) << 48;
    for (int i = 1; i <= n+d; ++i) {
        /* i <= 22500 and 22500*2^48 < 2^63. */
        center[i] = center[i-1]*i/(2*((i+1)/2));
    }
    Binomial first = law(n), delta = law(d);
    mass out[4] = {0,0,0,0};
    for (int s = first.lo; s <= first.hi; ++s) {
        mass p = first.p[s-first.lo];
        for (int t = delta.lo; t <= delta.hi; ++t) {
            mass q = delta.p[t-delta.lo];
            Grid a = hist(0,s,t);
            Grid b = hist(2,n-s,d-t);
            combine(a,b,k,h,p*q,out);
        }
    }
    mass sum = 0;
    for (int j = 0; j < 4; ++j) {
        need(out[j] <= FULL-sum, "output mass");
        sum += out[j];
        printf("%" PRIu64 "\n",out[j]);
    }
    for (int i = 0; i <= n+d; ++i) free(laws[i].p);
    return EXIT_SUCCESS;
}
