module

public import BellStop
public import Monitor

/-!
Direct tail bound for the registered delivery comparisons.
The process may choose each recorded conditional law using the whole past.
The bad event has few failures and large accumulated conditional failure mass.
-/

@[expose] public section
noncomputable section
namespace DeliveryRisk
open Real Finset

/-- The four nontrivial states allow zero through three additional misses. -/
inductive Credit where
  | spent | last | one | two | three

def lower : Credit → Credit
  | .spent | .last => .spent
  | .one => .last
  | .two => .one
  | .three => .two

def poly : Credit → ℝ → ℝ
  | .spent, _ => 0
  | .last, _ => 1
  | .one, x => 2 + x
  | .two, x => 3 + 2*x + x^2/2
  | .three, x => 4 + 3*x + x^2 + x^3/6

def cap (z : ℝ) := 1 + z + z^2/2 + z^3/6 + z^4/24 + z^5/100

theorem cap_bound {z : ℝ} (hz : 0 ≤ z) (ht : z ≤ 1) : exp z ≤ cap z := by
  have h := Real.exp_bound' (n := 5) hz ht (by decide)
  norm_num [Finset.sum_range_succ, Nat.factorial] at h
  unfold cap
  linarith

theorem nonneg (k : Credit) {x : ℝ} (hx : 0 ≤ x) : 0 ≤ poly k x := by
  cases k <;> simp only [poly] <;> positivity

theorem ordered (k : Credit) {x : ℝ} (hx : 0 ≤ x) : poly (lower k) x ≤ poly k x := by
  rw [← sub_nonneg]
  cases k <;> simp only [poly, lower] <;> ring_nf <;> positivity

theorem polynomial (k : Credit) {x z : ℝ} (hx : 0 ≤ x) (hz : 0 ≤ z) :
    ((1-z) * poly k x + z * poly (lower k) x) * cap z ≤ poly k (x+z) := by
  rw [← sub_nonneg]
  cases k <;> simp only [poly, lower, cap] <;> ring_nf <;> positivity

def value (k : Credit) (x : ℝ) := poly k x / exp x

theorem local_step (k : Credit) {x z : ℝ} (hx : 0 ≤ x) (hz : 0 ≤ z) (ht : z ≤ 1) :
    (1-z) * value k x + z * value (lower k) x ≤ value k (x+z) := by
  have h := add_nonneg (mul_nonneg (sub_nonneg.mpr ht) (nonneg k hx))
    (mul_nonneg hz (nonneg (lower k) hx))
  unfold value
  rw [← mul_div_assoc, ← mul_div_assoc, ← add_div, exp_add, div_le_div_iff₀ (exp_pos _)
    (mul_pos (exp_pos _) (exp_pos _))]
  have b := (mul_le_mul_of_nonneg_left (cap_bound hz ht) h).trans (polynomial k hx hz)
  rw [mul_comm (exp x), ← mul_assoc]
  exact mul_le_mul_of_nonneg_right b (exp_pos x).le

theorem comparison (k : Credit) (q : ℝ) {p : ℝ} (hp : 0 ≤ p) (ht : p ≤ 1) :
    (1-p) * value k (max (q-p) 0) + p * value (lower k) (max (q-p) 0) ≤
    value k (max q 0) := by
  let x := max (q-p) 0
  let z := min p (max q 0)
  have hx : 0 ≤ x := le_max_right _ _
  have hz : 0 ≤ z := le_min hp (le_max_right _ _)
  have hz' : z ≤ p := min_le_left _ _
  have split : x + z = max q 0 := by
    dsimp [x, z]
    rcases le_total q 0 with h | h
    · rw [max_eq_right h, min_eq_right hp, max_eq_right (by linarith : q-p ≤ 0), add_zero]
    · rw [max_eq_left h]
      rcases le_total p q with e | e
      · rw [min_eq_left e, max_eq_left (by linarith : 0 ≤ q-p)]
        ring
      · rw [min_eq_right e, max_eq_right (by linarith : q-p ≤ 0), zero_add]
  have h := local_step k hx hz (hz'.trans ht)
  rw [split] at h
  apply le_trans _ h
  have a : value (lower k) x ≤ value k x :=
    div_le_div_of_nonneg_right (ordered k hx) (exp_pos x).le
  change (1-p) * value k x + p * value (lower k) x ≤ _
  linarith [mul_nonneg (sub_nonneg.mpr hz') (sub_nonneg.mpr a)]

/-- The miss set can be any set of outcomes, including interruptions. -/
structure Law (n : ℕ) where
  prob : Fin n → ℝ
  nonneg : ∀ i, 0 ≤ prob i
  total : ∑ i, prob i = 1
  miss : Fin n → Bool

def Law.mean {n : ℕ} (a : Law n) :=
  ∑ i, if a.miss i then a.prob i else (0 : ℝ)

def afterMiss {n : ℕ} (a : Law n) (k : Credit) (i : Fin n) :=
  if a.miss i then lower k else k

theorem interval {n : ℕ} (a : Law n) : 0 ≤ a.mean ∧ a.mean ≤ 1 := by
  unfold Law.mean
  constructor
  · apply sum_nonneg
    intro i _
    split
    · exact a.nonneg i
    · exact le_rfl
  · rw [← a.total]
    apply sum_le_sum
    intro i _
    split
    · exact le_rfl
    · exact a.nonneg i

theorem envelope {n : ℕ} (a : Law n) (k : Credit) (q : ℝ) :
    (∑ i, a.prob i * value (afterMiss a k i) (max (q-a.mean) 0)) ≤ value k (max q 0) := by
  refine le_trans ?_ (comparison k q (interval a).1 (interval a).2)
  let x := max (q-a.mean) 0
  change (∑ i, a.prob i * value (afterMiss a k i) x) ≤
    (1-a.mean)*value k x + a.mean*value (lower k) x
  have eq : 1 - a.mean = ∑ i, if a.miss i then 0 else a.prob i := by
    rw [← a.total, Law.mean, ← sum_sub_distrib]
    exact sum_congr rfl fun i _ => by cases a.miss i <;> simp
  rw [eq, sum_mul, Law.mean, sum_mul, ← sum_add_distrib]
  apply le_of_eq
  exact sum_congr rfl fun i _ => by cases h : a.miss i <;> simp [afterMiss, h]

/-- A finite adaptive tree. At a step subtract the conditional probability
of failure before drawing the outcome. Only a leaf with enough accrued
conditional mass and at least one credit left can return one. -/
inductive Tree : Credit → ℝ → ℝ → Prop where
  | reject (k : Credit) (q : ℝ) : Tree k q 0
  | qualify {k : Credit} {q : ℝ} (live : k ≠ .spent) (paid : q ≤ 0) : Tree k q 1
  | step {k : Credit} {q : ℝ} {n : ℕ} (a : Law n) (v : Fin n → ℝ)
      (children : ∀ i, Tree (afterMiss a k i) (q-a.mean) (v i)) :
      Tree k q (∑ i, a.prob i * v i)

theorem risk {k : Credit} {q r : ℝ} (tree : Tree k q r) :
    r ≤ value k (max q 0) := by
  induction tree with
  | reject k q =>
    exact div_nonneg (nonneg k (le_max_right _ _)) (exp_pos _).le
  | @qualify k q live paid =>
    rw [max_eq_right paid]
    cases k <;> norm_num [value,poly] at *
  | @step k q n a v children ih =>
    refine le_trans ?_ (envelope a k q)
    exact sum_le_sum fun i _ => mul_le_mul_of_nonneg_left (ih i) (a.nonneg i)

/-- Clear the exponential using any verified denominator. -/
theorem cover {k : Credit} {q r α d : ℝ} (tree : Tree k q r)
    (h : 0 ≤ q) (ha : 0 ≤ α) (lo : d ≤ exp q) (hi : poly k q ≤ α * d) :
    r ≤ α := by
  have t := risk tree
  rw [max_eq_left h, value] at t
  exact le_trans t ((div_le_iff₀ (exp_pos q)).mpr (le_trans hi (mul_le_mul_of_nonneg_left lo ha)))

theorem substep {x d : ℝ} (hx : 0 ≤ x) (hd : 0 ≤ d)
    (h : d ≤ ∑ i ∈ range 14, (x/16)^i / i.factorial) : d^16 ≤ exp x := by
  have t := pow_le_pow_left₀ hd (h.trans
    (Real.sum_le_exp_of_nonneg (show (0:ℝ) ≤ x/16 by positivity) 14)) 16
  rw [← Real.exp_nat_mul] at t
  rw [show (↑(16 : ℕ) : ℝ) * (x / 16) = x by norm_num; ring] at t
  exact t

set_option maxHeartbeats 1200000 in
theorem pair_180 {r : ℝ} (h : Tree .last (180*91/4000) r) :
    r ≤ 16655746283 / 10^12 := by
  refine cover h (by norm_num) (by norm_num)
    (substep (d := 129167199591710/10^14) (by norm_num) (by norm_num) ?_) ?_
  · norm_num [sum_range_succ, Nat.factorial]
  · norm_num [poly]

set_option maxHeartbeats 1200000 in
theorem pair_280 {r : ℝ} (h : Tree .one (280*91/4000) r) :
    r ≤ 14330772718 / 10^12 := by
  refine cover h (by norm_num) (by norm_num)
    (substep (d := 148903014704309/10^14) (by norm_num) (by norm_num) ?_) ?_
  · norm_num [sum_range_succ, Nat.factorial]
  · norm_num [poly]

set_option maxHeartbeats 1200000 in
theorem pair_348 {r : ℝ} (h : Tree .two (348*91/4000) r) :
    r ≤ 18287928031 / 10^12 := by
  refine cover h (by norm_num) (by norm_num)
    (substep (d := 164019067447230/10^14) (by norm_num) (by norm_num) ?_) ?_
  · norm_num [sum_range_succ, Nat.factorial]
  · norm_num [poly]

set_option maxHeartbeats 1200000 in
theorem triple_396 {r : ℝ} (h : Tree .three (396*91/4000) r) :
    r ≤ 28625756934 / 10^12 := by
  refine cover h (by norm_num) (by norm_num)
    (substep (d := 175604215291203/10^14) (by norm_num) (by norm_num) ?_) ?_
  · norm_num [sum_range_succ, Nat.factorial]
  · norm_num [poly]

theorem three_looks {r s t : ℝ}
    (a : Tree .last (180*91/4000) r) (b : Tree .one (280*91/4000) s)
    (c : Tree .two (348*91/4000) t) : r+s+t ≤ 49274447032/10^12 := by
  linarith [pair_180 a, pair_280 b, pair_348 c]

/-- A positive tilt lets us reuse the observable-history theorem directly,
including when true delivery is hidden. Its rational ceiling at 140 is the
same to twelve places as the all-success AM--GM bound. -/
def nativeTest : Monitor.Test where
  q := 3909/4000
  z := 1/10^12
  α := 39883666362/10^12
  zpos := by norm_num
  risk := by norm_num
  denom := by norm_num [Monitor.affine]

set_option maxHeartbeats 1600000 in
theorem native_wrong {s : Monitor.State}
    (n : s.count = 140) (m : s.misses = 0) (low : s.total ≤ 140*(3909/4000)) :
    Monitor.Wrong nativeTest s := by
  constructor
  · rw [n, m]
    norm_num [nativeTest, Monitor.affine]
  · rw [n]
    apply mul_nonneg_of_nonpos_of_nonpos
    · norm_num [nativeTest]
    · apply sub_nonpos.mpr
      simpa [nativeTest] using low

theorem native_upper {r : ℝ} (h : Monitor.Tree nativeTest Monitor.empty r) :
    r ≤ 39883666362/10^12 :=
  Monitor.adaptive h

/-- Simultaneous union bound for all three comparisons on this recording. -/
theorem all_comparisons {u r s t v : ℝ}
    (a : Monitor.Tree nativeTest Monitor.empty u)
    (b : Tree .last (180*91/4000) r) (c : Tree .one (280*91/4000) s)
    (d : Tree .two (348*91/4000) t) (e : Tree .three (396*91/4000) v) :
    u + (r+s+t) + v ≤ 117783870328/10^12 := by
  linarith [native_upper a, three_looks b c d, triple_396 e]

end DeliveryRisk
