module

public import Mathlib.Algebra.BigOperators.Field
public import Mathlib.Algebra.Order.BigOperators.Group.Finset
public import Mathlib.Data.Fintype.Prod
public import Mathlib.Basic.Real.Basic
public import Mathlib.Tactic.Linarith
public import Mathlib.Tactic.Ring

/-! A finite nonsignaling calculation. On the diagonal the two ends see
the same setting. The proof also uses both off-diagonal input triples. -/

@[expose] public section

noncomputable section
namespace BellBox

open Finset

abbrev Pair := Bool × Bool
abbrev BitPay := Bool → ℝ
abbrev Pay := Pair → BitPay
abbrev Table := Bool → Bool → Bool → Bool → ℝ
abbrev Score := Bool → Bool → Pay

def mass (p : BitPay) := p false + p true
def moment (p f : BitPay) := p false * f false + p true * f true
def mean (p f : Pay) := ∑ u, moment (p u) (f u)

theorem pair_lower (p q f g : BitPay) (hp : ∀ a, 0 ≤ p a)
    (hq : ∀ a, 0 ≤ q a) (h : mass p = mass q)
    (L : ℝ) (bound : ∀ a b, L ≤ f a + g b) :
    mass p * L ≤ moment p f + moment q g := by
  have low (w v : BitPay) (hw : ∀ a, 0 ≤ w a) :
      mass w * min (v false) (v true) ≤ moment w v := by
    rw [mass, add_mul, moment]
    exact add_le_add (mul_le_mul_of_nonneg_left (min_le_left _ _) (hw false))
      (mul_le_mul_of_nonneg_left (min_le_right _ _) (hw true))
  have mini : L ≤ min (f false) (f true) + min (g false) (g true) := by
    rw [min_def, min_def]
    split_ifs <;> apply bound
  have step := mul_le_mul_of_nonneg_left mini (add_nonneg (hp false) (hp true))
  change mass p * L ≤ mass p * _ at step
  rw [mul_add] at step
  apply step.trans
  exact add_le_add (low p f hp) (by rw [h]; exact low q g hq)

theorem mean_sum (p f g : Pay) :
    mean p (fun u a => f u a + g u a) = mean p f + mean p g := by
  unfold mean
  rw [← sum_add_distrib]
  apply sum_congr rfl
  intro u _
  dsimp [moment]
  ring

theorem mean_minus (p f : Pay) :
    mean p (fun u a => -f u a) = -mean p f := by
  unfold mean
  rw [← sum_neg_distrib]
  apply sum_congr rfl
  intro u _
  dsimp [moment]
  ring

theorem mean_avg (p f g : Pay) :
    mean p (fun u a => (f u a + g u a) / 2) = (mean p f + mean p g) / 2 := by
  unfold mean
  rw [← sum_add_distrib, sum_div]
  apply sum_congr rfl
  intro u _
  dsimp [moment]
  ring

/-- x is the local setting and y,z are the two end settings.
p x y z u a is the conditional probability of the ordered reply pair u
and local output a. Quantification over all payoffs on a marginal is
equivalent to equality on all cells, by taking indicator payoffs. -/
structure Box where
  p : Bool → Bool → Bool → Pay
  positive : ∀ x y z u a, 0 ≤ p x y z u a
  total : ∀ x y z, ∑ u, mass (p x y z u) = 1
  shared : ∀ y z u, mass (p false y z u) = mass (p true y z u)
  first : ∀ x y z w (f : Bool → BitPay),
    mean (p x y z) (fun u => f u.1) = mean (p x y w) (fun u => f u.1)
  second : ∀ x y z w (f : Bool → BitPay),
    mean (p x y z) (fun u => f u.2) = mean (p x w z) (fun u => f u.2)

namespace Box

variable (B : Box)

/-- With fixed end inputs their joint response has a common law for
both local settings, irrespective of the conditional local outputs. -/
theorem row_lower (y z : Bool) (f g : Pay) (L : ℝ)
    (bound : ∀ u a b, L ≤ f u a + g u b) :
    L ≤ mean (B.p false y z) f + mean (B.p true y z) g := by
  unfold mean
  calc
    _ = ∑ u, mass (B.p false y z u) * L := by rw [← sum_mul, B.total, one_mul]
    _ ≤ _ := by
      rw [← sum_add_distrib]
      exact sum_le_sum fun u _ => pair_lower _ _ _ _ (B.positive false y z u)
        (B.positive true y z u) (B.shared y z u) L (bound u)

theorem row_upper (y z : Bool) (f g : Pay) (H : ℝ)
    (bound : ∀ u a b, f u a + g u b ≤ H) :
    mean (B.p false y z) f + mean (B.p true y z) g ≤ H := by
  have h := B.row_lower y z (fun u a => -f u a) (fun u a => -g u a) (-H)
    (by intro u a b; linarith [bound u a b])
  rw [mean_minus, mean_minus] at h
  linarith

def value (W : Score) :=
  (mean (B.p false false false) (W false false) +
   mean (B.p true false false) (W true false) +
   mean (B.p false true true) (W false true) +
   mean (B.p true true true) (W true true)) / 4

end Box

def average (F : Table) : Score :=
  fun x y u a => (F x y a u.1 + F x y a u.2) / 2

def splitScore (F : Table) (x y z : Bool) : Pay :=
  fun u a => F x y a u.1 + F x z a u.2

def vertex (F : Table) (a b l r : Bool) :=
  F false false a l + F true false b l + F false true a r + F true true b r

def lower (F : Table) (L : ℝ) := ∀ a b l r, 4 * L ≤ vertex F a b l r
def upper (F : Table) (H : ℝ) := ∀ a b l r, vertex F a b l r ≤ 4 * H

/-- A pointwise-in-replies condition that allows the local output to
change freely between x=0 and x=1. -/
def scoreLE (V W : Score) :=
  ∀ y u a b, V false y u a + V true y u b ≤ W false y u a + W true y u b

namespace Box

variable (B : Box)

theorem diagonal_le {V W : Score} (h : scoreLE V W) : B.value V ≤ B.value W := by
  have aux (y : Bool) :
      mean (B.p false y y) (V false y) + mean (B.p true y y) (V true y) ≤
      mean (B.p false y y) (W false y) + mean (B.p true y y) (W true y) := by
    have t := B.row_lower y y
      (fun u a => W false y u a + -V false y u a)
      (fun u a => W true y u a + -V true y u a) 0
      (by intro u a b; linarith [h y u a b])
    rw [mean_sum, mean_sum, mean_minus, mean_minus] at t
    linarith
  unfold value
  linarith [aux false, aux true]

/-- Off-diagonal decomposition, without an assumption of symmetric end behavior. -/
theorem mixed (F : Table) (x : Bool) :
    mean (B.p x false false) (average F x false) +
      mean (B.p x true true) (average F x true) =
    (mean (B.p x false true) (splitScore F x false true) +
      mean (B.p x true false) (splitScore F x true false)) / 2 := by
  let f : Bool → BitPay := fun b a => F x false a b
  let g : Bool → BitPay := fun b a => F x true a b
  let l (h : Bool → BitPay) : Pay := fun u => h u.1
  let r (h : Bool → BitPay) : Pay := fun u => h u.2
  have d₀ := mean_avg (B.p x false false) (l f) (r f)
  have d₁ := mean_avg (B.p x true true) (l g) (r g)
  have a := mean_sum (B.p x false true) (l f) (r g)
  have b := mean_sum (B.p x true false) (l g) (r f)
  have h₀ : mean (B.p x false false) (l f) = mean (B.p x false true) (l f) :=
    B.first _ _ _ _ f
  have h₁ : mean (B.p x false false) (r f) = mean (B.p x true false) (r f) :=
    B.second _ _ _ _ f
  have h₂ : mean (B.p x true true) (l g) = mean (B.p x true false) (l g) :=
    B.first _ _ _ _ g
  have h₃ : mean (B.p x true true) (r g) = mean (B.p x false true) (r g) :=
    B.second _ _ _ _ g
  rw [h₀, h₁] at d₀
  rw [h₂, h₃] at d₁
  change mean (B.p x false false) (fun u i => (l f u i + r f u i) / 2) +
    mean (B.p x true true) (fun u i => (l g u i + r g u i) / 2) =
    (mean (B.p x false true) (fun u i => l f u i + r g u i) +
     mean (B.p x true false) (fun u i => l g u i + r f u i)) / 2
  rw [d₀, d₁, a, b]
  ring

theorem average_lower {F : Table} {L : ℝ} (h : lower F L) :
    L ≤ B.value (average F) := by
  have a := B.row_lower false true (splitScore F false false true)
    (splitScore F true false true) (4*L) (by
      intro u i j
      dsimp [splitScore]
      have t := h i j u.1 u.2
      unfold vertex at t
      linarith)
  have b := B.row_lower true false (splitScore F false true false)
    (splitScore F true true false) (4*L) (by
      intro u i j
      dsimp [splitScore]
      have t := h i j u.2 u.1
      unfold vertex at t
      linarith)
  unfold value
  linarith [B.mixed F false, B.mixed F true]

theorem average_upper {F : Table} {H : ℝ} (h : upper F H) :
    B.value (average F) ≤ H := by
  have a := B.row_upper false true (splitScore F false false true)
    (splitScore F true false true) (4*H) (by
      intro u i j
      dsimp [splitScore]
      have t := h i j u.1 u.2
      unfold vertex at t
      linarith)
  have b := B.row_upper true false (splitScore F false true false)
    (splitScore F true true false) (4*H) (by
      intro u i j
      dsimp [splitScore]
      have t := h i j u.2 u.1
      unfold vertex at t
      linarith)
  unfold value
  linarith [B.mixed F false, B.mixed F true]

end Box

/-- The two one-sided spacetime reductions need not produce the same box.
The assumptions concern expectations of the raw, unnormalized score. -/
theorem raw_bounds {W : Score} {T F : Table} {L H p q : ℝ}
    (lo : lower T L) (hi : upper F H) (cl : scoreLE (average T) W)
    (cu : scoreLE W (average F)) (P Q : Box)
    (pos : p ≤ P.value W) (neg : Q.value W ≤ q) : p ≤ H ∧ L ≤ q :=
  ⟨pos.trans ((P.diagonal_le cu).trans (P.average_upper hi)),
   (Q.average_lower lo).trans ((Q.diagonal_le cl).trans neg)⟩

end BellBox
