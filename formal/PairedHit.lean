module

public import BellStop

/-!
A stopped walk on a finite calendar, including the no-hit sentinel.
This module addresses the pathwise logic. It does not approximate densities,
postulate independence of the two hits, or verify a numerical kernel.
-/

@[expose] public section
noncomputable section
namespace PairedHit

def Eligible (s : ℕ → ℝ) (g : ℝ) (n i : ℕ) : Prop :=
  (0 < i ∧ i ≤ n ∧ g ≤ s i) ∨ i = n+1

theorem exists_hit (s : ℕ → ℝ) (g : ℝ) (n : ℕ) : ∃ i, Eligible s g n i :=
  ⟨n+1, Or.inr rfl⟩

/-- First inclusive crossing, with n+1 reserved for a timeout. -/
def first (s : ℕ → ℝ) (g : ℝ) (n : ℕ) : ℕ := by
  classical
  exact Nat.find (exists_hit s g n)

theorem first_ok (s : ℕ → ℝ) (g : ℝ) (n : ℕ) : Eligible s g n (first s g n) := by
  classical
  exact Nat.find_spec (exists_hit s g n)

theorem before {s : ℕ → ℝ} {g : ℝ} {n i : ℕ} (hi : Eligible s g n i) :
    first s g n ≤ i := by
  classical
  exact Nat.find_min' (exists_hit s g n) hi

theorem earlier {u v : ℕ → ℝ} {a b : ℝ} {n : ℕ}
    (step : ∀ j, 0 < j → j ≤ n → b ≤ v j → a ≤ u j) :
    first u a n ≤ first v b n := by
  apply before
  rcases first_ok v b n with ⟨pos, stop, score⟩ | none
  · exact Or.inl ⟨pos, stop, step _ pos stop score⟩
  · exact Or.inr none

theorem order (s : ℕ → ℝ) (n : ℕ) {a b : ℝ} (hab : a ≤ b) :
    first s a n ≤ first s b n :=
  earlier (fun _ _ _ h => le_trans hab h)

/-- Per-packet perturbations add even for an adversarial choice of their signs. -/
theorem spread {s z : ℕ → ℝ} {w : ℝ}
    (init : z 0 = s 0)
    (step : ∀ j, |(z (j+1) - z j) - (s (j+1) - s j)| ≤ w)
    (j : ℕ) : |z j - s j| ≤ (j : ℝ) * w := by
  induction j with
  | zero => simp [init]
  | succ j ih =>
      have a := abs_le.mp ih
      have b := abs_le.mp (step j)
      rw [Nat.cast_succ, abs_le]
      constructor <;> linarith

theorem shifted {s z : ℕ → ℝ} {n : ℕ} {e : ℝ}
    (close : ∀ j, 0 < j → j ≤ n → |z j - s j| ≤ e) (g : ℝ) :
    first z (g-e) n ≤ first s g n ∧ first s g n ≤ first z (g+e) n := by
  constructor
  · apply earlier
    intro j pos last cross
    have h := abs_le.mp (close j pos last)
    linarith
  · apply earlier
    intro j pos last cross
    have h := abs_le.mp (close j pos last)
    linarith

/-- Both hits are present and their lag is at most d, in threshold order. -/
def Short (n d i j : ℕ) : Prop := j ≤ n ∧ j ≤ i+d

theorem sandwich {s z : ℕ → ℝ} {n : ℕ} {e : ℝ}
    (close : ∀ j, 0 < j → j ≤ n → |z j - s j| ≤ e) (a b : ℝ) (d : ℕ) :
    (Short n d (first z (a-e) n) (first z (b+e) n) →
      Short n d (first s a n) (first s b n)) ∧
    (Short n d (first s a n) (first s b n) →
      Short n d (first z (a+e) n) (first z (b-e) n)) := by
  have A := shifted close a
  have B := shifted close b
  unfold Short
  omega

/-- The two disjoint ways to escape a short lag.
At the cut n-d, postpone testing the high gate by exactly d more looks.
A first low hit before or at the cut uses d looks after that hit instead. -/
theorem split (n d i j : ℕ) (within : d ≤ n) :
    (¬ Short n d i j) ↔
      (i ≤ n-d ∧ i+d < j) ∨ (n-d < i ∧ n < j) := by
  unfold Short
  omega

/-- Requiring both receipts excludes every reference timeout. -/
theorem both (n d i j : ℕ) (ordered : i ≤ j) :
    (i ≤ n ∧ j ≤ n ∧ i+(d+1) ≤ j) ↔ ¬ Short n d i j ∧ ¬ n < j := by
  unfold Short
  omega

/-- Under a different reporting convention a reference timeout costs
nothing if the lower threshold was hit. -/
theorem credit (n d i j : ℕ) :
    (i ≤ n ∧ (n < j ∨ i+(d+1) ≤ j)) ↔ ¬ Short n d i j ∧ ¬ n < i := by
  unfold Short
  omega


def lowTicks : ℝ := 79117806467836544
def highTicks : ℝ := 100933528427836544

theorem gates :
    lowTicks = 64 * 693147180559946 + 480 * 72409139400000 ∧
    highTicks = 64 * 693147180559946 + 480 * 117858560150000 ∧
    highTicks - lowTicks = 21815721960000000 := by
  norm_num [lowTicks, highTicks]

theorem same_path (s : ℕ → ℝ) : first s lowTicks 240 ≤ first s highTicks 240 :=
  order _ _ (by norm_num [lowTicks, highTicks])

/-- The extra outcomes counted under the second convention. -/
theorem excluded (n d i j : ℕ) (ordered : i ≤ j) :
    (Short n d i j → j ≤ n ∧ i ≤ n) ∧
    ((n < j ∧ i ≤ n) ↔ (¬ Short n d i j ∧ i ≤ n ∧ ¬ (j ≤ n ∧ i+(d+1) ≤ j))) := by
  unfold Short
  omega

/-- In parts per billion, move the two nominal probability floors through a
conditional chi-square bound. Neither floor nor the moment bound is inferred
from counts. The two squares give supporting lines without taking roots. -/
theorem transported (p r : ℝ)
    (hp : p ≤ 1000000000 - 22109407 - 666463)
    (change : 99999997 * (r - p)^2 ≤ 3 * p * (1000000000 - p)) :
    r + 29 ≤ 977250000 := by
  linarith only [hp, change, sq_nonneg (r - p - 25841), sq_nonneg (p - 977224130)]

end PairedHit
