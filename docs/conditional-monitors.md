# What a measured deadline can establish

A reader can check an observed receipt time only up to clock assumptions. There is also sampling uncertainty about delivery across requests. Those are different uncertainties. This document gives a second proof of the conditional timing tests, including cases where the recorded data leave the true answer unknown. The [Lean development](../formal/Monitor.lean) checks a finite version from an observed-record tree.

## An observable history

For a selected arm and a fixed elapsed deadline, let Hᵢ be the recorded history after i requests. The hidden event Yᵢ is that the service returns a checked acceptance by the deadline. A verified timeout has Yᵢ=0. Let Lᵢ≤Yᵢ≤Uᵢ be recorded binary flags determined by the timing enclosure. For an interruption set (Lᵢ,Uᵢ)=(0,1), even if parts of a favorable receipt were available. The order is a physical measurement assumption. A trusted, complete registry and justified timestamp bounds are still needed.

Use the average of θᵢ=E[Yᵢ | Hᵢ₋₁] as the target probability. This average can itself be random, including at a stopped sample size. The quantile is the first deadline where the corresponding average conditional CDF reaches q. Assign a timeout acceptance time of positive infinity. A shared environment, autocorrelated load, common source data and gradual service degradation are allowed. The result applies to the histories and schedule of this workload. It does not promise the same performance for an independent repeat or a changed host.

One can use the same theorem for conjunctions and disjunctions. To lower-bound timely delivery of every arm in a list, require all their certain flags. To upper-bound early delivery by any arm in a list, use the union of their possible flags. Each probability order holds pointwise after conditioning, without independence between arms. The choices in the [calibrated](paired-design.md), [fixed](fixed-design.md), [stored](service-design.md) and [grouped](grouped-service.md) designs are predeclared.

## Why optional inspection is valid

Fix z>0 and d(x)=x+z(1−x). Take Xᵢ=Lᵢ if z<1 or Xᵢ=Uᵢ if z>1. Either way

    E[d(Xᵢ) | Hᵢ₋₁] ≤ d(θᵢ).

The inequality follows from the direction of the affine slope and the ordering of the two observable indicators. It holds without learning any previous hidden Y. In a finite tree each visible branch can carry a conditional probability of the hidden event. No binary resolution of a censored history is assumed.

Write D=d(q) and mₙ=Σ(1−Xᵢ). Start at one. After n steps consider

    Wₙ = z^mₙ / Dⁿ × exp{(z−1)(Σ θᵢ−nq)/D}.

Its expected factor at step i is at most (1+vᵢ) exp(−vᵢ), where vᵢ=(1−z)(θᵢ−q)/D. This is at most one by 1+v≤exp(v). The process is nonnegative and adapted to the visible records. The θᵢ are theoretical predictable quantities and need never be estimated or used by the controller. Even when two underlying histories share the same recorded data, their hidden details are integrated out before this step.

Test the observable inequality α z^mₙ ≥ Dⁿ. For z<1 a mistake requires Σθᵢ≤nq. For z>1 it requires Σθᵢ≥nq. On either type of error the exponent in Wₙ is nonnegative, so Wₙ≥1/α. Ville's inequality makes the probability of any such mistaken qualification at most α over all permitted inspections. The formal proof charges a false leaf one and an uncounted leaf zero, then works backwards by the conditional inequality. An event of ever making a mistake can be represented by stopping at its first occurrence. A sum bound covers multiple deadlines and arms. All observations in this argument are service requests. It neither changes a quantum risk budget nor validates a trial source.

## The largest family tested here

The grouped experiment uses 2,048 warm requests, six alternatives, 58 deadlines and two directions. Each of 696 tests has α=1/13,920. For q=3909/4000 the lower bet z=2/5 yields D=19,727/20,000. The upper bet z=9/5 yields D=20,364/20,000. The [downstream proof](../formal/Audit.lean) checks the integer powers at 20 versus 21 and 80 versus 79 misses. Thus 2,028 certain arrivals suffice in the lower direction and at most 1,968 possible arrivals suffice in the upper direction. The [cross-check](../tests/test_monitor.py) compares these inequalities with the actual grid and rational tests. The proof takes as premises the correspondence between program outputs and recorded branches and the timing envelopes.
