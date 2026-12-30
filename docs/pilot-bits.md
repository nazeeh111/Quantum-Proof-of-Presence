# How much of the pilot does the verifier need to read?

Under the [two visibility laws](visibility-design.md), **1,803 individual isolated outcomes are necessary and sufficient** for the following decision problem. Use 12,500 neutral pilot slots. Read all challenges and ordered receiver bits. Query at most k individual pilot outcomes from the isolated station, with adaptive choice and independent randomization allowed. Then commit to D or F for the remaining test. Demand 97.725% honest acceptance by 3.2 seconds under normal visibility and by 120 seconds under faint visibility. Both deadlines include the pilot. The test uses the same 250 kHz geometry, one attempt, $2^{-64}$ risk and full robustness allowance 480. All post-pilot outcomes are still required.

This is an exact **worst-case count of individual queries**, not an average. It is specific to two designated fixed test continuations, two models and two deadlines. An unrestricted summary computed at the station, a trained state carrying information from earlier experiments, side information that reveals visibility, different scores or changing scores during the test define other problems. For instance a station allowed to send the number of errors over the chosen 1,803 positions could encode that count in eleven bits. The theorem says nothing about minimum network bytes, quantum measurements, all position verifiers, or the transcript size of a physical implementation.

For lower **average** access with the same cap, see [adaptive pilot requests](adaptive-pilot.md). Run `./pilot-bits adaptive --price 50 --simulate normal`. This selects a batch schedule for the specified overhead. The formula for honest success is unchanged.

## Try it

~~~sh
./pilot-bits
./pilot-bits --normal 3.5 --faint 115 --target-ppm 990000
./pilot-bits --normal 2.4 --faint 66.8
~~~

The second example changes the target to 99% and gives an exact count of 2,443. The third has a necessary lower bound but no sufficient rule in the search range. The [separate contrast pilot](visibility-design.md) can meet that third pair of deadlines by using up to 5,900 isolated outcomes. Bounds apply to the stated statistical acquisition clocks. They exclude retrieval time. The query planner searches up to 2,700 outcomes with a fixed 10-bit tie convention. An exact minimum is reported only if a verified construction meets a verified lower bound. Missing that equality leaves an interval or a lower bound.

## Replay without the unqueried pilot outcomes

~~~sh
./pilot-bits --simulate normal --export example
python3 -IBS bits_check.py example/plan.json --evidence example \
  --pin 2d8033146b515019e2cbccf52ea09e9b565f823b81c32bf6b2bf86845d2889f7 \
  --require-deadline normal
~~~

The default synthetic fixture uses seed 9613. The reader's `--require-crossing` checks the full 240-second horizon. Use `--require-deadline normal` or `--require-deadline faint` to check the earlier model-specific deadline as well. This label must come from outside the receipt. Checking a slot count cannot identify a model. It forms the full synthetic pilot inside the simulator. Only the masked record and requested answers reach the test and receipt checker. An export folder must be new. No unqueried pilot answer is exported. This is a stand-alone follow-up example, separate from all registered calendars and visibility pairs.

For an input of your own first register a checked design and digest independently, before looking at a designated pilot. The [default design](../data/pilot-bits.json) is included. To create a different plan add `--save NEW_FILE` when computing its bounds. The supplied software performs offline analysis. It sends no request and cannot substantiate isolation, authentic clocks, authorization, answer provenance or the external job ledger.

~~~sh
./pilot-bits --use PLAN --pin DIGEST --requests input/receiver.bin
./pilot-bits --use PLAN --pin DIGEST --replay input --export receipt
python3 -IBS bits_check.py PLAN --pin DIGEST --evidence receipt
~~~

* **receiver.bin** contains exactly 12,500 six-bit packed slots from the neutral interval. Bits 0,1,2 hold x,u,v. Bit 3 must be zero. Bits 4,5 hold b,c. The top bits must be zero. `--requests` emits the zero-based chronological indices as JSON. Derive the request only after the pilot gates have closed. No device receives feedback during a scored slot.
* **answers.bin** contains the isolated a bit for each requested index, least significant bit first in each byte. Use exactly the requested length with zero high padding. The default plan requests at most 1,803 answers, which fit in 226 bytes before metadata. The query indices are recoverable from the receiver record. Fewer eligible slots give a deterministic fallback to F.
* **test.bin** contains the following complete packed six-bit slots, including the isolated responses. Losses are gated locally exactly as in the [laboratory contract](laboratory.md). The producer consumes through the first eligible crossing or final timeout. The independent reader requires the exact consumed prefix. It binds the two pilot files, requested indices, plan, statistics, region, window and assumptions. Neither program certifies the unobserved pilot bits or the underlying physics.

## Necessity, including adaptive choice

Condition on the entire latent and observed receiver-side pilot, challenges, intended bits and switches. Their distribution is the same at both visibilities. Conditional on these quantities the isolated measurement errors are independent. At parity zero their probabilities are

$$
 p_H=(1-(63/64)(12/13))/2=19/416,\qquad
 p_L=(1-(15/16)(12/13))/2=7/104.
$$

A fresh parity-one error has the same law as a fresh parity-zero error XOR an independent bit of probability $(1-5/12)/2=7/24$. Therefore a simulator with k independent parity-zero errors can generate the transcript of **any** policy with at most k queries. Draw the common receiver-side information, provide answers sequentially from those errors and return the cached value for a repeated question. Reconstruct a from the error, intended bit and $xy$. The simulation uses a kernel independent of the model identity. This is a direct [comparison of statistical experiments](https://doi.org/10.1214/aoms/1177729032). It grants the simulator extra latent information, which can only help the selector.

Let $h$ and $l$ be the probabilities of choosing D in the two models. From the [positive-tilt bound](visibility-design.md#why-the-receiver-only-choice-fails), conditional success with F in the normal case is at most $A=0.000333481646418$ by 3.2 s. With D in the faint case it is at most $B=85\cdot10^{-15}$ by 120 s. The bounds hold after any pilot because the test resets and its relative-score distribution does not depend on the absolute orientation. Matching $\eta=0.97725$ requires

$$
 h\ge h_*=(\eta-A)/(1-A),\qquad l\le l_*=(1-\eta)/(1-B).
$$

For 1,802 clean errors let $H_j,L_j$ denote the binomial masses of observing j errors under the two laws. The likelihood ratio $H_j/L_j$ decreases in j. At threshold 100 put $\lambda=H_{100}/L_{100}$. Any randomized choice of D obeys

$$
 h-\lambda l\le \sum_{j<100}(H_j-\lambda L_j).
$$

This [likelihood-ratio argument](https://doi.org/10.1098/rsta.1933.0009) follows by maximizing each signed contribution separately. But $h_*-\lambda l_*$ is larger. Equivalently the necessary tie probability is at least 0.96732193 while at most 0.96086660 is allowed. The reader checks the strict inequality in integers. Fewer queries can always be padded by ignoring observations, so this excludes every smaller count as well.

## Sufficiency on an actual pilot of 12,500 slots

Request the first 1,803 positions where parity is zero and at least one receiver observed a one. Such a one proves the intended bit is one **under the honest model with no dark counts**. The isolated outcome is an error precisely when it is zero. The eligibility process depends on the two links but the error draws are independent of it given the parity. The eligible count is binomial with probability $(h_{\rm high}+h_{\rm low}-h_{\rm high}h_{\rm low})/4$ per slot. Its lower tail below any k up to 2,700 is less than $10^{-9}$ by Hoeffding's inequality. Charge this shortage even on the branch that would succeed.

Choose D below 101 errors, F above it. On equality choose D when the integer formed by the first ten pilot u bits, least significant bit first, is below 21. The individual shares are fair and independent of parity and the other inputs used for selection under the honest model. This gives tie probability 21/1024 with no extra reveal. With 1,803 draws evaluate the two binomial probabilities $h,l$ at this rule. The negative-tilt upper miss bounds for the correct choices D and F are 0.000006155767714 and 0.000000003785202. Subtracting these and the shortage probability from $h$ and $1-l$ respectively gives lower success bounds **0.97725978** and **0.97726734**. No independence between a correct selection and a future success is needed beyond the uniform conditional bounds.

The oracle used in the lower proof is stronger than the real observation system. It never runs out of opportunities. A finite-pilot construction still reaches its integer boundary. All pilot tests are unscored. Even a false or incomplete pilot cannot authorize a false acceptance by itself. Once the score has been selected and frozen, the correlated adaptive [soundness proof](soundness.md) applies to the complete scored stream. Broken recording structure aborts.
