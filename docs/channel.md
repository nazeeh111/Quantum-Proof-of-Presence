# Plan a Bell test for a new channel

A recent disagreement can tell the verifier which return link will work better on the next slot. The analyzer weights the two settings unequally. Putting the predicted stronger port at the more informative setting can therefore expose a correlation that disappears on averaging. The input source sends the **same intended bit** to both ports. No pulse is rerouted in response to the score.

The planner takes a point or interval for each channel parameter. It searches for a score, a memory rule and a stopping deadline, then submits them to a separate checker. It can also produce a counterexample to a uniform guarantee. It never changes the existing laboratory plan, acquires data, accesses a network or claims a measured speed.

If only an ordered pilot is available, [learn from the recording](pilot.md). Try `./channel learn --demo`. The learner can decline to forecast. It also reports the change in conditions that would make the deadline unsupported.

If several families are credible and none can be selected reliably, [share one risk budget](portfolio.md) with `./channel portfolio --demo`. The five-family example permits complete predictable blackouts as well as arbitrary within-slot loss coupling.

## Start in one command

Run from this checkout on a POSIX host with standard-library Python 3.10 or later.

~~~sh
./channel --simulate
~~~

The default is a designed model. The printed guarantee concerns the honest probability of **acceptance by a specified look**, including every lost pulse. A simulated trajectory can finish before or after that look. It can also time out. The policy continues to the registered horizon on a miss. By default nothing is written. The command does not compile code, fetch dependencies or expand a stored tape.

| Example | What changes |
|---|---|
| `./channel --case cutoff` | A single preceding ordered return can reveal a usable signal. |
| `./channel --case cutoff --lag 2` | An extra slot of delay rules out the target for this calibrated product class. |
| `./channel --case drift` | Certify a deadline over an interval of efficiencies, visibility and switching rates, including history-dependent variation. |
| `./channel --case drift --coupled` | Allow arbitrary dependence between the two loss indicators within each slot. |
| `./channel --case reverse --simulate` | A click tends to predict the other port. |
| `./channel --case symmetric` | Both links are equally efficient. Symmetric scoring is sufficient. |
| `./channel --case fog` | One admissible stationary example refutes a guarantee for the whole box. |
| `./channel --horizon 250000` | The search can be inconclusive. This does not mean no policy works. |

Here is an unfamiliar range with a different analyzer.

~~~sh
./channel --high .982:.989 --low .54:.57 --visibility .977:.988 \
  --rho .61:.75 --tangent 7/33 --lag 1 --save design.json
python3 -IBS channel_check.py design.json
~~~

The two programs exchange a canonical JSON file, typically a few kilobytes. A file must be new. The checker imports no planner, simulation, calibration or search code. A SHA-256 digest identifies the design. Obtain it independently of evidence under review when registration matters.

## Specify the model

| Option | Meaning |
|---|---|
| `--high`, `--low` | Probabilities of on-time reception of a one on the stronger and weaker links. Each can range over a closed interval. The strong lower endpoint must be at least the weak upper endpoint. |
| `--visibility` | Visibility of the ideal maximally entangled measurement, in [0,1]. |
| `--rho` | Signed persistence. The probability of swapping the links is (1 − rho)/2. Use `--rho=-.95:-.85` for a negative interval. |
| `--coupled` | Allow any joint reception probability consistent with the two conditional marginals. The default uses conditionally independent coins. |
| `--tangent` | Tangent of half the analyzer angle in [0,1]. At 1/5 the cosine and sine are 12/13 and 5/13. |
| `--lag` | Delay d, from one to eight slots. Just before slot i the newest usable symbol is i−d. |
| `--packet`, `--horizon` | Spacing of stopping looks and last eligible slot. Use a whole number of packets up to 60 million slots. The rate is 250 kHz. |

Omitted parameters come from the selected example, defaulting to `finite`. Use `--json` for a machine-readable design. Its `model` field is also a valid input to `--profile`, with canonical reduced fractions encoded as strings. A simulated example takes midpoints and independent pseudorandom draws. A positive certificate covers the stated box. Excluding one member of the box does not exclude every member. The analyzer, horizon and rate are fixed before the test. The example geometry is illustrative.

### Exact honest law

Let S be the hidden sign naming the stronger port. Each transition has conditional mean of the product of consecutive signs in the stated persistence interval, given the entire history through the older slot. After the transition and before the settings, choose strong and weak efficiencies h and l and visibility V inside their intervals. This can depend on the past and the current sign. Draw independent fresh fair bits x, u, v and set y = u XOR v. Conditional on these choices, draw a fair intended output z and a local outcome a with

$$
\Pr(a\oplus z=xy\mid x,u,v,z,\text{past and parameters})
   = (1+V t_y)/2,\qquad
(t_0,t_1)=((1-r^2)/(1+r^2),2r/(1+r^2)),
$$

where r is the tangent parameter. Given the sign and parameters, draw two fresh independent Bernoulli coins with probabilities h and l, independent of settings and outcomes. The recorded returns equal z multiplied by each local coin. The stationary examples use a fair initial sign and fixed transition and emission probabilities. This is the [broadcast experiment](memory-design.md) extended to other analyzer choices and varying parameters. With `--coupled`, replace independence between the coins by an arbitrary joint law with those conditional marginals, still independent of the fresh settings and outcomes. The joint law may also depend on history and the sign. The midpoint simulation illustrates one independent member even in this mode. Matching time-averaged loss rates alone does not justify either calculation.

## What the result means

**Certified.** At least 97.725% honest acceptance by the reported acquisition deadline under the specified assumptions. The calculation allows switching probabilities to depend on past history and emissions to use parameters chosen from the box after the current orientation is determined. Choices must precede the fresh settings and emission coins. This is a sufficient bound. It does not estimate startup, communication or CPU time. The separate [measured studies](checking-times.md) and [laboratory contract](laboratory.md) address other questions.

**Ruled out.** A stationary model inside the requested box prevents a uniform guarantee. The bound concerns nonnegative factors calibrated on the [ordered nonsignaling projection](ordered-ports.md) with the whole factor and slope chosen from information through slot i−d. It assumes the peak charge, a fair initial orientation, five observed bits with no hidden-state labels and independent auxiliary randomness. It includes arbitrary stopping. It does not exclude arbitrary physical protocols or an extra trusted sensor. For a current-symmetric factor, swapping today's ports leaves that factor unchanged at each fixed ordered history. A rule that swaps the entire history consistently may still be asymmetric in today's ports.

**Inconclusive.** No sufficient deadline and no general obstruction were certified by this search. A richer predictor, tighter rate estimate or stronger comparison argument might succeed. No extrapolation beyond the horizon is performed.

## Reproduce a decision

~~~sh
./channel --case finite --simulate --export example
python3 -IBS channel_check.py example/design.json \
  --prefix example/prefix.bin --certificate example/certificate.json \
  --pin dfcd1a8388cd68e3161b2c889695ac2473920b4738bd1d4fa52369c05604df56 \
  --require-crossing
~~~

The pinned [design](../data/broadcast-design.json) is the default witness. For long-term replay, use `--use data/broadcast-design.json --pin DIGEST` in place of `--case finite`. Different search environments can rank near-tied candidates differently. The proof checker uses rational arithmetic and integer roots. The stored witness can be checked without reproducing any optimization.

To replay a recording, use `./channel --use PLAN --pin DIGEST --replay FILE`. Add `--timed` for 38-byte records in the [laboratory layout](laboratory.md#canonical-json-and-stream-formats). The default is the six-bit packed format. The issuer stops pulling after the first eligible packet. An unexported replay rewinds a seekable file and rereads only the consumed prefix. With `--export NEW_DIRECTORY`, the complete prefix is saved and checked there. A full export can take 60 MB packed or 2.28 GB tagged. The standalone checker rejects trailing bytes in a purported **exact prefix**. An interrupted or malformed packet aborts. The commitment includes the full design, transcript hash, action hash, score, risk, debit, enclosure and status. Preserve all underlying evidence. An arithmetic replay cannot authenticate a source, chronology, cut, clocks or external register.

## Why the bound travels across changing inputs

The [planner](../scripts/channel.py) searches over slopes, nuisance terms with zero mean on the comparison model, and predictors based on one through four recent single-port clicks in each delay class. It may also use a fixed symmetric factor. The [checker](../channel_check.py) verifies the actual table on deterministic assignments, its range and all remaining identities, the logarithm ticks and the complete 480-unit charge. Floating-point proposal ranking has no authority to certify a result.

For the performance calculation, a state is a signed streak of informative replies relative to the hidden stronger port. The program uses physical labels only. Let the persistence interval have center c and half-width w. Conditional on all earlier states, the expected product of orientations d slots apart lies in the interval centered at c raised to d with radius w times the sum of the first d powers of |c| starting at 1. This follows by a one-step expectation recursion and holds under feedback. For each sign of that product the expectation of a weighted row is affine separately in reception probabilities and visibility. Its maximum is bounded by checking the corners. The two sign bounds are mixed at both endpoints of the d-step interval. A single positive vector must pass every resulting row inequality. Hölder's inequality combines the d residue classes without assuming they are independent.

With coupled losses, write p for the conditional chance of both returns being available. The four conditional masses are p, h−p, l−p and 1−h−l+p. Thus max(0,h+l−1) ≤ p ≤ l. At fixed visibility the expectation is affine in (h,l,p). The upper face is flat. On the lower face one must also check the intersections of h+l=1 with the rectangle edges. The independent reader finds all vertices by intersecting triples of supporting planes. This distinction matters even for the default point. Changing just the coupling assumption in the stored independent witness violates its moment inequality. Request a new design. A negative result can still use a stationary independent member of the larger family.

The symmetric obstruction uses a full comparison law with local crossed marginals. It changes the current unordered symbol distribution while preserving the honest conditional order kernel. The checker verifies the marginal identities, CHSH inequalities and the information needed to reach the target. When the signal is too small to pay the peak debit it instead uses the directly bounded comparison coefficient. The [soundness proof](soundness.md) is separate. Neither the Markov model nor an independently calibrated optical efficiency is needed for the statistical false-acceptance argument.
