# One randomized decision at a fixed deadline

This is a separate protocol with **one fresh trusted draw after the data are fixed**. It is an additional physical assumption relative to the setting-only procedures. The draw must be uniform independently of the entire committed history, including the resource history. Its value can be public once logged. It cannot be replaced or used as a rescue opportunity for a failed deterministic test. The sharp comparison below gives the same draw permission to all competitors.

## Upper envelope

Take the [shared-setting test class](task-limits.md) including adaptive choice, full calibration history and any allowed looks. Use the [exact behavior coefficient](shared-robustness.md) sₘ of the ideal conditional law. Each coefficient cᵢ lies in [0,1]. Assume there is a nonnegative upper envelope with local mean in [1−cᵢ,1] on the identical-return slice. Every procedure also needs its own physical null reduction. A private random symbol sampled independently after the outputs may be integrated out when checking these means and physical validity. Permit an observed hit only after the exact product charge, a uniformly valid upper bound for it, or the corresponding rule with true pointwise caps as in the earlier comparison. Use one attempt at α=2⁻⁶⁴, B=480.

For any maximum n, using r=B/n on each task up to any allowed stop is feasible. Let M=max(1,(1+sₘ)/(1+B/n)). Honest conditional growth divided by the price at r is at most M. Indeed (1+sₘc)/(1+rc) is monotone and a common upper cap moves a ratio above one toward one. Apply the nonnegative supermartingale proof with normalized factors. At an accepting prefix the normalized product is at least 1/(αMⁿ). Thus power is at most αMⁿ. All histories are included and unused inputs may be virtually continued. The same proof applies when the terminal rule is one additional mean-one multiplier with zero resource coefficient and no new physical trial. No secret is assumed about the main score or stakes.

## Matching the bound through 1,615 tasks

If sₘ>B/n and n≤1615, use c=1 and the [clipped witness](shared-robustness.md) F=1+f/3 at both ports, averaged before multiplication. Necessarily m≥12. At the fixed deadline set

    R = α ∏ᵢ Fᵢ / (1+B/n)ⁿ.

Pointwise R≤α max(1,(4/3)/(1+B/n))ⁿ≤0.992125 for all these n. Accept exactly when a fresh uniform number in [0,1) is below R. For R>0 this is equivalent to multiplying the terminal wealth by 1/R on a favorable draw and by zero otherwise. For R=0 never accept. The multiplier can be set to one there. Its conditional mean is one. This is an application of the [uniformly randomized Markov inequality, Theorem 1.2](https://arxiv.org/pdf/2304.02611#page=3). Sampling it after all data commitments ensures that a response cannot depend on it.

Under the position null define rᵢ to be the *actual* pretrial conditional standard robustness. The same two-sided physical argument gives a nonnegative supermartingale with factors Fᵢ/(1+rᵢ). On the in-budget event at n, the actual product of denominators is at most (1+B/n)ⁿ. Conditional on the fixed observations, the probability of accepting is at most R. Alternatively, augment the supermartingale by its one final multiplier and use the pathwise bound at a paid hit. This proves a joint false acceptance probability at most α even if the budget guarantee is stated only on the accepting prefix. It does not give conditional validity after selecting a favorable resource history. No calibration, setting or response can read the draw before it commits. No earlier positive look is permitted in this construction. The uniform allocation used in the power comparison would undercharge an early prefix of this test.

Under the ideal per-history product law, E[R]=α Mⁿ exactly. When sₘ≤B/n, the upper bound α is attained in the enlarged mathematical class by using a constant factor one with c=0 and an α-probability draw. That degenerate rule has no diagnostic value and is not implemented. The continuous draw is a mathematical statement about the enlarged class. The executable below uses a finite integer and rounds against acceptance.

## A sharp bit threshold

At n=1615, every width up to 236 gives power at most 0.976983941219. At width 237, a=58 and d=5. With k wins, let H(k)=max(0,min(5,k−174)). The factor for two returns is 2(H(k₁)+H(k₂))/15. No division or logarithm is needed during scoring. Compute D=floor(2048 R) with exact integers. Draw one uniform integer U on 0,…,2047 and accept iff U<D. The probability lost to rounding is below 1/2048. A finite draw can be represented by the same terminal multiplier with D/2048 in place of R whenever D>0. If D=0 use multiplier one and never accept.

The [calculation](../scripts/terminal_power.py) verifies that E[R] exceeds 0.97781694, so the finite construction clears 0.97725. No procedure in the priced class can meet the target at 1,614 tasks at any width. Thus 237 is the least width achieving 1,615 in the class with this added randomness. Adding ignored coordinates preserves the result. A fixed 10-bit draw rounded in this way loses too much even on just the event that every task is on the top plateau. This is a control for the particular constant rule. A universal lower bound on entropy would require a separate argument.

The benefit concerns the task count on the specified ideal law. It is unresolved whether 237 also suffices with setting randomness alone. The separate [259-bit construction](vector-width.md) uses no terminal draw. Uniformity, draw timing, registry integrity, complete records, certification latency and success on any physical installation have to be established separately.

## Finite-draw arithmetic

A level j from zero through four means j errors beyond the plateau at 58, with zero denoting any count through 58. Relative to the top factor, the multiplier is (5−j)/5. At 63 or more errors it is zero. Under the honest conditional law the two returns agree. The [saved calculation](../results/terminal-power.json) enumerates the numbers of tasks at each of the four positive, below-top levels. It sums all 495 combinations with at most eight such tasks and no zero factor, evaluating the cutoff for each by integer division. The remaining terms cannot reduce the result.

For the upper bound, lower each task probability on the 2⁻¹⁰⁰ grid and let δ be the total lost mass. If h is the lower bound for a top factor, add 1615δ plus C(1615,9)(1−h)⁹. This covers the loss under successive products and the probability of any nine specified tasks below the top, summed over index sets. The bound on this total error is below 10⁻¹⁸. The following intervals round outwards. They concern honest success before external processing costs.

| Terminal rule | Ideal success probability |
|---|---:|
| Continuous limit | [0.977816945586, 0.977816945587] |
| Eleven bits | [0.977399837054, 0.977399837055] |
| Ten bits | [0.976916073682, 0.976916073683] |

A simpler check subtracts 2⁻¹¹ from the continuous lower bound to give 0.977328664336. At ten bits the rounding loss on the single all-top event gives an upper bound of 0.976936983108. This second calculation does not require enumeration. An independent proof reader reproduced both finite-draw intervals to the displayed precision.

## Replication and laboratory interface

~~~sh
python3 -I scripts/terminal_power.py
./terminal-replay
~~~

The [seeded example](../results/terminal-example.json) reads an entire synthetic capture. Its fake draw is predictable and therefore ineligible as physical evidence. It is fixed independently of which example answer looks favorable. Use the printed verification directory and the following command for an isolated check.

~~~sh
python3 -I terminal_check.py "$directory" --require-accept \
  --pin efe9c9d57a71cfc409764b9ae108ff99ed61cf8fa0453f6d812912d57e0821f5 \
  --response-pin 055b0015c0631f4856bd60646e091d0d5a255fcd4657efc4e9ef2b3010c016b9
~~~

For a new laboratory application, register the canonical output of `terminal.make_plan(job,"timed-vector-lab",source,sampler,geometry)`. The two digests identify the source and sampling procedures, leaving the future draw unknown. Use the [vector framing and gate contract](vector-lab.md). Each of 1,615 records has a 59-byte header and three 30-byte blocks with only 237 bits active in each block. Storage padding is zero. Validate the timing of the entire physical message including any real padding. Each attempt requires one externally registered job, including after process failure. The service reads the binary device separately from the authenticated sampler channel.

~~~sh
python3 -I terminal.py "$plan" "$device" "$out" --pin "$plan_digest" --ledger "$ledger"
~~~

The operator must connect standard output and input to the trusted one-use sampler. The CLI emits one canonical JSON request after the capture, trace and plan have been fixed and independently read back. The request binds the plan, observation chain, job and sampler procedure. The sampler must authenticate the caller, pin this request in its external log and enforce at most one draw per job across interruptions. It returns one canonical JSON line containing `request_sha256` of that request including LF, `sampler_sha256` and the integer `draw` from 0 through 2047. Publish the SHA-256 of the exact response through a separate authenticated log. For a new verification use the registered plan digest and the independent response digest from that log. A digest learned solely from the submitted folder is inadequate. The checker needs only [terminal_check.py](../terminal_check.py), [vector_check.py](../vector_check.py) and [check.py](../check.py).

The check recomputes the committed raw chain, eligibility of all local gates, zero fills, exact product, charge and integer acceptance boundary. The synthetic example has cutoff 2,031 and draw 528. A draw of 2,031 itself must give `NO_ACCEPT`. The CLI checks its receipt before publication and publishes the certificate last. Any communication failure requires withholding acceptance. The local ledger has no authority over other hosts or rolled-back disks. The sampler and registration logs, timing origin, isolation and other physical premises remain external. Count the request, log, sampling, second verification and response latency in any comparison. This protocol contributes no live timing evidence.
