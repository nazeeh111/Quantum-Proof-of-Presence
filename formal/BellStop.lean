module

public import Mathlib.Analysis.Complex.Exponential
public import Mathlib.Tactic.Linarith
public import Mathlib.Tactic.Positivity
public import Mathlib.Tactic.Ring

/-! A finite, history-dependent experiment. All logarithms are natural.
No assumption of independent rounds or nonadaptive choice of menu is made. -/

@[expose] public section

noncomputable section
namespace BellStop

open Finset Real

/-- A law for the next observed symbol, conditional on this particular history.
    The two calibrated components model the separable terms of the signed
    decomposition. The effective log increment can be rounded downward. -/
structure Slot (n : ℕ) where
  prob : Fin n → ℝ
  pos : Fin n → ℝ
  neg : Fin n → ℝ
  factor : Fin n → ℝ
  increment : Fin n → ℝ
  slope : ℝ
  resource : ℝ
  prob_nonneg : ∀ i, 0 ≤ prob i
  total : ∑ i, prob i = 1
  pos_nonneg : ∀ i, 0 ≤ pos i
  pos_total : ∑ i, pos i = 1
  neg_nonneg : ∀ i, 0 ≤ neg i
  neg_total : ∑ i, neg i = 1
  slope_nonneg : 0 ≤ slope
  resource_nonneg : 0 ≤ resource
  signed : ∀ i, prob i = (1 + resource) * pos i - resource * neg i
  upper : ∑ i, pos i * factor i ≤ 1
  lower : 1 - slope ≤ ∑ i, neg i * factor i
  rounded : ∀ i, exp (increment i) ≤ factor i

theorem slot_step {n : ℕ} (a : Slot n) :
    ∑ i, a.prob i * exp (a.increment i) ≤ exp (a.slope * a.resource) := by
  have hp : 0 ≤ 1 + a.resource := by linarith [a.resource_nonneg]
  calc
    _ ≤ ∑ i, a.prob i * a.factor i := by
      exact sum_le_sum fun i _ => mul_le_mul_of_nonneg_left (a.rounded i) (a.prob_nonneg i)
    _ = (1 + a.resource) * (∑ i, a.pos i * a.factor i) -
        a.resource * (∑ i, a.neg i * a.factor i) := by
      rw [mul_sum, mul_sum, ← sum_sub_distrib]
      apply sum_congr rfl
      intro i _
      rw [a.signed i]
      ring
    _ ≤ (1 + a.resource) * 1 - a.resource * (1 - a.slope) :=
      sub_le_sub (mul_le_mul_of_nonneg_left a.upper hp)
        (mul_le_mul_of_nonneg_left a.lower a.resource_nonneg)
    _ = a.slope * a.resource + 1 := by ring
    _ ≤ _ := Real.add_one_le_exp _

structure State where
  score : ℝ
  spent : ℝ
  peak : ℝ
  charge : ℝ

def initial : State := ⟨0, 0, 0, 0⟩

def State.ok (s : State) : Prop :=
  0 ≤ s.spent ∧ 0 ≤ s.peak ∧ s.charge ≤ s.peak * s.spent

def State.advance (s : State) {n : ℕ} (a : Slot n) (i : Fin n) : State :=
  ⟨s.score + a.increment i, s.spent + a.resource, max s.peak a.slope,
    s.charge + a.slope * a.resource⟩

def State.wealth (s : State) := exp (s.score - s.charge)

/-- The pathwise debit covers front-loaded spending, including when
    a later slot uses a smaller slope than its predecessors. -/
theorem preserve {s : State} (h : s.ok) {n : ℕ} (a : Slot n) (i : Fin n) :
    (s.advance a i).ok := by
  rcases h with ⟨hs, hc, hpaid⟩
  refine ⟨add_nonneg hs a.resource_nonneg, hc.trans (le_max_left _ _), ?_⟩
  change s.charge + a.slope * a.resource ≤ max s.peak a.slope * (s.spent + a.resource)
  rw [mul_add]
  exact add_le_add (hpaid.trans (mul_le_mul_of_nonneg_right (le_max_left _ _) hs))
    (mul_le_mul_of_nonneg_right (le_max_right _ _) a.resource_nonneg)

theorem one_step (s : State) {n : ℕ} (a : Slot n) :
    ∑ i, a.prob i * (s.advance a i).wealth ≤ s.wealth := by
  let base := s.score - s.charge - a.slope * a.resource
  calc
    _ = exp base * (∑ i, a.prob i * exp (a.increment i)) := by
      rw [mul_sum]
      apply sum_congr rfl
      intro i _
      have h : (s.advance a i).score - (s.advance a i).charge = base + a.increment i := by
        dsimp [State.advance, base]
        ring
      rw [State.wealth, h, Real.exp_add]
      ring
    _ ≤ exp base * exp (a.slope * a.resource) :=
      mul_le_mul_of_nonneg_left (slot_step a) (exp_pos _).le
    _ = s.wealth := by
      rw [← Real.exp_add]
      simp [base, State.wealth]

/-- Inductive semantics of a finite audit. The last argument is the probability
    of a crossing jointly with the budget event, not a conditional probability.
    An abort or an uncounted path contributes zero. Reveals allow arbitrary
    pretrial randomization or calibration without earning evidence. -/
inductive Tree (B t : ℝ) : State → ℝ → Prop where
  | miss (s) : Tree B t s 0
  | hit (s : State) (funded : s.spent ≤ B) (gate : t + B * s.peak ≤ s.score) :
      Tree B t s 1
  | reveal {s : State} {n : ℕ} (p q : Fin n → ℝ) (hp : ∀ i, 0 ≤ p i)
      (total : ∑ i, p i = 1) (rest : ∀ i, Tree B t s (q i)) :
      Tree B t s (∑ i, p i * q i)
  | step {s : State} {n : ℕ} (a : Slot n) (q : Fin n → ℝ)
      (rest : ∀ i, Tree B t (s.advance a i) (q i)) :
      Tree B t s (∑ i, a.prob i * q i)

theorem joint_bound {B t : ℝ} {s : State} {q : ℝ} (tree : Tree B t s q)
    (valid : s.ok) : q * exp t ≤ s.wealth := by
  induction tree with
  | miss s => simpa [State.wealth] using (exp_pos (s.score - s.charge)).le
  | hit s funded gate =>
    rw [one_mul, State.wealth]
    apply Real.exp_le_exp.mpr
    have h := valid.2.2.trans (mul_le_mul_of_nonneg_left funded valid.2.1)
    linarith
  | @reveal s n p q hp total rest ih =>
    rw [sum_mul]
    calc
      _ ≤ ∑ i, p i * s.wealth := by
        apply sum_le_sum
        intro i _
        rw [mul_assoc]
        exact mul_le_mul_of_nonneg_left (ih i valid) (hp i)
      _ = s.wealth := by rw [← sum_mul, total, one_mul]
  | @step s n a q rest ih =>
    rw [sum_mul]
    apply le_trans _ (one_step s a)
    apply sum_le_sum
    intro i _
    rw [mul_assoc]
    exact mul_le_mul_of_nonneg_left (ih i (preserve valid a i)) (a.prob_nonneg i)

theorem one_attempt {B t q : ℝ} (tree : Tree B t initial q) :
    q * exp t ≤ 1 := by
  have h : initial.ok := by simp [initial, State.ok]
  simpa [initial, State.wealth] using joint_bound tree h

/-- Subprobability over histories that actually start a given ordinal.
    Earlier failures and all private selection data may affect these weights. -/
structure Starts (B t : ℝ) where
  count : ℕ
  mass : Fin count → ℝ
  chance : Fin count → ℝ
  nonneg : ∀ i, 0 ≤ mass i
  total : ∑ i, mass i ≤ 1
  audited : ∀ i, Tree B t initial (chance i)

def Starts.risk {B t : ℝ} (a : Starts B t) := ∑ i, a.mass i * a.chance i

theorem one_ordinal {B t : ℝ} (a : Starts B t) : a.risk * exp t ≤ 1 := by
  rw [Starts.risk, sum_mul]
  apply le_trans _ a.total
  apply sum_le_sum
  intro i _
  rw [mul_assoc]
  exact (mul_le_mul_of_nonneg_left (one_attempt (a.audited i)) (a.nonneg i)).trans_eq
    (mul_one _)

def tickLogTwo : ℝ := 693147180559946 / 10 ^ 15

/-- Upper tick for log 2 checked using a positive partial sum, without floating point. -/
theorem tick_sufficient : (2 : ℝ) ≤ exp tickLogTwo := by
  have hx : 0 ≤ tickLogTwo := by norm_num [tickLogTwo]
  apply le_trans _ (Real.sum_le_exp_of_nonneg hx 17)
  norm_num [tickLogTwo, Finset.sum_range_succ, Nat.factorial]

def threshold (j : ℕ) := ((64 + j : ℕ) : ℝ) * tickLogTwo

theorem charge_attempts (j : ℕ) :
    (2 : ℝ)^64 * (↑(2^j : ℕ) : ℝ) ≤ exp (threshold j) := by
  rw [threshold, Real.exp_nat_mul, Nat.cast_pow, Nat.cast_ofNat, ← pow_add]
  exact pow_le_pow_left₀ (by norm_num) tick_sufficient _

/-- The sum of ordinal risks bounds the union even if retries are dependent. -/
theorem registered (B : ℝ) (j : ℕ) (a : Fin (2^j) → Starts B (threshold j)) :
    ∑ i, (a i).risk ≤ 1 / (2 : ℝ)^64 := by
  have he := exp_pos (threshold j)
  apply le_of_mul_le_mul_right _ he
  rw [sum_mul]
  calc
    _ ≤ ∑ _i : Fin (2^j), (1 : ℝ) :=
      sum_le_sum fun i _ => one_ordinal (a i)
    _ = (↑(2^j : ℕ) : ℝ) := by simp
    _ ≤ 1 / (2 : ℝ)^64 * exp (threshold j) := by
      calc
        _ = 1 / (2 : ℝ)^64 * ((2 : ℝ)^64 * (↑(2^j : ℕ) : ℝ)) := by
          rw [← mul_assoc, one_div, inv_mul_cancel₀ (by positivity), one_mul]
        _ ≤ _ := mul_le_mul_of_nonneg_left (charge_attempts j) (by positivity)

end BellStop
