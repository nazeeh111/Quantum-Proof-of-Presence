# From an ordered pilot to a decision

A device operator may have gated returns in chronological order and no defensible switching or loss model. This route chooses a score directly from those records. It gives a quantitative sensitivity to future changes and says **inconclusive** if no supported deadline fits. A pilot alone can never guarantee how an arbitrary device will behave next.

~~~sh
./channel learn --demo
~~~

This offline command uses Python 3.10 or later and saves nothing. It produces one synthetic pilot and a separate test stream. The planner sees only six-bit observations. A second implementation reconstructs the pilot, choice, bound, first crossing, debit, region and window. For a [known parameter range](channel.md), use the model calculation instead.

## A recording of your own

Before opening any outcomes, designate **one** ordered, complete pilot and fix its size, settings, gates, order, drift allowance and subsequent test. Use separate streams starting at ordinal zero. The pilot is historical, earns no credit and never overlaps the scored session. Freeze its design and digest before the fresh test. Neither this program nor a hash proves that these steps took place.

~~~sh
./channel learn --pilot run.bin --slots 900000 --drift-ppm 200 --save design.json
python3 -IBS channel_check.py design.json --pilot run.bin
./channel --use design.json --pin DIGEST --replay next.bin --export decision
python3 -IBS channel_check.py design.json --pilot run.bin --pin DIGEST \
  --prefix decision/prefix.bin --certificate decision/certificate.json
~~~

Replace DIGEST with the registered design SHA-256. Output names must be new. Neither command sends data. The plan contains histograms and commitments. Treat it and exported records as sensitive. No pilot copy is made for an input file. Without a raw pilot the checker tests necessary conditions on the summaries, including nested trigger counts, unordered outcome totals and positive semidefiniteness of the autocorrelation matrices of the trigger and its signed version. These tests cannot establish that a recording exists. The checker labels such a review as compact only. Append `--require-crossing` to reject timeouts. An exact decision prefix has no trailing bytes.

Use the [laboratory format](laboratory.md#canonical-json-and-stream-formats). A packed byte has bits x, u, v, a, b, c from low to high, with the remaining bits zero. Every emitted slot is present, including losses mapped locally to zero. For 38-byte records add `--timed` to the producer command for each such stream. The checker obtains each format from the plan or receipt. The example gate geometry must apply to both streams. A change in settings, sampling, apparatus, timing or control policy can require new acquisition. A retrospective pilot is exploratory unless its reservation can be established.

The full pilot must contain 300 to 60,000,000 slots. The last two thirds, rounded up, are reserved before tuning. A fresh 250 kHz test starts from empty memory and looks every 12,500 slots through 60 million. A forecast miss does not end the test. Never rescue the forecast by another pilot, a changed split, a longer study or testing several plans for the same risk. The offline tool provides no tamper-resistant attempt registry. Use the [laboratory interface](laboratory.md) and external custody before any physical application.

## What the program finds

The [synthetic example](../data/ordered-pilot.json) interleaves three independent sign processes. At each visit the stronger port switches with probability 31/32. The low and high probabilities are 1/2 and 63/64. The visibility is 63/64, the analyzer tangent is 1/5, and the local outcome flips for x=0. This is a designed stress case outside the ordinary one-step input presets. The first 300,000 pulses alone select a three-pulse lag, the opposite port for parity zero and CHSH mask 13. A bit in the mask changes the sign at index x+2y. The frozen slope is 419/10000. No signs, lane count or switching probabilities are supplied to the learner.

| Quantity | What it measures |
|---|---|
| 900,000 slots, 3.6 s | Pilot acquisition, including 600,000 reserved slots |
| 1,087,500 slots, 4.35 s | Sufficient **fresh acquisition** bound with zero assumed drift |
| 7.95 s | Sum of the two acquisition durations before any computation or communication |
| 262,500 slots, 1.05 s | First eligible crossing on **one** new simulation |
| 647 ppm | Largest whole drift allowance still giving a deadline by 240 s under this bound |

The drift allowance is expressed as parts per million of the range of an inverse moment, defined below. It is neither an optical efficiency nor a confidence level. At 648 ppm the forecast is inconclusive. For the hidden law the independently computed inverse-moment excess is −74.96119 ppm, below the pilot upper bound of −35.97400 ppm. Knowing the law reduces this sufficient deadline to 525,000 test slots. Eliminating persistence instead gives +153.92699 ppm. These displayed excesses are absolute multiples of one millionth. The drift figures are fractions of the range. The demo uses independent seed labels 7187 and 7188 with Python pseudorandom generators. Run `python3 -IBS scripts/pilot_control.py` for a separate exact calculation under the example law.

## What is selected before validation

Let d=0 denote scoring the current symmetric pair. For d from 1 through 8, score only with a nontrivial factor when exactly one return was one d slots earlier. Label its port first or second, as fixed in training. With no such past event the factor is one. This affects every current outcome equally. All current losses and disagreements are scored. Start each segment from empty memory. The first d slots in each are neutral.

There are 17 choices including both orders. For each, choose the best of the eight odd CHSH sign masks by its active training sum. Ties favor smaller masks. With signs A, B, C equal to one for a zero and minus one for a one, the base residual is the signed product of A and the parity-selected port minus one half. At d=0 use the average of B and C. Two coordinate sweeps fit corrections whose expectations vanish on the comparison class. The score is rounded on a 1/64 residual grid. The [issuer](../scripts/pilot_plan.py) updates residuals directly and the [reader](../scripts/pilot_reader.py) solves the same updates in a weighted Gram matrix. Both use eight extra counts per cell for this regression only.

The training ranking discounts the empirical signal using its second moment, the validation length and the overlap g=d+1. It uses a quadratic inverse-moment approximation and charge to select a slope in units of 1/10000. Ties favor smaller lag and then the same orientation. Only the exact factor check and the validation inequality below can authorize a forecast. The training rank need not predict actual power. The verifier checks the factor against all deterministic assignments and the affine identities of the [ordered comparison](ordered-ports.md). It pays the full 480-unit correction, including on early termination. The [statistical soundness argument](soundness.md) is unaffected by forecast accuracy. Under its complete premises the one-attempt false acceptance bound remains $2^{-64}$, even if the pilot is misleading.

## What transfers, and with what risk

Write $G_i$ for the normalized factor, $W_i$ for $G_i^{-1/3}$ rounded **up** on the grid $10^{-18}$, and $\mathcal F_i$ for the history through slot i. It may include hidden state. For an eligible window ending at i put

$$
\mu_i=\mathbb E[W_i\mid\mathcal F_{i-g}],\qquad g=d+1.
$$

Every window after the initial d slots is included. A neutral factor contributes one. Conditioning just before the window lets a rare trigger count toward performance without treating its occurrence as given. Reset at each split. Each of the g residue classes is adapted to its own observation times.

**Validation.** The training-only bet $\lambda$ is positive, in multiples of $10^{-6}$, and satisfies $\lambda\max_j|W(j)-1|\le 1/2$. Its scale comes from the training second moment with a fallback to the range cap. In each class, the product of

$$
[1-\lambda(W_i-1)]\exp\{\lambda(\mu_i-1)\}
$$

has conditional expectation at most one given training. This follows by taking the expectation of the affine term and using $1-x\le e^{-x}$ at each step. Conditional Hölder bounds the expectation of the geometric mean of the g products by one. Markov's inequality at the fixed validation end gives, with probability at least 0.99, for n eligible validation windows,

$$
\overline{\mu}_{\rm val}-1\le U =
\frac{4.606g-\sum_i\log[1-\lambda(W_i-1)]}{n\lambda}.
$$

Here $4.606>\log 100$. The program rounds each validation log down. The pilot fixes one table and one bet before the validation read. No search over the validation suffix is allowed. This construction uses familiar [betting](https://arxiv.org/abs/2010.09686) and [lagged forecasting](https://arxiv.org/abs/2110.00115) ideas.

**Transfer premise.** For the chosen deadline N and the hypothetical continuation even after a stop, require pathwise

$$
\overline{\mu}_{\rm test}-1
 \le \overline{\mu}_{\rm val}-1 + D,\qquad
D=10^{-6}\cdot\mathrm{drift\_ppm}\cdot(\max W-\min W).
$$

The averages use the corresponding eligible windows. A sufficient condition is the same bound on the total variation of the two average conditional window laws in millionths, using the same rule. The premise concerns true conditional means. Agreement with the empirical histogram is insufficient. A smaller forecast may require a separate transfer justification for that earlier deadline.

**Test.** Along each class, the product of $W_i/\mu_i$ has conditional mean one given the pilot. Hölder again combines the classes. Let T be the rounded log threshold plus full debit in natural-log units. On any miss at N the true log sum is at most $T+N10^{-15}$. Hence on the validation confidence event and under transfer, conditional miss probability is at most

$$
\exp\left(\frac{(T+N10^{-15})/3+(N-d)(U+D)}{g}\right).
$$

The first complete packet where the exponent is at most $-4.363$ suffices, since $e^{-4.363}<0.01275$. The implementation uses integers, rational inequalities, an independently checked cube root and outward log bounds. No independence between overlapping windows is required. In the example, the selected rule depends on two visits to the same lane. Simultaneously swapping both physical labels leaves the scored factor unchanged. For this fixed rule both initial orientations give the same conditional moment. Fixed independent innovations therefore justify zero drift under the exact toy law. Removing persistence changes the sign of the mean excess. The transfer premise can fail even with unchanged marginal efficiencies.

**Interpretation.** Fix the same history throughout and write $\mathcal H$ for that history at the end of the pilot. The test deadline is then fixed conditional on $\mathcal H$. Under pathwise transfer,

$$
\Pr\{\text{issue and }\Pr(\text{miss by }N\mid\mathcal H)>0.01275\}\le 0.01 .
$$

If this history contains hidden state, the inner probability is conditional on that richer information. To read it as conditioning on recorded bytes alone, use the observable history for both conditional means and require transfer for it. As a conservative consequence, the joint probability of issuing a deadline and missing it is at most 2.275% over both phases. This is not a 97.725% acceptance promise conditional on the event that the learner issued a forecast. Inconclusive pilots remain possible. In a study of the whole workflow count them explicitly. The time figures here cover acquisition. The separate timed service study uses a different frozen algorithm.
