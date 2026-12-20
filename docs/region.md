# A tighter cylinder for the same four cones

The [registered design](../math/deadline-20ms.plan) allows an axial range of 76–159 m and a radius of 100 m. The original checker encloses the four cones in 76.951–157.736 m by 96.761 m. Checking their intersection jointly gives the same axial range and **94.721 m** as the smallest whole-millimetre outer radius for the stated interval model. A model point at distance 194.2 m between stations reaches a transverse distance of about 94.720707 m. A radius of 94.720 m would exclude it.

This is a post-evaluation geometric calculation. It uses the registered worst-case gates even on slots with fast replies. It cannot tell whether an operation occurred, identify its slot or improve a score. The original cylinder, uncertainty assumptions, score, resource allowance and decision remain in force. No change to the frozen verifier or either comparison arm is needed.

![Section of the two spheres and shorter ellipsoid at a separation of 194.2 m. The tight radius is 94.721 m.](../output/region.svg)

## Check a prefix

~~~sh
./region-check --demo --check results/region.json
~~~

The command extracts three data files from the [bundled example](../output/checked-example.zip) and uses the repository's [independent checker](../check.py). It insists on the fixture plan pin, exact certificate and a crossing. The [result](../results/region.json) belongs to a **two-party transfer with a copied reply**. Its gates and clock are illustrative. It verifies no physical facts.

For a run produced by [the replay](../replay), set `run` to the printed output directory and use

~~~sh
./region-check data/curby.plan "$run/transfer/trace.jsonl" \
  "$run/transfer/certificate.json" \
  --pin 28948c337edd32080308da1d7dd6efcf2fdf7c422fa55234c8e88aede08bbf01 \
  --check results/region.json
~~~

Use the corresponding authenticated external plan pin and add `--raw FILE` for a packed or tagged source. The command always recomputes the result. A mismatch with an optional `--check FILE` fails. This is an attempt-level check. Keep the [whole-job history](jobs.md) and [witness](witness.md) checks when applicable. Do not infer that a pin printed by a producer is an authenticated external registration.

## Projection and attainable bounds

Work in a stationary frame with A at 0 and B at D on the positive axis. Write d and e for the survey bounds, with 0 < d ≤ D ≤ e. Let u,w be distances to A,B. At axial coordinate x and transverse squared radius h, they satisfy u² = x² + h and w² = (D−x)² + h.

In units of mm and ps use v = 299792458 / 10⁹. The earliest sends are sA,sB and latest accepted replies rA,rB. A common time τ exists exactly when

~~~text
u ≤ A = v(rA−sA)/2
w ≤ B = v(rB−sB)/2
u+w ≤ L = v min(rA−sB, rB−sA).
~~~

Indeed the later of the two light-cone arrivals must precede or equal the earlier of the two departure deadlines. Comparing in all four ways gives these inequalities. Throughout, e ≤ L ≤ A+B. The bound concerns the outer data model. Known correlations between the four gates, tighter hardware constraints or a more accurate survey might rule out some of its points.

Let k = min(A,B), and measure z from the station with radius k toward the other. The greatest possible **squared** transverse radius is

| Condition, in order | z at a maximizing point with D = d | Squared radius H |
|---|---:|---:|
| L ≤ 2k | d/2 | (L²−d²)/4 |
| L > 2k and L(L−2k) ≥ d² | 0 | k² |
| Otherwise | a = (d²−L(L−2k))/(2d) | k²−a² |

For the first row the two distances are L/2. For the second they are k and √(d²+k²) ≤ L−k. For the last they are k and L−k, and 0 < a ≤ d/2. All are feasible because L−k ≤ max(A,B). The [checker](../scripts/region.py) verifies feasibility independently at the displayed coordinate, using squared distances U,W. In addition to the two sphere bounds it requires both L²−U−W ≥ 0 and (L²−U−W)² ≥ 4UW. Dropping the sign test can admit an impossible point.

To see why no larger radius is possible, factor

~~~text
(L²−D²)(L²−(D−2z)²) − 4 L² h
    = (L²−(u+w)²)(L²−(u−w)²) ≥ 0.
~~~

The ellipsoid minor radius and the smaller sphere independently give the first two upper bounds. In the remaining case, z ≥ a gives h ≤ k²−a² from the sphere. For z ≤ a use D−2z ≥ d−2a ≥ 0. Both factors in the product on the left are nonnegative, since |D−2z| ≤ u+w. Their product is at most (L²−d²)(L²−(d−2a)²) = 4L²(k²−a²). This argument is valid for all allowed separations and for points beyond the stations. Neither a division by the ellipse minor radius nor a sampled mesh is needed.

## Clock and output fields

The axial endpoints use D = d on the left and D = e on the right. Intersect the two on-axis intervals with [(D−L)/2,(D+L)/2]. The earliest and latest possible local event times use D = d. They are max(sA,sB,(sA+sB+d/v)/2) and min(rA,rB,(rA+rB−d/v)/2). Four exact witness triples in `joint.witnesses` give [D in mm, x in mm, τ in ps] on the axis. The radial witness gives D, x and h. The extrema can occur at different points. A cylinder is an enclosure, so a point inside it need not satisfy all four cones.

For the refined absolute clock interval assume a bound **at every slot**. With origin t₀, offset error z₀, fractional drift ε and nominal elapsed time s, the actual origin lies in [t₀−z₀+s(1−ε), t₀+z₀+s(1+ε)]. With 0 ≤ ε < 1 the earliest origin is bounded at s = 0 and the latest at s = (count−1)P. Add the local times and round the two sums outward once. For the fixture prefix the left edge moves from 1,658,290 to 1,681,290 ps. No per-slot detector or local gate error is removed.

The original `registered.window_ps` also needs a bound on the **consumed prefix**. Its uniform slack is 24,000 ps here. Knowing only a 241,000 ps error bound for the 60-million-slot horizon cannot justify either prefix calculation. For example, start at zero offset and increase the sync error monotonically to +241,000 ps by the last consumed slot. Minimum separation still holds. Without a per-slot drift bound the last witness can occur at 22,999,998,192,759.264 ps, beyond the original upper limit of 22,999,997,975,760 ps.

The `horizon_only.prefix_window_ps` field gives the sensitivity calculation using the entire horizon slack on the consumed slots. In the example it spans [1,441,290, 22,999,998,192,760] ps. If the registered premises are unsupported, withhold the claim. A wider envelope cannot retroactively justify an invalid registration or supply a missing clock guarantee.

Integers in `joint` round outwards in mm or ps. The rational witnesses use reduced strings. The certificate digest covers its canonical bytes including the final newline. The plan and transcript digests identify the exact checked evidence. These are integrity comparisons under trusted external custody. The optional output has no signature or independent authority.

See the [formal argument](../formal/README.md), the [paper](../output/pdf/bell-position.pdf) and the [exhaustive small cases and rejection controls](../tests/test_region.py).
