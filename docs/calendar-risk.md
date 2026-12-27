# How many requests can distinguish a delivery improvement?

[Paper](../output/pdf/finite-delivery.pdf) · [LaTeX source](../output/finite-delivery-source.zip) · [Checked results](../results/calendar-risk.json)

A candidate delivers its independently checked certificate by an early deadline. A reference delivers its own inside a specified later interval. Count the entire request as a miss if either condition fails. The rule can include a third service. Count interruptions, timeouts, uncertain clocks crossing a required limit and missing final receipts as misses. Keep every enrollment.

**With 280 requests and two misses a binomial calculation can be misleading.** At a true 97.725% conditional-average success rate, the independent constant-rate model puts the probability of at most two misses below 4.564%. In an explicit adaptive process with exactly the same total conditional failure probability it exceeds 5.468%. Thus a simple count threshold of two misses would not provide a 5% test. This remains true for a slightly lower success rate by continuity.

## Least lengths for one fixed look

| Allowed misses | Least number of requests | Lower error bound for every shorter length | Upper error bound at this length |
|---:|---:|---:|---:|
| 0 | 131 | 0.050203995682 | 0.049246175990 |
| 1 | 213 | 0.050675597445 | 0.049860735404 |
| 2 | 286 | 0.050113121407 | 0.049398452544 |
| 3 | 353 | 0.050596454944 | 0.049939926534 |
| 4 | 418 | 0.050269968610 | 0.049667113693 |

These are minima over positive integer lengths for the **specified count rules**. All upper entries use one common deterministic calculation. At zero misses the exact value is the target raised to the sample size. The two tabulated bounds concern different lengths. They are conservative enclosures. For example, the exact risk at zero misses in 131 requests is about 0.049062. Each shorter length was checked separately. No monotonicity assumption in sample size is needed.

Formally, let $X_i$ indicate a miss and let $p_i$ be its probability conditional on the entire history before request $i$. Put $S_n=\sum_iX_i$ and $A_n=\sum_i p_i$. The error being bounded is

$$
 \sup\Pr\{S_n\le m,\ A_n\ge 91n/4000\}.
$$

The supremum ranges over all adapted Bernoulli processes. The result is a joint-event inequality. Conditioning afterward on the vector of probabilities can select special histories. The target describes the mean of the encountered conditional laws. No independence, stationarity or unobserved substitution of complete cases is required.

The [three-look study](paired-delivery-results.md) enrolled 280 pairs and had three joint misses. Its secondary description of 278 definite leads concerns a different event. Even two misses in a fixed count-only comparison at this length would be insufficient at 5% under feedback. For the [140-pair design](native-rate-design.md) all requests must qualify. At 396 requests the [three-service design](triple-design.md) can afford three misses. For this length four are too many even under independent identical trials, with probability above 0.0527485 at the boundary. The arithmetic here uses **design parameters only**. It does not change the registered tests or allocate their risk retrospectively.

## Constructive lower bounds

Take $\rho=91/4000$. For $n\le 44m$ use independent trials at this rate. Otherwise start with $n-44m$ trials of probability $(n\rho-m)/(n-44m)$, followed by $m$ groups of 44 at probability $1/44$. Inspect after the opening trials and after each group. At checkpoint $j$ the exposure is $n\rho-m+j$. The first time the count is at most $j$, use $m-j$ certain misses then all zeros. There are enough remaining trials. On every branch the total conditional exposure is exactly $n\rho$. With no earlier hit the count at a hit is exactly $j$. This policy is a mathematical example for the **timing** model.

The [first calculation](../scripts/calendar_risk.py) removes absorbed mass after each checkpoint using integers. A [separate reader](../scripts/check_calendar_risk.py) computes unconditional probabilities and subtracts paths that first hit an earlier boundary. Both check every shorter length. The alternative that spreads the budget uniformly without feedback gives the binomial ablation.

## Upper bounds for arbitrary conditional probabilities

With $x$ exposure still required and $k$ misses left, one step uses a probability $p$ in $[0,\min(1,x)]$. Excess past $x$ cannot increase success. At $y=x-p$ the continuations are averaged with weights $1-p$ and $p$. Represent upper bounds for the two continuation functions by linear interpolation on a grid of spacing $1/D$, with $D=128$. Start with a one only at zero exposure when no steps remain. Use zero for $k<0$. At $k=0$ only the miss branch has value zero by this convention.

At a grid point $x=i/D$, let $F_j,B_j$ be the current upper values for $y=j/D$ after a delivery or a miss. Write $R_j=F_j-B_j$. The average at $y=(j+t)/D$ is the interpolation of its two endpoint averages plus

$$
 t(1-t)(R_j-R_{j+1})/D .
$$

For each endpoint add one fourth of the larger adjacent positive drop divided by $D$. Maximize over eligible endpoints, cap at one and round up to a multiple of $2^{-40}$. This bounds the entire segment. For fixed $y$ the average is affine in $x$ from $y$ to $y+1$. Check grid points in that interval and the two endpoints. At the latter the old continuation bounds are covered by the options $p=0,1$ on the grid and interpolation. This proves the upper bound also between grid points. Grid cells do not restrict an adversary's choice of conditional probability.

The [C loop](../native/calendar_risk.c) covers exposures through 10 and all 418 lengths with integer products smaller than $2^{50}$. The second implementation uses $2^{-44}$ units and bounds the quadratic by its Bernstein coefficients on each half of a grid cell. It works directly with integer arrays in NumPy. In both calculations the final argument $91n/4000$ is interpolated as an exact rational. The tighter second bounds must imply all stated upper entries. See the [full numerical results](../results/calendar-risk.json).

## Reproduce

~~~sh
./calendar-check
./calendar-check --full
~~~

Use Python 3.10 or later and a C11 compiler. Full mode adds the independent NumPy upper calculation. With only the standard library use `./calendar-check --lower` for the shorter-length counterexamples. The [one-miss coefficient calculation](../scripts/loss_coefficient.py) checks a separate fixed-exposure example by interval integration. Fixed-exposure asymptotics cannot set a threshold for $91n/4000$. See [Storopoli, Theorems 1 and 4](https://arxiv.org/pdf/2612.33035v1) for the all-horizon problem.

No timing tail bound supplies the position-test false-acceptance guarantee. That guarantee is [a different calculation](soundness.md). A replay also cannot certify a new optical input, the clocks or the physical events at either station.
