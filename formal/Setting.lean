module

public import BellStop
public import LogTicks
public import Mathlib.Algebra.BigOperators.Field
public import Mathlib.Tactic.FieldSimp

/-!
Finite end-of-prefix bet. The choice of the winning set and its size
is made at the preceding node. All last-step outcomes, including hidden
information needed by a later continuation, can still be distinct.
-/

@[expose] public section
noncomputable section
namespace Setting

open Finset Real BellStop

variable {n m : ℕ}

/-- Equal bonus on a finite set, with the same reserve everywhere. -/
def pay (s : Finset (Fin m)) (r b : ℝ) (i : Fin m) : ℝ :=
  r + if i ∈ s then b else 0

theorem total (s : Finset (Fin m)) (r b : ℝ) :
    ∑ i, pay s r b i = m * r + (s.card : ℝ) * b := by
  unfold pay
  rw [sum_add_distrib, ← sum_filter]
  simp

/-- If a proposed stake costs at most one on average, then each set of
successful ranks must be affordable even after reserving the losing floor. -/
theorem budget (s : Finset (Fin m)) (w : Fin m → ℝ) (r t : ℝ)
    (fair : ∑ i, w i ≤ m) (floor : ∀ i, r ≤ w i) (hits : ∀ i ∈ s, t ≤ w i) :
    (m : ℝ) * r + s.card * (t - r) ≤ m := by
  rw [← total s r (t-r)]
  apply le_trans _ fair
  apply sum_le_sum
  intro i _
  by_cases h : i ∈ s
  · simpa [pay, h] using hits i h
  · simpa [pay, h] using floor i

theorem upper (s : Finset (Fin m)) (w : Fin m → ℝ) (r t : ℝ)
    (fair : ∑ i, w i ≤ m) (floor : ∀ i, r ≤ w i) (hits : ∀ i ∈ s, t ≤ w i)
    (h : 0 < (s.card : ℝ)) :
    t ≤ r + (1 - r) * m / s.card := by
  apply sub_le_iff_le_add'.mp
  rw [le_div_iff₀ h]
  linarith [budget s w r t fair floor hits]

theorem equal_price {r m j : ℝ} (hj : 0 < j) :
    m*r + j*((1-r)*m/j) = m := by
  field_simp
  ring

theorem price64 {j : ℝ} (hj : 0 < j) :
    1/8 + (1-1/8)*64/j = (j+448)/(8*j) := by
  field_simp
  ring

/-- Uniform rank conditional on this history. Only its observed
winning mass is needed, so the outcomes need not be equiprobable. -/
structure Bet (n : ℕ) where
  prob : Fin n → ℝ
  win : Finset (Fin n)
  r : ℝ
  b : ℝ
  m : ℝ
  j : ℝ
  prob_nonneg : ∀ i, 0 ≤ prob i
  normalized : ∑ i, prob i = 1
  width : 0 < m
  win_mass : (∑ i ∈ win, prob i) * m = j
  price : m*r+j*b=m

theorem mean (a : Bet n) :
    ∑ i, a.prob i * pay a.win a.r a.b i = 1 := by
  have H : (∑ i, a.prob i * (if i ∈ a.win then a.b else 0)) =
      (∑ i ∈ a.win, a.prob i) * a.b := by
    simp only [mul_ite, mul_zero]
    rw [← sum_filter, sum_mul]
    simp
  simp only [pay, mul_add, sum_add_distrib, H]
  rw [← sum_mul, a.normalized, one_mul]
  apply mul_right_cancel₀ (ne_of_gt a.width)
  calc
    _ = a.m*a.r + ((∑ i ∈ a.win, a.prob i)*a.m)*a.b := by ring
    _ = _ := by rw [a.win_mass, a.price, one_mul]

/-- The final setting bet is a single zero-sensitivity step. The resource
input is arbitrary and nonnegative. The nonnegative continuation may
depend on the entire outcome, not just whether this step won. -/
def slot (a : Bet n) (z : Fin n → ℝ) (r : ℝ) (hr : 0 ≤ r)
    (hz : ∀ i, exp (z i) ≤ pay a.win a.r a.b i) : Slot n where
  prob := a.prob
  pos := a.prob
  neg := a.prob
  factor := pay a.win a.r a.b
  increment := z
  slope := 0
  resource := r
  prob_nonneg := a.prob_nonneg
  total := a.normalized
  pos_nonneg := a.prob_nonneg
  pos_total := a.normalized
  neg_nonneg := a.prob_nonneg
  neg_total := a.normalized
  slope_nonneg := le_rfl
  resource_nonneg := hr
  signed := by intro i; ring
  upper := (mean a).le
  lower := by rw [sub_zero, mean]
  rounded := hz

theorem compensated (a : Bet n) (z : Fin n → ℝ) (r : ℝ) (hr : 0 ≤ r)
    (hz : ∀ i, exp (z i) ≤ pay a.win a.r a.b i) :
    ∑ i, a.prob i * exp (z i) ≤ 1 := by
  simpa [slot] using slot_step (slot a z r hr hz)

theorem carry (a : Bet n) (z : Fin n → ℝ) (r : ℝ) (hr : 0 ≤ r)
    (hz : ∀ i, exp (z i) ≤ pay a.win a.r a.b i) (s : State) (hs : s.ok) (i : Fin n) :
    s.advance (slot a z r hr hz) i = ⟨s.score+z i,s.spent+r,s.peak,s.charge⟩ := by
  simp [State.advance, slot, max_eq_left hs.2.1]

theorem uniform64 (p : Fin n → ℝ) (norm : ∑ i, p i = 1) (s : Finset (Fin n))
    (j : ℕ) (mass : (∑ i ∈ s, p i) * 64 = (j : ℝ)) :
    ∑ i, p i * (if j = 0 then (1 : ℝ) else pay s (1/8) (56/(j : ℝ)) i) = 1 := by
  by_cases h : j = 0
  · simp [h, norm]
  have hj : 0 < (j : ℝ) := by exact_mod_cast Nat.pos_of_ne_zero h
  have H : (∑ i, p i * (if i ∈ s then 56 / (j : ℝ) else 0)) =
      (∑ i ∈ s, p i) * (56 / (j : ℝ)) := by
    simp only [mul_ite, mul_zero]
    rw [← sum_filter, sum_mul]
    simp
  simp only [ite_eq_right h, pay, mul_add, sum_add_distrib, H]
  rw [← sum_mul, norm, one_mul]
  field_simp
  linarith

/-- Rounding the two parts of the logarithm separately cannot add capital. -/
theorem dyadic_win {u : ℝ} (hu : 0 < u) (k i j : ℕ) :
    exp (((k : ℝ) * lowerTick 2 i + lowerTick u j) / scale) ≤ (2:ℝ)^k*u := by
  rw [add_div, mul_div_assoc, exp_add, exp_nat_mul]
  exact mul_le_mul (pow_le_pow_left₀ (exp_pos _).le (rounded_factor (by norm_num) i) k)
    (rounded_factor hu j) (exp_pos _).le (by positivity)

/-- Losing ticks are the negatives of the upper bounds. -/
theorem dyadic_loss (k i : ℕ) :
    exp (-((k : ℝ) * upperTick 2 i) / scale) ≤ ((2:ℝ)^k)⁻¹ := by
  rw [neg_div, mul_div_assoc, exp_neg, exp_nat_mul]
  have h : (2:ℝ) ≤ exp ((upperTick 2 i : ℝ) / scale) := by
    exact (Real.log_le_iff_le_exp (by norm_num)).mp
      (tick_bounds (q := (2:ℝ)) (by norm_num) i).2
  simpa only [one_div] using
    one_div_le_one_div_of_le (by positivity) (pow_le_pow_left₀ (by norm_num) h k)

/-- A finite joint outcome may include every setting, response and intervening
history. The mass of each next base-four digit is a quarter of its prefix
mass. These are assumptions about the physical source, also after past reveals. -/
structure DigitLaw (n : ℕ) where
  p : Fin n → ℝ
  rank : Fin n → Fin 64
  nonneg : ∀ i, 0 ≤ p i
  norm : ∑ i, p i = 1
  first : ∀ k : Fin 64,
    4 * (∑ i ∈ univ.filter (fun i => (rank i).val / 16 = k.val / 16), p i) = 1
  second : ∀ k : Fin 64,
    4 * (∑ i ∈ univ.filter (fun i => (rank i).val / 4 = k.val / 4), p i) =
      ∑ i ∈ univ.filter (fun i => (rank i).val / 16 = k.val / 16), p i
  third : ∀ k : Fin 64,
    4 * (∑ i ∈ univ.filter (fun i => (rank i).val = k.val), p i) =
      ∑ i ∈ univ.filter (fun i => (rank i).val / 4 = k.val / 4), p i

def ranks (a : DigitLaw n) (j : ℕ) : Finset (Fin n) :=
  univ.filter fun i => (a.rank i).val < j

theorem winning_mass (a : DigitLaw n) (j : ℕ) (hj : j ≤ 64) :
    (∑ i ∈ ranks a j, a.p i) * 64 = (j : ℝ) := by
  induction j with
  | zero => simp [ranks]
  | succ j ih =>
    let k : Fin 64 := ⟨j, hj⟩
    let extra := univ.filter fun i => (a.rank i).val = j
    have h : (∑ i ∈ extra, a.p i) * 64 = 1 := by
      dsimp [extra]
      linarith [a.first k, a.second k, a.third k]
    have dis : Disjoint (ranks a j) extra := by
      rw [disjoint_left]
      intro i hi he
      exact (Nat.ne_of_lt (mem_filter.mp hi).2) (mem_filter.mp he).2
    have split : ranks a (j+1) = ranks a j ∪ extra := by
      ext i
      simp [ranks, extra, le_iff_lt_or_eq]
    rw [split, sum_union dis, add_mul, ih (Nat.le_of_succ_le hj), h, Nat.cast_succ]

def stake (a : DigitLaw n) (j : ℕ) (hj : j ≤ 64) : Bet n where
  prob := a.p
  win := ranks a j
  r := if j = 0 then 1 else 1/8
  b := 56 / (j : ℝ)
  m := 64
  j := j
  prob_nonneg := a.nonneg
  normalized := a.norm
  width := by norm_num
  win_mass := winning_mass a j hj
  price := by
    by_cases h : j = 0
    · simp [h]
    have hj' : 0 < (j : ℝ) := by exact_mod_cast Nat.pos_of_ne_zero h
    rw [ite_eq_right h]
    field_simp
    ring

/-- The log is rounded once on the realized rank, with no interim look. -/
def increment (a : DigitLaw n) (j k b d : ℕ) (u : ℝ) (i : Fin n) : ℝ :=
  if j = 0 then 0
  else if (a.rank i).val < j then
    ((k : ℝ) * lowerTick 2 b + lowerTick u d) / scale
  else -((3 : ℝ) * upperTick 2 b) / scale

theorem rounded_rank (a : DigitLaw n) (j k b d : ℕ) (hj : j ≤ 64)
    {u : ℝ} (hu : 0 < u) (price : 0 < j → (2:ℝ)^k * u = 1/8 + 56/(j:ℝ)) (i : Fin n) :
    let x := stake a j hj
    exp (increment a j k b d u i) ≤ pay x.win x.r x.b i := by
  by_cases zero : j = 0
  · simp [pay, stake, increment, zero]
  by_cases hit : (a.rank i).val < j
  · have h := dyadic_win hu k b d
    rw [price (Nat.pos_of_ne_zero zero)] at h
    simpa [increment, pay, stake, ranks, zero, hit] using h
  · have h := dyadic_loss 3 b
    norm_num at h
    simpa [increment, pay, stake, ranks, zero, hit, one_div] using h

end Setting
