module

public import PrefixCost
public import Mathlib.Tactic.FieldSimp

/-!
Finite honest power for predictable tests of string-valued tasks. The
conditional mean inequalities are premises. None of the performance
hypotheses are used by PrefixCost.joint (the null test).
-/

@[expose] public section
noncomputable section
namespace TaskPower

open Real Finset
open PrefixCost (Rate Allocation Covers)

/-- The centered score for one setting, clipped to the allowed interval. -/
def clip (x : ℝ) := max (-3) (min 1 x)

theorem clip_low (x : ℝ) : -3 ≤ clip x := le_max_left _ _

theorem clip_high (x : ℝ) : clip x ≤ 1 :=
  max_le (by norm_num) (min_le_left _ _)

theorem clip_le {x : ℝ} (h : -3 ≤ x) : clip x ≤ x :=
  max_le h (min_le_right _ _)

theorem clip_eq {x : ℝ} (h : x ≤ -3) : clip x = -3 :=
  max_eq_left ((min_le_right _ _).trans h)

/-- Sum of four local terms after both truncations. -/
theorem local_clip {a b c d : ℝ} (h : a+b+c+d ≤ 0) :
    clip a + clip b + clip c + clip d ≤ 0 := by
  rcases le_total a (-3) with x|ha
  · rw [clip_eq x]; linarith [clip_high b, clip_high c, clip_high d]
  rcases le_total b (-3) with x|hb
  · rw [clip_eq x]; linarith [clip_high a, clip_high c, clip_high d]
  rcases le_total c (-3) with x|hc
  · rw [clip_eq x]; linarith [clip_high a, clip_high b, clip_high d]
  rcases le_total d (-3) with x|hd
  · rw [clip_eq x]; linarith [clip_high a, clip_high b, clip_high c]
  linarith [clip_le ha, clip_le hb, clip_le hc, clip_le hd]

/-- Lifting a signed-local representation to a one-step honest bound. -/
theorem affine {pos neg g s c : ℝ}
    (hs : 0 ≤ s) (upper : pos ≤ 1) (lower : 1-c ≤ neg)
    (dom : g ≤ (1+s)*pos-s*neg) : g ≤ 1+s*c := by
  have u := mul_le_mul_of_nonneg_left upper (show 0 ≤ 1+s by linarith)
  have l := mul_le_mul_of_nonneg_left lower hs
  linarith

/-- The complementary comparison needs only nonnegativity of the
    additive envelope on arbitrary outputs, including nonlocal ones. -/
theorem two_bounds {pos neg pos' neg' g s a c : ℝ}
    (hs : 0 ≤ s) (ha : 0 ≤ a)
    (upper : pos ≤ 1) (lower : 1-c ≤ neg)
    (dom : g ≤ (1+s)*pos-s*neg)
    (upper' : pos' ≤ 1) (lower' : 0 ≤ neg')
    (dom' : g ≤ (1+s*a)*pos'-s*a*neg') :
    g ≤ 1+s*min a c := by
  rw [mul_min_of_nonneg _ _ hs, add_min]
  exact le_min (by simpa using
    (affine (c:=1) (mul_nonneg hs ha) upper' (by linarith) dom'))
    (affine hs upper lower dom)

/-- The exact-product convention allows a uniform expenditure r at
    each time through n whenever n*r ≤ B. -/
def uniform (r : ℝ) : List Rate → ℝ
  | [] => 1
  | u :: us => uniform r us * u.upper r

theorem feasible (us : List Rate) {r : ℝ} (hr : 0 ≤ r) :
    Allocation us (us.length*r) (uniform r us) := by
  induction us with
  | nil => simpa [uniform] using Allocation.empty
  | cons u us ih =>
    simpa [uniform,add_mul] using Allocation.add u r hr ih

theorem exact_gate {us : List Rate} {B K D V r : ℝ} (hr : 0 ≤ r)
    (hK : 0 ≤ K) (budget : us.length*r ≤ B)
    (actual : Covers B us D) (hit : K*D ≤ V) :
    K*uniform r us ≤ V :=
  (mul_le_mul_of_nonneg_left (actual (feasible us hr) budget) hK).trans hit

/-- The conventional maximum-coefficient cost also covers this
    particular product of exponential factors. -/
def conventional (r : ℝ) : List Rate → ℝ
  | [] => 1
  | u :: us => conventional r us * exp (r*u.c)

theorem peak {us : List Rate} {C r : ℝ} (hr : 0 ≤ r)
    (bound : ∀ u ∈ us, u.c ≤ C) :
    conventional r us ≤ exp (us.length*r*C) := by
  induction us with
  | nil => simp [conventional]
  | cons u us ih =>
    have h := ih (fun v hv => bound v (List.mem_cons_of_mem _ hv))
    have s := Real.exp_le_exp.mpr
      (mul_le_mul_of_nonneg_left (bound u (by simp)) hr)
    rw [conventional]
    apply (mul_le_mul h s (exp_pos _).le (exp_pos _).le).trans
    rw [← Real.exp_add]
    apply le_of_eq
    congr 1
    simp only [List.length_cons,Nat.cast_add,Nat.cast_one]
    ring

theorem peak_gate {us : List Rate} {B C K V r : ℝ} (hr : 0 ≤ r)
    (hK : 0 ≤ K) (hC : 0 ≤ C) (budget : us.length*r ≤ B)
    (bound : ∀ u ∈ us, u.c ≤ C) (hit : K*exp (B*C) ≤ V) :
    K*conventional r us ≤ V := by
  exact (mul_le_mul_of_nonneg_left ((peak hr bound).trans
    (Real.exp_le_exp.mpr (mul_le_mul_of_nonneg_right budget hC))) hK).trans hit

def upper (s a : ℝ) (q : Rate) := min q.m (1 + s * min a q.c)

/-- Even allowing saturation at the pointwise maximum q.m in the
    denominator cannot make the mean-to-charge ratio exceed M. -/
theorem price {s a r M : ℝ} (hs : 0 ≤ s) (hr : 0 ≤ r) (hm : 1 ≤ M)
    (endpoint : 1 + s*a ≤ M*(1+r*a)) (q : Rate) :
    upper s a q ≤ M * q.upper r := by
  rcases le_total q.m (1+q.c*r) with h|h
  · unfold Rate.upper
    rw [min_eq_left h]
    exact (min_le_left _ _).trans
      (le_mul_of_one_le_left (zero_le_one.trans q.cap) hm)
  unfold Rate.upper
  rw [min_eq_right h]
  apply (min_le_right _ _).trans
  rcases le_total s (M*r) with e|e
  · have i := mul_le_mul_of_nonneg_right e q.slope
    have j := mul_le_mul_of_nonneg_left (min_le_right a q.c) hs
    linarith
  · rcases le_total q.c a with lo|hi
    · rw [min_eq_right lo]
      have i := mul_le_mul_of_nonneg_right e (sub_nonneg.mpr lo)
      linarith
    rw [min_eq_left hi]
    have i := mul_le_mul_of_nonneg_left hi (mul_nonneg (zero_le_one.trans hm) hr)
    linarith

/-- Exponential case. The lower and upper contacts express the
    first-order conditions for a maximizer x on [0,a]. -/
theorem tangent {s a r x : ℝ} (hs : 0 ≤ s) (hr : 0 ≤ r)
    (hx : 0 ≤ x) (ha : x ≤ a)
    (left : r*(1+s*x) ≤ s ∨ x = 0)
    (right : s ≤ r*(1+s*x) ∨ x = a) (q : Rate) :
    upper s a q ≤ ((1+s*x)*exp (-(r*x))) * exp (r*q.c) := by
  have contact : 1+s*min a q.c ≤ (1+s*x)*(r*q.c-r*x+1) := by
    rcases le_total q.c x with h|h
    · rw [min_eq_right (h.trans ha)]
      rcases left with l|z
      · have t := mul_le_mul_of_nonpos_right l (sub_nonpos.mpr h)
        linarith
      · have t : q.c = x := le_antisymm h (z.symm ▸ q.slope)
        rw [t]; ring_nf; exact le_rfl
    · rcases right with g|z
      · have t := mul_le_mul_of_nonneg_right g (sub_nonneg.mpr h)
        have u := mul_le_mul_of_nonneg_left (min_le_right a q.c) hs
        linarith
      · have t := mul_le_mul_of_nonneg_left (min_le_left a q.c) hs
        have u := mul_nonneg (mul_nonneg hr (show 0 ≤ 1+s*x by positivity)) (sub_nonneg.mpr h)
        rw [← z] at t ⊢
        linarith
  apply ((min_le_right _ _).trans contact).trans
  rw [mul_assoc,← Real.exp_add, neg_add_eq_sub]
  exact mul_le_mul_of_nonneg_left (Real.add_one_le_exp _) (by positivity)

/-- Honest histories. The accepted branch must meet the stated
    product test. Earlier calibration can branch at no cost. -/
inductive Tree (s a K : ℝ) (fee : Rate → ℝ) : ℕ → ℝ → ℝ → ℝ → Prop where
  | miss {t V d} : Tree s a K fee t V d 0
  | hit {t V d} (gate : K*d ≤ V) : Tree s a K fee t V d 1
  | reveal {t V d} {n : ℕ} (p v : Fin n → ℝ)
      (hp : ∀ i, 0 ≤ p i) (total : ∑ i, p i = 1)
      (children : ∀ i, Tree s a K fee t V d (v i)) :
      Tree s a K fee t V d (∑ i, p i*v i)
  | task {t V d} {n : ℕ} (q : Rate) (p f v : Fin n → ℝ)
      (hp : ∀ i, 0 ≤ p i) (total : ∑ i, p i = 1)
      (hf : ∀ i, 0 ≤ f i)
      (mean : ∑ i, p i*f i ≤ upper s a q)
      (children : ∀ i, Tree s a K fee t (V*f i) (d*fee q) (v i)) :
      Tree s a K fee (t+1) V d (∑ i, p i*v i)

/-- A power upper bound even with adaptive choices, correlated histories,
    unscored reveals and arbitrary first hits through t tasks. -/
theorem power {s a K V d v M : ℝ} {fee : Rate → ℝ} {t : ℕ}
    (h : Tree s a K fee t V d v) (hv : 0 ≤ V)
    (high : 1 ≤ M) (hpos : ∀ q, 0 < fee q)
    (one : ∀ q, upper s a q ≤ M * fee q) :
    v*K*d ≤ V*M^t := by
  have hm := zero_le_one.trans high
  induction h with
  | miss =>
    rw [zero_mul,zero_mul]
    exact mul_nonneg hv (pow_nonneg hm _)
  | hit gate =>
    rw [one_mul]
    exact gate.trans (le_mul_of_one_le_right hv (one_le_pow₀ high))
  | @reveal t V d n p v hp total _ ih =>
    rw [sum_mul,sum_mul]
    calc
      _ ≤ ∑ i, p i*(V*M^t) := by
        apply sum_le_sum
        intro i _
        simpa only [mul_assoc] using mul_le_mul_of_nonneg_left (ih i hv) (hp i)
      _ = V*M^t := by rw [← sum_mul,total,one_mul]
  | @task t V d n q p f v hp _ hf mean _ ih =>
    apply le_of_mul_le_mul_right _ (hpos q)
    rw [sum_mul, sum_mul, sum_mul]
    calc
      _ ≤ ∑ i, p i*((V*f i)*M^t) := by
        apply sum_le_sum
        intro i _
        simpa only [mul_assoc] using
          mul_le_mul_of_nonneg_left (ih i (mul_nonneg hv (hf i))) (hp i)
      _ = (V*M^t)*(∑ i, p i*f i) := by
        rw [mul_sum]
        exact sum_congr rfl (fun i _ => by ring)
      _ ≤ (V*M^t)*(M*fee q) :=
        mul_le_mul_of_nonneg_left (mean.trans (one q)) (mul_nonneg hv (pow_nonneg hm _))
      _ = _ := by rw [pow_succ]; ring

theorem exact_root {s a K v r M : ℝ} {t : ℕ}
    (h : Tree s a K (fun q => q.upper r) t 1 1 v)
    (hs : 0 ≤ s) (hr : 0 ≤ r) (high : 1 ≤ M)
    (endpoint : 1+s*a ≤ M*(1+r*a)) :
    v*K ≤ M^t := by
  have p := power h zero_le_one high
    (fun q => lt_of_lt_of_le zero_lt_one (Rate.one hr)) (price hs hr high endpoint)
  simpa using p

theorem peak_root {s a K v r x : ℝ} {t : ℕ}
    (h : Tree s a K (fun q => exp (r*q.c)) t 1 1 v)
    (hs : 0 ≤ s) (hr : 0 ≤ r) (hx : 0 ≤ x) (ha : x ≤ a)
    (left : r*(1+s*x) ≤ s ∨ x = 0)
    (right : s ≤ r*(1+s*x) ∨ x = a) :
    v*K ≤ ((1+s*x)*exp (-(r*x)))^t := by
  have m : 1 ≤ (1+s*x)*exp (-(r*x)) := by
    have bound := tangent hs hr hx ha left right ⟨0,1,le_rfl,le_rfl⟩
    simpa [upper, min_eq_right (hx.trans ha)] using bound
  simpa using power h zero_le_one m (fun _ => exp_pos _) (tangent hs hr hx ha left right)

/-- Rational certificate for the linear bound in the free-price
    construction. The price used by the numerical verifier can be
    fixed before the stream. No optimization oracle is trusted here. -/
theorem dual_ratio {c p x : ℝ} (hp : 0 < p) (hc : p ≤ c) :
    1+c*x ≤ (c/p)*exp (p*x-1+p/c) := by
  have h := hp.trans_le hc
  calc
    _ = (c/p)*(p*x-1+p/c+1) := by field_simp; ring
    _ ≤ _ := mul_le_mul_of_nonneg_left (Real.add_one_le_exp _) (by positivity)

theorem dual_zero {c p x : ℝ} (hc : c ≤ p) (hx : 0 ≤ x) :
    1+c*x ≤ exp (p*x) := by
  have step := mul_le_mul_of_nonneg_right hc hx
  linarith [Real.add_one_le_exp (p*x)]

/-- At 1614 tasks, even string scores with mean excess up to c/3
    and total allowance 480 cannot reach q under the product envelope.
    The ratio after clearing denominators is 4n/(3(n+480)). -/
theorem before_sharp :
    4000 * ((4:ℕ)*1614)^1614 < 3909 * 2^64 * (3*(1614+480))^1614 := by
  decide +kernel

theorem ratio_target {x y v K p q : ℝ} {n : ℕ}
    (hy : 0 < y) (hk : 0 < K) (hq : 0 < q)
    (bound : v*K ≤ (x/y)^n) (test : q*x^n < p*K*y^n) :
    v < p/q := by
  rw [div_pow] at bound
  have h := (le_div_iff₀ (pow_pos hy _)).mp bound
  have b := (mul_le_mul_of_nonneg_left h hq.le).trans_lt test
  apply (lt_div_iff₀ hq).mpr
  apply lt_of_mul_lt_mul_right _ (le_of_lt (mul_pos hk (pow_pos hy n)))
  convert b using 1 <;> ring

/-- This is the actual probability comparison for the finite tree,
    conditional on the stated one-step bound, price and terminal gates. -/
theorem below_at_1614 {v : ℝ}
    (h : Tree (1/3) 1 (2^64) (fun q => q.upper (480/1614)) 1614 1 1 v) :
    v < 3909/4000 := by
  have b := exact_root (M:=(4*1614)/(3*(1614+480))) h
    (by norm_num) (by norm_num) (by norm_num) (by norm_num)
  apply ratio_target (by norm_num) (by positivity) (by norm_num) b
  exact_mod_cast before_sharp

/-- Probability of missing all seven favorable inputs is
    (1/2)^5 (3/4)^2. The stated miss bound on one whole task
    is a hypothesis checked in the external numerical calculation. -/
theorem branch_mass {miss : ℝ} (h : miss ≤ 569/10^12) :
    3909/4000 < 1 - (1/2:ℝ)^5 * (3/4)^2 - 1615*miss := by
  linarith


/-- A known local fraction and a local three-edge completion of the
    remainder reduce the maximum honest mean. -/
theorem residual_price {w c h x y g : ℝ}
    (lo : 0 ≤ w) (hi : w ≤ 1) (localMean : h ≤ 1)
    (top : x ≤ 1) (floor : 1-c ≤ y)
    (mix : g ≤ w*h + (1-w)*(4/3*x - 1/3*y)) :
    g ≤ 1 + ((1-w)/3)*c := by
  have one := mul_le_mul_of_nonneg_left localMean lo
  have z : 4/3*x - 1/3*y ≤ 1 + c/3 := by linarith
  have rest := mul_le_mul_of_nonneg_left z (sub_nonneg.mpr hi)
  linarith

/-- The centered functional is nonpositive locally and at most one
    on every outcome. This bounds every local fraction. -/
theorem local_fraction {w a h z : ℝ}
    (lo : 0 ≤ w) (hi : w ≤ 1) (lh : h ≤ 0) (lz : z ≤ 1)
    (value : 1-a = w*h + (1-w)*z) : w ≤ a := by
  linarith [mul_le_mul_of_nonneg_left lh lo,
    mul_le_mul_of_nonneg_left lz (sub_nonneg.mpr hi)]

/-- Weak duality with the bounded centered functional. -/
theorem signed_witness {r a h z : ℝ}
    (hr : 0 ≤ r) (lh : h ≤ 0) (lz : -3 ≤ z)
    (value : 1-a = (1+r)*h-r*z) : (1-a)/3 ≤ r := by
  linarith [mul_le_mul_of_nonneg_left lh (show 0 ≤ 1+r by linarith),
    mul_le_mul_of_nonneg_left lz hr]

/-- Mixture of two local tuples with three and one members of the first
    size, respectively. The masses are per occurrence. -/
theorem parity_split {a b : ℝ} (h : b ≤ 3*a) (k : a ≤ 3*b) :
    ∃ x y : ℝ, 0 ≤ x ∧ 0 ≤ y ∧ 3*x+y=a ∧ x+3*y=b := by
  exact ⟨(3*a-b)/8, (3*b-a)/8, by linarith, by linarith, by ring, by ring⟩

theorem parity_room {a b : ℝ} (h : 1/4 ≤ a) (k : 1/4 ≤ b)
    (s : a+b ≤ 1) : b ≤ 3*a ∧ a ≤ 3*b := by
  constructor <;> linarith

/-- Supply at the adverse boundary for the three binomial tail bounds. -/
theorem tail_room :
    2*(93/100:ℝ)^40 <
      1-(993/1000:ℝ)^40-5*(3/2:ℝ)*(87/100:ℝ)^40 ∧
    1/4 < (1/2:ℝ)-1/2^81-4*(3/2:ℝ)*(87/100:ℝ)^40-2*(93/100:ℝ)^40 := by
  norm_num

/-- Price from the explicit seven-row signed extraction at width 236. -/
theorem slope236 : (1-(37684/10^9:ℝ))/3 = 83330193/250000000 := by
  norm_num

theorem obstruction236 :
    4000 * ((333330193:ℕ)*1615)^1615 <
       3909 * 2^64 * (250000000*(1615+480))^1615 := by
  decide +kernel

theorem below_at_1615 {v : ℝ}
    (h : Tree (83330193/250000000) 1 (2^64)
      (fun q => q.upper (480/1615)) 1615 1 1 v) : v < 3909/4000 := by
  have b := exact_root (M:=(333330193*1615)/(250000000*(1615+480))) h
    (by norm_num) (by norm_num) (by norm_num) (by norm_num)
  apply ratio_target (by norm_num) (by positivity) (by norm_num) b
  exact_mod_cast obstruction236

/-- A first-order lower bound suffices even after flooring the two
    one-task success probabilities to trillionths. -/
theorem all_good {p : ℝ} (h : 0 ≤ p) (n : ℕ) :
    1 - (n:ℝ)*(1-p) ≤ p^n := by
  induction n with
  | zero => simp
  | succ n ih =>
    rw [pow_succ, Nat.cast_succ]
    have a := mul_le_mul_of_nonneg_right ih h
    have b := mul_nonneg (Nat.cast_nonneg (α:=ℝ) n) (sq_nonneg (1-p))
    linarith

theorem recovery_chance : 1 - (1/2:ℝ)*(3/4)^2 = 23/32 := by
  norm_num

theorem recovered_mass {p u : ℝ} (hp : 999979008535/10^12 ≤ p)
    (hu : 10645858/10^12 ≤ u) :
    3909/4000 < p^1616 + 1613*u*p^1615*(23/32) := by
  have h : 0 ≤ p := by linarith
  have p1 := all_good h 1615
  have p2 := all_good h 1616
  norm_num only [Nat.cast_ofNat] at p1 p2
  have q : (966/1000:ℝ) ≤ p^1615 := by linarith
  have e := mul_le_mul hu q (by norm_num) (show 0 ≤ u by linarith)
  linarith

theorem compact_mass {miss : ℝ} (h : miss ≤ 7127815/10^12) :
    3909/4000 < 1 - (7/8:ℝ)^34 - 1615*miss := by
  linarith

/-- The bias from clipping a four-edge score at either endpoint is
    determined by this exact pointwise identity. -/
theorem local_weight {j a d : ℝ} :
    1 - clip (1 - 4*(j-a)/d) = min 4 (max 0 (4*(j-a)/d)) := by
  set x := 4*(j-a)/d
  unfold clip
  rcases le_total x 0 with h|h
  · rw [max_eq_left h, min_eq_right (by norm_num : (0:ℝ) ≤ 4),
        min_eq_left (by linarith : 1 ≤ 1-x), max_eq_right (by norm_num : (-3:ℝ) ≤ 1)]
    norm_num
  rw [max_eq_right h, min_eq_right (by linarith : 1-x ≤ 1)]
  rcases le_total x 4 with u|u
  · rw [min_eq_right u, max_eq_right (by linarith : -3 ≤ 1-x)]
    ring
  rw [min_eq_left u, max_eq_left (by linarith : 1-x ≤ -3)]
  norm_num

end TaskPower
