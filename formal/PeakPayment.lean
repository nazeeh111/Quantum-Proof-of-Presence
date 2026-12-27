module

public import BellStop

/-!
A pathwise suffix bound for the honest-power comparison.
The slope is half-charged in the variable t = 1 + c/2, clipped at 4/3.
The wealth w already includes the false-acceptance target.
The auxiliary mass may be a subprobability and the peak may grow after
any observed history. This is separate from the security proof.
-/

@[expose] public section
noncomputable section
namespace PeakPayment
open Finset Real

def rate (k t : ℝ) := 1 + k * (t-1)
def price (k T S : ℝ) := max 1 (rate k T / S)

theorem on_win {x y c : ℝ} (hy : 0 ≤ y)
    (high : (3*x+y)/4 ≤ 1) (low : 1-c ≤ (x+3*y)/4) :
    x ≤ min (1+c/2) (4/3) :=
  le_min (by linarith) (by linarith)

theorem interpolated {x y p t : ℝ} (lo : 3/4 ≤ p) (hi : p ≤ 1)
    (upper : (3*x+y)/4 ≤ 1) (cap : x ≤ t) :
    p*x + (1-p)*y ≤ rate (4*p-3) t := by
  unfold rate
  linarith [mul_le_mul_of_nonneg_left cap (show 0 ≤ 4*p-3 by linarith),
    mul_le_mul_of_nonneg_left upper (show 0 ≤ 4-4*p by linarith)]

theorem rate_one {k t : ℝ} (hk : 0 ≤ k) (ht : 1 ≤ t) : 1 ≤ rate k t :=
  le_add_of_nonneg_right (mul_nonneg hk (sub_nonneg.mpr ht))

theorem price_one (k T S : ℝ) : 1 ≤ price k T S := le_max_left _ _

theorem step_price {k T S u : ℝ} (hk : 0 ≤ k) (ht : 1 ≤ T) (hs : 0 < S)
    (hu : T ≤ u) :
    rate k u / S ≤ price k T S * exp (k*(u-T)) := by
  have hm := rate_one hk ht
  have hex : 1 ≤ exp (k*(u-T)) :=
    one_le_exp_iff.mpr (mul_nonneg hk (sub_nonneg.mpr hu))
  have q : rate k u ≤ rate k T * exp (k*(u-T)) := by
    calc
      rate k u = rate k T + k*(u-T) := by unfold rate; ring
      _ ≤ rate k T + (exp (k*(u-T))-1) := by linarith [add_one_le_exp (k*(u-T))]
      _ ≤ _ := by linarith [mul_nonneg (sub_nonneg.mpr hm) (sub_nonneg.mpr hex)]
  refine le_trans (div_le_div_of_nonneg_right q hs.le) ?_
  rw [mul_div_right_comm]
  exact mul_le_mul_of_nonneg_right (le_max_right _ _) (exp_pos _).le

theorem mixture {k T S u x y a : ℝ} (hk : 0 ≤ k) (ht : 1 ≤ T) (hs : 0 < S)
    (hu : T ≤ u) (hx : x ≤ 1) (hy : y ≤ rate k u)
    (left : 0 ≤ a) (right : a ≤ 1) :
    a*x + (1-a)*(y/S) ≤ price k T S * exp (k*(u-T)) := by
  let bound := price k T S * exp (k*(u-T))
  have b : 1 ≤ bound := one_le_mul_of_one_le_of_one_le (price_one k T S)
    (one_le_exp_iff.mpr (mul_nonneg hk (sub_nonneg.mpr hu)))
  have c : y/S ≤ bound :=
    le_trans (div_le_div_of_nonneg_right hy hs.le) (step_price hk ht hs hu)
  linarith [mul_le_mul_of_nonneg_left (hx.trans b) left,
    mul_le_mul_of_nonneg_left c (sub_nonneg.mpr right)]

structure Branch (n : ℕ) where
  mass : Fin n → ℝ
  factor : Fin n → ℝ
  mass_ok : ∀ i, 0 ≤ mass i
  factor_ok : ∀ i, 0 ≤ factor i

inductive Tail (k T A : ℝ) : ℕ → ℝ → ℝ → ℝ → Prop where
  | reject (d : ℕ) (t w : ℝ) : Tail k T A d t w 0
  | accept {t w : ℝ} (cross : 1 ≤ w * exp (-960*(t-1))) :
      Tail k T A 0 t w 1
  | step {n d : ℕ} {t u w : ℝ} (a : Branch n) (v : Fin n → ℝ)
      (ordered : t ≤ u)
      (cost : (∑ i, a.mass i * a.factor i) ≤ A * exp (k*(u-T)))
      (children : ∀ i, Tail k T A d u (w * a.factor i) (v i)) :
      Tail k T A (d+1) t w (∑ i, a.mass i * v i)

def potential (k T A : ℝ) (d : ℕ) (t w : ℝ) :=
  w * A^d * exp (-960*(t-1)+(d:ℝ)*k*(t-T))

theorem bound {k T A t w z : ℝ} {d : ℕ} (hk : 0 ≤ k) (hA : 0 ≤ A)
    (tree : Tail k T A d t w z) (hw : 0 ≤ w) (hd : (d:ℝ)*k ≤ 960) :
    z ≤ potential k T A d t w := by
  induction tree with
  | reject d t w => unfold potential; positivity
  | accept cross => simpa [potential] using cross
  | @step n d t u w a v ordered cost children ih =>
    push_cast at hd
    have small : (d:ℝ)*k ≤ 960 := by linarith
    have tracking : -960*(u-1)+((d:ℝ)+1)*k*(u-T) ≤
        -960*(t-1)+((d:ℝ)+1)*k*(t-T) := by
      linarith [mul_nonneg (sub_nonneg.mpr hd) (sub_nonneg.mpr ordered)]
    let b := -960*(u-1)+(d:ℝ)*k*(u-T)
    calc
      (∑ i, a.mass i * v i) ≤ ∑ i, a.mass i * potential k T A d u (w * a.factor i) :=
        sum_le_sum fun i _ => mul_le_mul_of_nonneg_left
          (ih i (mul_nonneg hw (a.factor_ok i)) small) (a.mass_ok i)
      _ = (∑ i, a.mass i * a.factor i) * (w * A^d * exp b) := by
        rw [sum_mul]
        apply sum_congr rfl
        intro i _
        dsimp [potential, b]
        ring
      _ ≤ A * exp (k*(u-T)) * (w * A^d * exp b) :=
        mul_le_mul_of_nonneg_right cost (by positivity)
      _ = w * A^(d+1) * exp (-960*(u-1)+((d:ℝ)+1)*k*(u-T)) := by
        rw [show -960*(u-1)+((d:ℝ)+1)*k*(u-T) = k*(u-T)+b by dsimp [b]; ring,
          exp_add (k*(u-T)) b, pow_succ]
        ring
      _ ≤ potential k T A (d+1) t w := by
        unfold potential
        push_cast
        exact mul_le_mul_of_nonneg_left (exp_le_exp.mpr tracking) (by positivity)

theorem suffix {k T A w z : ℝ} {d : ℕ} (hk : 0 ≤ k) (hA : 0 ≤ A)
    (tree : Tail k T A d T w z) (hw : 0 ≤ w) (hd : (d:ℝ)*k ≤ 960) :
    z ≤ w * A^d * exp (-960*(T-1)) := by
  simpa [potential] using bound hk hA tree hw hd

/-- The cost comparison between adjacent peaks uses only 1+x ≤ exp x. -/
theorem power_move {x y : ℝ} (m : ℕ) (hx : 0 ≤ x) (hy : 0 < y) :
    x^m ≤ y^m * exp ((m:ℝ)*(x/y-1)) := by
  have h : x/y ≤ exp (x/y-1) := by linarith [add_one_le_exp (x/y-1)]
  have a := pow_le_pow_left₀ (div_nonneg hx hy.le) h m
  rw [div_pow, ← Real.exp_nat_mul, div_le_iff₀ (pow_pos hy m), mul_comm] at a
  exact a

def debit (x u : ℝ) (m d : ℕ) := x^m*u^d*exp (-960*(x-1))

theorem move {x y u v : ℝ} {m d : ℕ} (hx : 0 ≤ x) (hy : 0 < y)
    (hu : 0 ≤ u) (hv : 0 < v)
    (budget : (m:ℝ)*(x/y-1) + (d:ℝ)*(u/v-1) ≤ 960*(x-y)) :
    debit x u m d ≤ debit y v m d := by
  unfold debit
  calc
    _ ≤ (y^m * exp ((m:ℝ)*(x/y-1))) *
        (v^d * exp ((d:ℝ)*(u/v-1))) * exp (-960*(x-1)) :=
      mul_le_mul_of_nonneg_right (mul_le_mul (power_move m hx hy)
        (power_move d hu hv) (by positivity) (by positivity)) (exp_pos _).le
    _ = y^m*v^d*exp ((m:ℝ)*(x/y-1)+(d:ℝ)*(u/v-1) + -960*(x-1)) := by
      rw [exp_add, exp_add]
      ring
    _ ≤ _ := mul_le_mul_of_nonneg_left (exp_le_exp.mpr (by linarith)) (by positivity)

theorem interval {k l r t S : ℝ} {m d : ℕ} (hk : 0 ≤ k) (hl : 1 ≤ l)
    (h1 : l ≤ t) (h2 : t ≤ r) (hs : 0 < S)
    (base : (m:ℝ)/l ≤ 960)
    (high : 960 ≤ (m:ℝ)/r + (d:ℝ)*k/rate k r)
    (span : (d:ℝ)*(rate k r/S-1) ≤ (960-(m:ℝ)/l)*(r-l)) :
    debit t (price k t S) m d ≤ debit l 1 m d := by
  have lp : 0 < l := by linarith
  have tp : 0 < t := by linarith
  have rp : 0 < r := by linarith
  have mp : 0 < rate k r := by linarith [rate_one hk (show 1 ≤ r by linarith)]
  have mt : 0 < rate k t := by linarith [rate_one hk (hl.trans h1)]
  have sub (a b : ℝ) (hb : 0 < b) : a/b-1 = (a-b)/b := by
    field_simp
  unfold price
  rcases le_total (rate k t/S) 1 with h|h
  · rw [max_eq_left h]
    apply move tp.le lp zero_le_one zero_lt_one
    rw [sub t l lp, div_one]
    simp only [div_eq_mul_inv] at base ⊢
    linarith [mul_le_mul_of_nonneg_right base (sub_nonneg.mpr h1)]
  rw [max_eq_right h]
  apply le_trans (b:=debit r (rate k r/S) m d)
  · apply move tp.le rp (div_pos mt hs).le (div_pos mp hs)
    rw [sub t r rp, show rate k t / S / (rate k r / S) = rate k t/rate k r by
      field_simp, sub _ _ mp,
      show rate k t - rate k r = k*(t-r) by unfold rate; ring]
    simp only [div_eq_mul_inv] at high ⊢
    linarith [mul_le_mul_of_nonpos_right high (sub_nonpos.mpr h2)]
  · apply move rp.le lp (div_pos mp hs).le zero_lt_one
    rw [div_one,sub r l lp]
    simp only [div_eq_mul_inv] at span ⊢
    linarith

theorem payment {k l r t S w z : ℝ} {m d : ℕ}
    (hk : 0 ≤ k) (hl : 1 ≤ l)
    (h1 : l ≤ t) (h2 : t ≤ r) (hs : 0 < S)
    (base : (m:ℝ)/l ≤ 960)
    (high : 960 ≤ (m:ℝ)/r + (d:ℝ)*k/rate k r)
    (span : (d:ℝ)*(rate k r/S-1) ≤ (960-(m:ℝ)/l)*(r-l))
    (tree : Tail k t (price k t S) d t w z)
    (hw : 0 ≤ w) (hd : (d:ℝ)*k ≤ 960) :
    t^m*z ≤ w * (l^m*exp (-960*(l-1))) := by
  have ht : 0 ≤ t := by linarith
  have a := suffix hk (zero_le_one.trans (price_one _ _ _)) tree hw hd
  have b := interval hk hl h1 h2 hs base high span
  calc
    _ ≤ t^m * (w * price k t S ^ d * exp (-960*(t-1))) :=
      mul_le_mul_of_nonneg_left a (pow_nonneg ht m)
    _ = w * debit t (price k t S) m d := by unfold debit; ring
    _ ≤ w * debit l 1 m d := mul_le_mul_of_nonneg_left b hw
    _ = _ := by simp [debit]

/-- Exact constants of the interval calculation. -/
def p : ℝ := 7872640474760583457 / 9223372036854775808
def kappa : ℝ := 4*p-3

theorem constants :
    0 ≤ kappa ∧ (2316:ℝ)*kappa ≤ 960 ∧
    960 ≤ 605/(4/3) + 2316*kappa/rate kappa (4/3) ∧
    1/2 < p ∧ 8*(p-1/2)^2 < 1 ∧ 1 < 8*(p+1/2^64-1/2)^2 := by
  norm_num [kappa,p,rate]

theorem instance_payment {l r t S w z : ℝ}
    (hl : 1 ≤ l) (h1 : l ≤ t) (h2 : t ≤ r) (hr : r ≤ 4/3) (hs : 0 < S)
    (span : 2316*(rate kappa r/S-1) ≤ (960-605/l)*(r-l))
    (tree : Tail kappa t (price kappa t S) 2316 t w z) (hw : 0 ≤ w) :
    t^605*z ≤ w * (l^605*exp (-960*(l-1))) := by
  have hk := constants.1
  have h0 : 1 ≤ r := hl.trans (h1.trans h2)
  have pos : 0 < r := by linarith
  have mpos : 0 < rate kappa r := by linarith [rate_one hk h0]
  have mono : rate kappa r ≤ rate kappa (4/3) := by
    dsimp [rate]
    exact add_le_add le_rfl (mul_le_mul_of_nonneg_left (by linarith) hk)
  apply payment hk hl h1 h2 hs _ _ _ tree hw
  · norm_num
    exact constants.2.1
  · push_cast
    apply (div_le_iff₀ (show 0 < l by linarith)).mpr
    linarith
  · push_cast
    exact le_trans constants.2.2.1 (add_le_add
      (div_le_div_of_nonneg_left (by norm_num) pos hr)
      (div_le_div_of_nonneg_left (by positivity) mpos mono))
  · push_cast
    exact span

/-- An overlap bound with a comparison measure of arbitrary total mass. -/
theorem overlap {n : ℕ} (a b : Fin n → ℝ) (hit : Fin n → Bool)
    (total : ∑ i, a i = 1) :
    (∑ i, if hit i then a i else 0) ≤
      1 - (∑ i, min (a i) (b i)) + ∑ i, if hit i then b i else 0 := by
  rw [← total, ← sum_sub_distrib, ← sum_add_distrib]
  apply sum_le_sum
  intro i _
  cases hit i <;> simp only [Bool.false_eq_true, ↓reduceIte] <;>
    linarith [min_le_left (a i) (b i), min_le_right (a i) (b i)]

/-- Application at the reported lower bound on the common mass.
    The bound on the numerical sum itself is a separate obligation. -/
theorem exclusion {s v : ℝ} (envelope : s ≤ 1 + 31/5000 - v + 5406/2^64)
    (mass : 28974425229/10^12 ≤ v) : s < 3909/4000 := by
  linarith

end PeakPayment
