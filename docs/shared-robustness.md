# Exact local fraction and robustness for a shared CHSH challenge

This calculation is about **behaviors**. The 480-unit allowance is for **quantum states** conditioned on pretrial memory at the circuit cut. A smaller behavior coefficient in the honest power calculation never reduces that allowance.

## Formula for every positive integer width

The two inputs are uniform bits X,Y. At each fixed pair of inputs take m independent optimal isotropic CHSH pairs. Retain the two aligned output strings. A local strategy can correlate its coordinates arbitrarily. A fresh input pair per coordinate would define a different experiment. Denote the honest box by P and the law of the number J of errors by Bin(m,p) with p=(2−√2)/4. Write πⱼ for its masses. Define

    b = floor(m/4)
    a = b      if m ∈ {1,2,6,10} or (m ≡ 3 mod 4 and m ≤ 59)
    a = b−1    otherwise
    d = m−4a
    η = E[min(4, 4 max(0,J−a)/d)].

Here d lies in {1,…,7}. Use the [local fraction](https://arxiv.org/pdf/1705.07918#page=2), and standard and generalized robustness of nonlocality in the [local and nonsignaling noise conventions](https://arxiv.org/pdf/2311.07077#page=7). The results are

| Quantity | Exact value |
|---|---:|
| Largest λ with P=λL+(1−λ)N, L local, N nonsignaling | η |
| Smallest r with P=(1+r)L−rN, N nonsignaling | (1−η)/3 |
| Smallest r with P=(1+r)L−rQ, Q local, m≤11 | (√2−1)/2 |
| Same, m≥12 | (1−η)/3 |

For m divisible by four, η simplifies to π_b+2π_{b+1}+3π_{b+2}+4 Pr(J≥b+3). At m=236 it is about 0.000038089844725627. The resulting 1,615-task upper bound is 0.976983941219, sharpening the simpler [seven-row certificate](vector-width.md). When m≥12, the maximum honest mean of a nonnegative factor with local expectation in [1−c,1] is exactly 1+c(1−η)/3 for every 0≤c≤1. This is a one-step mean result. It does not determine the stopping-time distribution.

## Why the clipping and linear witnesses suffice

Across the four setting pairs every deterministic assignment gives four error strings with XOR equal to all ones. Each column contributes one or three errors, so the counts sum to between m and 3m. Let

    f(j) = max(−3,min(1,(m−4j)/d)).

If one value is −3 the other three sum to at most 3. Otherwise upper clipping only reduces the sum. Every local expectation of f is in [−3,0]. The honest expectation is 1−η. Since f≤1 pointwise, any local fraction is at most η. Since f≥−3, even arbitrary noise requires r≥(1−η)/3. The factor 1+c f/3 is nonnegative throughout. This clipping is a scaled Hamming-distance case of [Knill et al.](https://arxiv.org/pdf/1409.7732#page=18). The linear witness (m−4j)/(2m) has local means in [−1,0] and honest mean (√2−1)/2, giving the other standard lower bound.

## Constructing exact local terms

Let Tⱼ be the box with j errors placed uniformly, a uniform first output string and the second string fixed by the required parity and the error mask. Each Tⱼ is nonsignaling. P=ΣπⱼTⱼ.

Each tuple (j₁,j₂,j₃,j₄) stands for the equally weighted mixture of its four boxes. Put t=(Σjᵢ−m)/2. If t is an integer in [0,m] and Σ max(0,t−jᵢ)≤t, it is local. Make t columns of three errors. Assign at least max(0,t−jᵢ) omissions to row i and distribute any remaining omissions to total t. Supply the remaining row counts with singleton columns. Thus every column has odd parity. Randomly permute the rows among the setting pairs and the coordinates before solving the four XOR equations. Solve three edges of the square first. The last equation follows from parity. Add a common uniform output mask. At each observed setting this constructs exactly the tuple mixture. In particular any nonnegative tuple adding to m works.

### Local extraction

For every j≥a+d take one unit at j with three partners dividing m−j as equally as possible, at πⱼ units per entry. Here and below a unit per entry means four units of tuple mass. For the middle counts use tuples of the form a+(i₁,i₂,i₃,i₄) with digits summing to d. The incidence matrix A has row i=1,…,d−1 and columns the chosen tuples, counting occurrences of digit i. Solve A w=(π_{a+1},…,π_{a+d−1}) exactly. For b≥40 use

| d | Tuples | Smallest w / π_b at least | Demand at a / π_b at most, including high counts |
|---|---|---:|---:|
| 4 | 0013 0022 1111 | .183693 | 1.632139 |
| 5 | 0014 0113 0122 1112 | .030183 | 1.082960 |
| 6 | 0015 0024 0123 1113 1122 | .055322 | .656608 |
| 7 | 0016 0115 0124 1114 1123 1222 | .025857 | .308820 |

The tuples use all masses above a. The middle tuples have total excess d over four copies of a, hence contribute exactly their total weight to the expression for η. Each upper-tail tuple also contributes its entire weight through its one count at or above a+d. The remainder is supported at j≤a with mass 1−η. This attains the local fraction. For every remaining count j adjoin m−3j to three copies of j. The tuple is local and the extra box is nonsignaling. Each unit of residual Tⱼ thus equals four thirds of a local box minus one third of a nonsignaling box. This proves the generalized robustness formula.

### Uniform supply check

Write r=m−4b, u=p/(1−p)=3−2√2 and z=.515>3u. For b≥40 we have a=b−1. Starting from π_b, the i-th ratio of binomial probabilities, at i≥1, is u(3b+r−i+1)/(b+i). Bound it above by z and below by .171(120+r−i+1)/(40+i). Multiply the endpoints and apply the corresponding row of the inverse matrix, using the adverse endpoint for each sign. The table bounds the resulting weights. Add at most z^(d−1)(3+2z+z²) to the middle demand at a. It covers the first three upper-tail tuples. In each row the result times .172(3+(r+1)/40) is below one. Since π_b/π_a=u(3+(r+1)/b), the supply suffices.

At j=a−h with h≥1, the five demand weights 1,2,3,2,1 start at k=m−3j−2. Interpret out-of-range terms as zero. Pair the consecutive binomial-coefficient ratios in π_k/πⱼ from the outside in. For two indices i,l with i+l=j+1+k the product is

    (m+1−i)(m+1−l)/(il) = 1 + (m+1)(m+1−i−l)/(il).

The numerator of the fraction is nonnegative. The outer pair gives the largest value 3(3b+r+h+1)/(b+r+3h+1)≤9, so each pair contributes at most z² after including odds. Any middle singleton contributes at most z. Since k−j=d+4h−2≥6, the demand ratio is at most z⁶(1+z+z²)²<.06.

## Making the signed remainder local

For b≥40 take K=ceil(m/4). Group every remaining j<K/3 with two copies of some k≥ceil(K/2), reducing each balance before continuing. We can split a mass fractionally. Then group remaining counts with themselves. For a triple (j,k,k) let D be K or K+1 with the parity of j. Adjoin m−D. The number (j+2k−D)/2 is a nonnegative integer because the sum is at least K and has the parity of D. It is at most k. Overlap the two sets of size k by this number of columns and take the set of size j disjoint from both. Their XOR has size D. Fill the complementary m−D columns with the fourth row. Thus the positive tuple is local.

To subtract the fourth boxes collectively, consider their complements of sizes K and K+1. Flipping every bit at one party is local. When m is even each constant tuple works. When m is odd use the two tuples with respectively one and three larger entries. Both are local by the tuple criterion. These realize every mixture of the two counts having each proportion between one quarter and three quarters. We verify those proportions next.

### Donors and parity

Let L=.93^b and H=1.5 × .87^b. Markov's inequality applied to the binomial generating function (1−p+pz)^m at z=.53,.83,1.8 gives

    Pr(J≤b/3) ≤ L,     Pr(J≤b/2) ≤ .993^b,     Pr(J≥b) ≤ H.

For example the three bases are at most (1−.47 × .146)⁴/.53^(1/3), (1−.17 × .146)⁴/.83^(1/2), and (1+.8 × .147)⁴/1.8, respectively. The last expression permits up to three further factors 1+.8 × .147 with product below 1.5. At most 4H was extracted. The donor interval contains every integer strictly between b/2 and b. The small counts j<K/3 satisfy j≤b/3. At b≥40 we have 2L < 1−.993^b−5H. Hence there is enough donor mass.

Originally each parity has mass at least 1/2−2⁻⁸¹ since E[(−1)^J]=2^(−m/2). After extraction, grouping into triples changes the parity distribution of the mass assigned to triple labels j by at most 2L. Only the donors can change labels. Therefore each parity still receives at least 1/2−2⁻⁸¹−4H−2L>1/4 in original mass. Normalization within the residual only increases this lower bound. The subtracted distribution is local. Since the mass subtracted is (1−η)/3 the standard bound is attained.

## Finite cases and independent check

For m=1,…,159 the [generator](../scripts/shared_robustness.py) works in the field of rational numbers with √2. Explicit integer weights come from the coefficients of ((2+√2)+(2−√2)x)^m/4^m. For d=1 there are no middle columns. Use 0011 for d=2 and 0012,0111 for d=3. For the other d use these supports in the finite range.

| d | Columns |
|---|---|
| 4 | 0013 0022 0112, with 1111 replacing 0112 for m<20 |
| 5 | 0014 0023 0113 1112 |
| 6 | 0015 0024 0033 1113 1122, with 0114 replacing 0033 at m=14,18 |
| 7 | 0016 0025 0115 1114 1123 1222 |

Each mass and all signs are verified exactly. This covers local fraction and nonsignaling noise through the same extraction. For m≥12 use the remainder described above, choosing donors in increasing order and taking the largest feasible amount each time. At m=12 through 20 and 25 through 27 use the [listed signed columns](../data/shared-bases.json) instead of the triple procedure. At m≤11 use the listed columns directly on the full P. Each entry has a sign and four base-28 digits (0 through 9 and a through r) giving the row counts. Solve the signed incidence equations by exact elimination. Require nonnegative weights, zero residual, realizable local tuples, unit signed mass and total negative mass equal to the witness value. Numerical linear programs suggested the small supports. Their outputs are unnecessary to verify the identities. No rounding tolerance is allowed.

Run the following from the repository root. The [standalone reader](../width_check.py) constructs actual parity masks and expands the binomial law by a different recurrence. It tests both possible clipping transitions and the linear functional. The 173 checked widths include every finite case, the first four under the uniform argument and ten larger widths. The general argument covers all positive integers, while the exporter accepts widths through 4,096.

```sh
python3 -I scripts/shared_robustness.py --independent
python3 -I width_check.py
python3 -I scripts/shared_robustness.py --width 231 --export width231.json
python3 -I width_check.py --mixture width231.json
```

The [236-bit signed mixture](../results/shared-236.json) contains only exact behavior weights. No score can infer the physical independence of the coordinate pairs or the value of the state resource from these algebraic certificates.
