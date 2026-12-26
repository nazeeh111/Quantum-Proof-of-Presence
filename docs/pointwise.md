# Pointwise improvement, including disagreements

This is a proposal for a post-evaluation mathematical and replay study. It changes no registered decision in the timing studies. Use independent uniform X,U,V, Y = U xor V and all five recorded bits including both replies. Keep the [same tripartite reduction, physical premises and pathwise total standard robustness](soundness.md).

## A complete class of symmetric scores

Let $F_{xyab}$ be the nonnegative score on two replies $b,b$ and $H_{xya}$ on unequal replies, in either order. Write $\bar F_{xya}=(F_{xya0}+F_{xya1})/2$ and let $U_F,L_F$ be the greatest and least local deterministic means on the 16 binary assignments of $a_0,a_1,b_0,b_1$. Fix an upper bound $U>0$ on the mean over tripartite nonsignalling boxes at the sampled inputs $(x,y,y)$.

**Claim.** The undominated symmetric tables with this upper bound are exactly

$$
 (T,\ \bar T_{xya}+(-1)^x d_y)
$$

with nonnegative entries, $U_T\le U$, and every agreement cell of $T$ lying on at least one deterministic assignment of mean $U$. Each such table has exact extrema $L_T,U$ in that relaxation. Every admissible symmetric table is dominated entry by entry by one of these tables. This means domination among normalized scores at the given upper bound. It makes no assertion about tighter physical models.

**Proof.** The upper version of [the diagonal dual](../paper/diagonal.tex) supplies a $T\ge F$ with $U_T\le U$ and

$$
 \sum_x\max_a(H_{xya}-\bar T_{xya})\le0
$$

for each $y$. Thus a $d_y$ between $\max_a(H_{0ya}-\bar T_{0ya})$ and $\min_a(\bar T_{1ya}-H_{1ya})$ exists. The displayed table dominates both the original agreement and disagreement entries. At each $y$ the probability of unequal replies is independent of $x$ by nonsignalling. Thus the shift cancels in the expectation taken over uniform settings. The symmetrized single-end marginal is local by the joint response construction. The mean is consequently between $L_T$ and $U_T$ with both attained by deterministic local assignments that always agree. The initial lower extremum of the original table is at most $L_F\le L_T$.

Visit the 16 cells of $T$ in a fixed order. At a cell add the least remaining slack in the **sum** of the four entries of any assignment using it, namely $4U$ minus the greatest current such sum. Keep the two shifts fixed and use the new averages. No entry decreases, and an assignment that attains $4U$ freezes its four entries. One pass therefore supplies the coverage in the claim. Conversely any feasible table dominating a covered shifted table can first be majorized by another such shifted table by this construction. Its diagonal cannot increase any covered entry, so its entire diagonal is the same. Comparing mismatch entries at $x=0$ and $x=1$ now forces the same shift at each $y$. Hence the original dominator was equal to this table. This proves both directions.

For the corrected constant-disagreement rules in this project there is no LP solve. Set $m_{xy}=\min_a\bar F_{xya}$. The baseline mismatch is $\kappa=\min_y (m_{0y}+m_{1y})/2$. Use $U=U_F$ and $d_y=(m_{1y}-m_{0y})/2$ before the greedy pass. The new mismatch minimum for each $x,y$ before that pass is $(m_{0y}+m_{1y})/2\ge\kappa$. For an original averaged table use zero shifts. In all cases the new charged slope $1-L_T/U$ is no greater than the old one. Simply averaging without the shift need not dominate a constant mismatch score.

## A deterministic advance of each look

Keep a separate state for the original policy and use **its** predictable choices. At a packet start, its prior, all earlier raw counts and its own maximum slope are available. Include the new choice when computing both updated maxima $C,C'$ in upper ticks. Let $G$ be the excess of the new cumulative lower log ticks over the old, before this packet. Both $G$ and $C-C'$ are nonnegative. Keep the full allowance $B$. For a packet of $m$ slots and largest old single-slot lower log tick $r$, use

$$
 d=\min(m-1,\lfloor [G+B(C-C')]/r\rfloor)
$$

for $r>0$, and $d=m-1$ if $r\le0$. Use one new look at $m-d$ and retain the ordinary look at $m$ when distinct. For an endpoint-only baseline, early looks before the final block may be added. If the earlier look fails, process the remaining $d$ slots with exactly the same chosen tables. Do not change the reference choice inside a packet.

On every ordered tape, the new paid score at the earlier look is at least the old paid score at the end plus $G+B(C-C')-dr$. Indeed the new log ticks dominate on the observed part, and the old unobserved suffix contributes at most $dr$. For $r\le0$ the conclusion holds directly. If the original accepts there, the new procedure therefore accepted by the earlier slot, perhaps on a previous packet. This applies to arbitrary loss, arbitrary disagreements, and arbitrary predictable calibration. It orders acceptance indicators under every common continuation law. A premature EOF is never itself a look. Restarting either test after a failure still consumes the attempt. The comparison is on a common immutable stream without policy feedback into acquisition.

For a menu, a uniform lower bound is obtained from the smallest nonnegative candidate slope saving times $B$ and the largest positive old log tick, truncated to one less than the shortest packet. For the constant baseline at the [fixed reference](../math/matched-reference.plan), this gives 614 slots or 2.456 ms at 250 kHz, on **every** accepted tape. The coupling charge gives 234 slots. This does not prove faster wall time. Eligibility at a new within-packet look can require a different release interface.

To check sharpness for this fixed score, the first block may consist entirely of agreements. Number the 16 cells by $4(x+2y)+a+2b$ starting at zero. Take 86 of cell 1, then 105,564 of cell 2, then 144,350 of cell 7. The corrected reference clears its gate at 250,000. The new paid score still falls short with 615 omitted, even allowing a check after every preceding slot. For the coupling charge use 172, 105,641 and 144,187 of those cells. These are admissible orderings, not typical draws.

The soundness proof applies to the transformed sequence itself. It does not observe the adversary's resource use. It never treats the old and new tests as two chances to accept. A shadow calculation only fixes the next choice and earlier look. Forecast errors and a choice of a bad table cannot invalidate the conditional inequalities. The statement excludes agreement-dependent sample selection, stopping on partial data, unauthorized restarts and physical changes to an input because of a decision.
