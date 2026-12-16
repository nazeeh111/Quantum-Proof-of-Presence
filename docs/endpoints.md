# What can be inferred without trial order?

This is a retrospective, conditional calculation. For an eligible nonnegative factor depending on the four equally likely setting pairs (and three outcomes), choose a local deterministic response reproducing any one cell at its setting. That cell occurs with probability 1/4. The expectation constraint implies that every entry is at most four. This bound holds also for the two validated constructions. The example of an invalid printed table is a warning that the unreleased run tables cannot simply be assumed valid.

Suppose there are m real trials, the full terminal robustness charge D in bits is paid at every look, each factor is positive and at most four and the reported endpoint H is accurate to e bits. For every ordering,

    sum_{i <= m-r} log2(G_i) - D >= H - e - 2r.

Thus a displayed score at least 64+e+2r implies a possible acceptance by the (m-r)th real slot if every slot is an eligible look. Artificial terminal factors of one add no raw log evidence. The charge stays fixed. This uses a bound on how much the unknown suffix can add, not a guess at its order.

The [computed counts](../results/endpoint_bounds.json) give at least 101 of 103 bounded instances at r=12 and all 102 passes at r=9 even allowing e=1. At 250 kHz, twelve periods correspond to 48 microseconds. No observed run-time gain follows. This is far shorter than the one-second looks in the evaluated stream. No such lower-count bound reaches 227 of 232 basic instances even at the terminal score.

The printed agreement weights 1.0836976498 and 0.7390162290 supply a separate control. A thousand favorable terms and 100 adverse terms give the same final 72.330098 bits whether the favorable or adverse block goes first. The first crossings are 552 and 1,029. With 140 adverse terms the final score is 54.877216 bits, yet one ordering crosses and the other never does. The script checks the values through the actual stream engine. No aggregate was expanded into a purported recorded sequence.
