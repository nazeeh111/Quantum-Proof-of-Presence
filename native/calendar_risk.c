/* Upper probability at all planned lengths. Values are multiples of 2^-40.
   A grid in remaining exposure does not restrict the conditional probability.
   See the finite-grid lemma in the paper. */
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>

enum { D = 128, X = 10*D, K = 4, N = 418 };
static const int64_t unit = INT64_C(1) << 40;
static int64_t table[2][K+1][X+1], empty[X+1], extra[X+1];

static int64_t larger(int64_t x, int64_t y) { return x > y ? x : y; }

static void update(int64_t *out, const int64_t *a, const int64_t *b) {
    /* Measure the local drop in a-b at both ends of each segment.
       Adding it to both endpoints bounds the term 4t(1-t) on [0,1]. */
    extra[0] = 0;
    for (int j=1; j<=X; j++) {
        int64_t drop = (a[j-1]-b[j-1]) - (a[j]-b[j]);
        extra[j-1] = larger(extra[j-1], drop);
        extra[j] = larger(0, drop);
    }
    for (int i=0; i<=X; i++) {
        int64_t best = 0;
        int left = i > D ? i-D : 0;
        for (int j=left; j<=i; j++) {
            int p = i-j;
            int64_t v = 4*((D-p)*a[j]+p*b[j])+extra[j];
            best = larger(best,v);
        }
        /* All numerators including padding are < (4D+3)*unit. */
        int64_t rounded = (best+4*D-1)/(4*D);
        out[i] = rounded > unit ? unit : rounded;
    }
}

int main(void) {
    for (int k=0; k<=K; k++) table[0][k][0] = unit;
    for (int n=1; n<=N; n++) {
        int s = (n-1)&1;
        int i = 91*n*D/4000;
        if (i+1 > X) return 1;
        for (int k=0; k<=K; k++) {
            int64_t *out = table[1-s][k];
            update(out,table[s][k],k ? table[s][k-1] : empty);
            if (out[0]!=unit) return 2;
            if (printf("%d %d %" PRId64 " %" PRId64 "\n",
                       n,k,out[i],out[i+1])<0) return 3;
        }
    }
    return fflush(stdout)!=0;
}
