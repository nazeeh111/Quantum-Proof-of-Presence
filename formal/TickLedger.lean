module

public import BellStop
public import LogTicks
public import Mathlib.Algebra.BigOperators.Field
public import Mathlib.Algebra.Order.Ring.Cast

/-! Relate the unnormalized calibration and integer decision state to
    the real compensated process. No logarithm evaluations are assumed. -/

@[expose] public section

noncomputable section
namespace BellStop

open Finset Real

/-- The conditional signed-law premise and raw calibration, before
normalization. The truncation choice may depend on the factor entry. -/
structure Calibrated (n : ℕ) where
  prob : Fin n → ℝ
  pos : Fin n → ℝ
  neg : Fin n → ℝ
  weight : Fin n → ℝ
  terms : Fin n → ℕ
  high : ℝ
  low : ℝ
  resource : ℝ
  prob_nonneg : ∀ i, 0 ≤ prob i
  total : ∑ i, prob i = 1
  pos_nonneg : ∀ i, 0 ≤ pos i
  pos_total : ∑ i, pos i = 1
  neg_nonneg : ∀ i, 0 ≤ neg i
  neg_total : ∑ i, neg i = 1
  weight_pos : ∀ i, 0 < weight i
  high_pos : 0 < high
  ordered : low ≤ high
  resource_nonneg : 0 ≤ resource
  signed : ∀ i, prob i = (1 + resource) * pos i - resource * neg i
  upper : ∑ i, pos i * weight i ≤ high
  lower : low ≤ ∑ i, neg i * weight i

namespace Calibrated
variable {n : ℕ} (a : Calibrated n)

def points (i : Fin n) := lowerTick (a.weight i / a.high) (a.terms i)
def slopeTick : ℤ := ⌈(1 - a.low / a.high) * scale⌉

theorem correctSlope : 0 ≤ ceilSlope (a.low / a.high) ∧
    1 - ceilSlope (a.low / a.high) ≤ a.low / a.high :=
  conservative_slope _ ((div_le_one a.high_pos).mpr a.ordered)

def slot : Slot n where
  prob := a.prob
  pos := a.pos
  neg := a.neg
  factor i := a.weight i / a.high
  increment i := (a.points i : ℝ) / scale
  slope := (a.slopeTick : ℝ) / scale
  resource := a.resource
  prob_nonneg := a.prob_nonneg
  total := a.total
  pos_nonneg := a.pos_nonneg
  pos_total := a.pos_total
  neg_nonneg := a.neg_nonneg
  neg_total := a.neg_total
  slope_nonneg := a.correctSlope.1
  resource_nonneg := a.resource_nonneg
  signed := a.signed
  upper := by
    simp_rw [← mul_div_assoc, ← Finset.sum_div]
    exact (div_le_one a.high_pos).mpr a.upper
  lower := by
    simp_rw [← mul_div_assoc, ← Finset.sum_div]
    exact a.correctSlope.2.trans (div_le_div_of_nonneg_right a.lower a.high_pos.le)
  rounded i := rounded_factor (div_pos (a.weight_pos i) a.high_pos) (a.terms i)

end Calibrated

def gateTicks (j : ℕ) : ℤ := ((64 + j : ℕ) : ℤ) * 693147180559946

/-- Convert a certificate's exact integer inequality to the real gate. -/
theorem gate_sound {j B : ℕ} {peak value : ℤ}
    (passed : gateTicks j + (B : ℤ) * peak ≤ value) :
    threshold j + (B : ℝ) * ((peak : ℝ) / scale) ≤ (value : ℝ) / scale := by
  have h : ((gateTicks j + (B : ℤ) * peak : ℤ) : ℝ) ≤ (value : ℝ) :=
    Int.cast_le.mpr passed
  have hd := div_le_div_of_nonneg_right h scale_pos.le
  rw [gateTicks, Int.cast_add, Int.cast_mul, Int.cast_mul, Int.cast_natCast,
      Int.cast_natCast, Int.cast_ofNat, add_div, mul_div_assoc, mul_div_assoc] at hd
  exact hd

def viewState (v c : ℤ) (spent paid : ℝ) : State :=
  ⟨(v : ℝ) / scale, spent, (c : ℝ) / scale, paid⟩

theorem update_eq (v c : ℤ) (spent paid : ℝ) {n : ℕ} (a : Calibrated n) (i : Fin n) :
    (viewState v c spent paid).advance a.slot i =
    viewState (v + a.points i) (max c a.slopeTick) (spent + a.resource)
      (paid + (a.slopeTick : ℝ) / scale * a.resource) := by
  simp only [viewState, State.advance, Calibrated.slot, Int.cast_add, add_div, Int.cast_max,
    max_div_div_right scale_pos.le]

/-- The integer score and peak are observable. The spent resource is
on the probability space only. Eligibility, looking and release are
arbitrary subsets of funded crossings, so a failure to release is allowed. -/
inductive Ledger (B j : ℕ) : ℤ → ℤ → ℝ → ℝ → Prop where
  | miss (v c : ℤ) (r : ℝ) : Ledger B j v c r 0
  | hit (v c : ℤ) (r : ℝ) (budget : r ≤ (B : ℝ))
      (pass : gateTicks j + (B : ℤ) * c ≤ v) : Ledger B j v c r 1
  | reveal {v c : ℤ} {r : ℝ} {n : ℕ} (p q : Fin n → ℝ) (hp : ∀ i, 0 ≤ p i)
      (total : ∑ i, p i = 1) (rest : ∀ i, Ledger B j v c r (q i)) :
      Ledger B j v c r (∑ i, p i * q i)
  | step {v c : ℤ} {r : ℝ} {n : ℕ} (a : Calibrated n) (q : Fin n → ℝ)
      (rest : ∀ i, Ledger B j (v + a.points i) (max c a.slopeTick)
        (r + a.resource) (q i)) :
      Ledger B j v c r (∑ i, a.prob i * q i)

theorem Ledger.embed {B j : ℕ} {v c : ℤ} {r q : ℝ} (h : Ledger B j v c r q) (paid : ℝ) :
    Tree (B : ℝ) (threshold j) (viewState v c r paid) q := by
  induction h generalizing paid with
  | miss => exact Tree.miss _
  | hit v c r budget pass => exact Tree.hit _ budget (gate_sound pass)
  | reveal p q hp total rest ih =>
    exact Tree.reveal p q hp total fun i => ih i paid
  | step a q rest ih =>
    refine Tree.step a.slot q ?_
    intro i
    rw [update_eq]
    exact ih i _

theorem Ledger.initialTree {B j : ℕ} {q : ℝ} (h : Ledger B j 0 0 0 q) :
    Tree (B : ℝ) (threshold j) initial q := by
  simpa [viewState, initial] using h.embed 0

/-- The quantitative release statement, at the exact visible integer gate.
The summands are unconditional joint probabilities for each ordinal. -/
theorem integer_job (B j : ℕ) (n : Fin (2^j) → ℕ)
    (mass chance : ∀ t, Fin (n t) → ℝ)
    (nonneg : ∀ t i, 0 ≤ mass t i) (total : ∀ t, ∑ i, mass t i ≤ 1)
    (run : ∀ t i, Ledger B j 0 0 0 (chance t i)) :
    ∑ t, ∑ i, mass t i * chance t i ≤ 1 / (2 : ℝ)^64 := by
  let a : Fin (2^j) → Starts B (threshold j) := fun t =>
    ⟨n t, mass t, chance t, nonneg t, total t, fun i => (run t i).initialTree⟩
  exact registered B j a

end BellStop
