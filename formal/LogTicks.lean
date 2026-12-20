module

public import Mathlib.Analysis.SpecialFunctions.Log.Deriv
public import Mathlib.Tactic.FieldSimp
public import Mathlib.Tactic.Linarith
public import Mathlib.Tactic.Positivity
public import Mathlib.Tactic.Ring

/-! The checker uses rational partial sums, including for factors below one.
The statements here are over the reals and cover any finite precision. -/

@[expose] public section

noncomputable section
namespace BellStop

open Finset Real

def argument (q : ℝ) := (q - 1) / (q + 1)

def term (u : ℝ) (k : ℕ) := 2 * (1 / (2 * (k : ℝ) + 1)) * u ^ (2 * k + 1)

def partialLog (q : ℝ) (n : ℕ) := ∑ i ∈ range n, term (argument q) i

def remainder (q : ℝ) (n : ℕ) :=
  2 * |argument q| ^ (2 * n + 1) / ((2 * (n : ℝ) + 1) * (1 - (argument q)^2))

theorem argument_small {q : ℝ} (hq : 0 < q) : |argument q| < 1 := by
  unfold argument
  rw [abs_div, abs_of_pos (show 0 < q + 1 by linarith), div_lt_iff₀ (by linarith : 0 < q + 1)]
  exact abs_lt.mpr ⟨by linarith, by linarith⟩

theorem log_series {q : ℝ} (hq : 0 < q) : HasSum (term (argument q)) (log q) := by
  have h := argument_small hq
  have hx : 0 < 1 + argument q := by linarith [(abs_lt.mp h).1]
  have hy : 0 < 1 - argument q := by linarith [(abs_lt.mp h).2]
  have hdiv : (1 + argument q) / (1 - argument q) = q := by
    apply (div_eq_iff hy.ne').mpr
    unfold argument
    field_simp
    ring
  have H := Real.hasSum_log_sub_log_of_abs_lt_one h
  rw [← Real.log_div hx.ne' hy.ne', hdiv] at H
  exact H

/-- Bounding each tail denominator by the first omitted denominator gives
    the sharper remainder used by the rational interval test. -/
theorem log_interval {q : ℝ} (hq : 0 < q) (n : ℕ) :
    |log q - partialLog q n| ≤ remainder q n := by
  let u := argument q
  have h : |u| < 1 := argument_small hq
  have hu : u ^ 2 < 1 := by
    rw [← sq_abs]
    nlinarith [abs_nonneg u]
  have series := (hasSum_nat_add_iff' n).mpr (log_series hq)
  let c := 2 * (1 / (2 * (n : ℝ) + 1)) * |u| ^ (2 * n + 1)
  have geometric := (hasSum_geometric_of_lt_one (sq_nonneg u) hu).mul_left c
  have coeff (i : ℕ) :
      ‖term u (i + n)‖ ≤ c * (u ^ 2) ^ i := by
    simp only [term, Real.norm_eq_abs, abs_mul, abs_pow]
    rw [abs_of_pos (by norm_num : (0 : ℝ) < 2),
        abs_of_pos (by positivity : (0 : ℝ) < 1 / (2 * ((i + n : ℕ) : ℝ) + 1))]
    rw [show 2 * (i + n) + 1 = (2 * n + 1) + 2 * i by ring, pow_add, pow_mul, sq_abs]
    unfold c
    rw [← mul_assoc]
    apply mul_le_mul_of_nonneg_right _ (by positivity)
    apply mul_le_mul_of_nonneg_right _ (by positivity)
    apply mul_le_mul_of_nonneg_left _ (by positivity)
    apply one_div_le_one_div_of_le (by positivity)
    push_cast
    linarith [(Nat.cast_nonneg (α := ℝ) i)]
  have bound := series.norm_le_of_bounded geometric coeff
  rw [Real.norm_eq_abs] at bound
  apply bound.trans_eq
  unfold c remainder
  change 2 * (1 / (2 * (n : ℝ) + 1)) * |u| ^ (2 * n + 1) * (1 - u^2)⁻¹ =
      2 * |u| ^ (2 * n + 1) / ((2 * (n : ℝ) + 1) * (1 - u ^ 2))
  rw [div_eq_mul_inv, div_eq_mul_inv, mul_inv]
  ring

def scale : ℝ := 10 ^ 15

theorem scale_pos : 0 < scale := by norm_num [scale]

def lowerTick (q : ℝ) (n : ℕ) := ⌊(partialLog q n - remainder q n) * scale⌋
def upperTick (q : ℝ) (n : ℕ) := ⌈(partialLog q n + remainder q n) * scale⌉

theorem tick_bounds {q : ℝ} (hq : 0 < q) (n : ℕ) :
    (lowerTick q n : ℝ) / scale ≤ log q ∧ log q ≤ (upperTick q n : ℝ) / scale := by
  obtain ⟨hl, hu⟩ := abs_le.mp (log_interval hq n)
  constructor
  · apply (div_le_iff₀ scale_pos).mpr
    exact (Int.floor_le _).trans (mul_le_mul_of_nonneg_right (by linarith) scale_pos.le)
  · apply (le_div_iff₀ scale_pos).mpr
    exact (mul_le_mul_of_nonneg_right (by linarith) scale_pos.le).trans (Int.le_ceil _)

theorem rounded_factor {q : ℝ} (hq : 0 < q) (n : ℕ) :
    exp ((lowerTick q n : ℝ) / scale) ≤ q :=
  (Real.exp_le_exp.mpr (tick_bounds hq n).1).trans_eq (Real.exp_log hq)

def ceilSlope (b : ℝ) := (⌈(1 - b) * scale⌉ : ℝ) / scale

theorem conservative_slope (b : ℝ) (hb : b ≤ 1) :
    0 ≤ ceilSlope b ∧ 1 - ceilSlope b ≤ b := by
  have h : 1 - b ≤ ceilSlope b := (le_div_iff₀ scale_pos).mpr (Int.le_ceil _)
  constructor <;> linarith

end BellStop
