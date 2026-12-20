# What if the score changes sensitivity during a run?

The existing checker conservatively charges the entire 480 units times the largest sensitivity encountered. A [follow-up question](resource-question.md) asks if a smaller, history-dependent debit can preserve the proof, and whether the lower bounds on acquisition time would survive. The answer is yes under the same one-step inequalities. This analytical extension does not change any deployed acceptance rule, timed job or certificate format.

## The smaller debit

Use the same predictable conditional standard robustness rᵢ and scored factor Gᵢ as in the [soundness proof](soundness.md). Suppose the conditional mean of Gᵢ is at most 1+cᵢrᵢ. Let mᵢ be the larger of one and the largest entry of its observable factor table. All factors are nonnegative and chosen before their new inputs. Use log 0 = −∞. Define uᵢ(r) = min(mᵢ, 1+cᵢr) and

    Dₜ(B) = max  Σᵢ log uᵢ(xᵢ)       over xᵢ ≥ 0, Σᵢ xᵢ ≤ B, i ≤ t.

At the realized history, the whole prefix table sequence is known. Maximize over *all* possible allocations for that sequence. The realized allocation is one feasible point whenever the joint budget event holds. The product of Gᵢ/uᵢ(rᵢ) is a nonnegative supermartingale. Consequently a crossing of Σ log Gᵢ − Dₜ(B) ≥ log(1/α) jointly with Σ rᵢ ≤ B still has probability at most α. The choice of optimum can change at every look. No future allocations or secret state enter the test. Unpaid calibration, arbitrary pretrial randomization, stopping, loss handling and the union bound over allocated attempts work as before. This does not allow postselection on a realized budget event.

This is the least log debit dominating every feasible product of these one-step majorants. The statement does not say the majorants are simultaneously attainable by a quantum circuit, or that other testing arguments need this charge. The old debit remains sufficient by log(1+x) ≤ x. One cannot substitute the constant-rate allocation on the actual path. With one unit to spend, one observed slot, sensitivity one and cap two, the product can be two. Using a two-slot horizon to charge only 3/2 would not cover it.

## Exact certificate of optimality

The calculation uses [water filling](https://web.stanford.edu/~boyd/cvxbook/bv_cvxbook.pdf#page=259) with a saturation point. At level w allocate

    xᵢ = min((mᵢ−1)/cᵢ, max(0, w−1/cᵢ))

for positive cᵢ and zero otherwise. The resource consumed is continuous and piecewise linear in w. Sweep the breakpoints 1/cᵢ and mᵢ/cᵢ, counting repeated slots by multiplicity. Use price λ=1/w when the budget binds, the largest slope for zero budget, and zero price if all caps are saturated. A zero-slope factor is already at its upper value one at x=0.

A separate check uses no search. Verify feasibility, λ≥0, λ(B−Σxᵢ)=0 and Uᵢ=1+cᵢxᵢ≤mᵢ. For xᵢ>0 require λUᵢ≤cᵢ. For Uᵢ<mᵢ require cᵢ≤λUᵢ. These conditions imply, for every y≥0,

    uᵢ(y) ≤ Uᵢ[1 + λ(y−xᵢ)] ≤ Uᵢ exp(λ(y−xᵢ)).

For y≤xᵢ use the first slope test or equality at zero. For y≥xᵢ use the second or the cap. Multiply the inequalities and use complementary slackness. The proposed product dominates every feasible one and is itself achieved by the displayed allocation. The [Lean proof](../formal/PrefixCost.lean) checks the supporting inequality, the product optimum conditional on the supplied certificate, the original upper charge, the uniform lower charge, signed calibration for strictly positive factors with finite log increments, and the stopped finite tree for nonnegative factors with the stated one-step bound. The [downstream application](../formal/Audit.lean) sums the bounds given j registered attempt trees with the full 480 units per attempted comparison and total risk at most 2⁻⁶⁴. Construction of a price, the external circuit reduction, parser and honest numerical calculations are outside that formal result.

## Why the class separation survives

For the [finite-deadline comparison](power.md), fix the same signed comparison law at r=B/n, where n is the proposed deadline in slots. For the projected class the comparison need only be positive on the merged alphabet. It can have nonuniform settings after the missing labels are filled in, so using a pointwise maximum mᵢ here matters. The one-step comparison bound is at most uᵢ(r), including that cap. For every t≤n the allocation assigning r to the first t slots costs at most B. Hence

    Σᵢ log uᵢ(r) ≤ Dₜ(B) ≤ B maxᵢ cᵢ.

A hit paid at least Dₜ(B) forces the same threshold hit by the product divided by the comparison factors. The comparison probability is still bounded by α, so all existing class impossibility calculations apply unchanged. Under the specified [feedback coupling](feedback.md) use B/m on the first m active comparison slots and zero on fillers, before truncating the comparison. Feasibility and the separate shortage bound remain intact. This extension concerns class upper bounds on success. A fixed score's exact calendar for the original gate need not hold at the smaller gate.

## Size of the effect

Run `python3 -I scripts/prefix_cost.py`. The [rational witnesses](../results/prefix-cost.json) use the fixed [20 ms design](../math/deadline-20ms.plan) and optionally replace initial entries by the larger printed diagonal with the same average extension. Only multiplicities matter for this prefix optimization. All rows here have 36,100,000 slots and B=480.

| Initial larger table | Old debit in nats | New debit in nats | Saving in nats |
|---|---:|---:|---:|
| None | 25.458143 | 25.458134 | 0.000009 |
| 1 slot | 37.900617 | 25.484499 | 12.416118 |
| 5,000 slots | 37.900617 | 37.757693 | 0.142924 |
| 250,000 slots | 37.900617 | 37.897744 | 0.002873 |

The one-slot example allows slotwise selection. It is outside the registered 5,000-slot calendar. The first row gives a negligible gain in that design. These are differences of thresholds at one prefix, without any measured speed implication. The supporting price and allocations are exact rationals. For the displayed factors in [1,3], the atanh series uses the first 64 odd terms, then bounds the tail by 2z¹²⁹/(129(1−z²)), z=(u−1)/(u+1). The program accumulates multiplicities before rounding out to 10⁻¹⁵ nats. The [tests](../tests/test_prefix_cost.py) include independent 90-digit arithmetic, 300 unordered rate pairs at three budgets with quarter-unit grid challengers, and rejection of invalid optimum witnesses.
