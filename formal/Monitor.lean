module

public import BellStop
public import Mathlib.Tactic.FieldSimp

/-!
Finite conditional timing tests. The tree branches on observable records.
The actual binary event may remain hidden. Its conditional law can be
specified as a probability on each record instead of extending the history
to include whether that event occurred.
-/

@[expose] public section
noncomputable section
namespace Monitor

open Finset Real

def affine (z x : ℝ) := x + z * (1-x)

def bit (x : Bool) : ℝ := if x then 1 else 0

theorem certain {z p : ℝ} (x : Bool) (direction : z ≤ 1) (below : bit x ≤ p) :
    affine z (bit x) ≤ affine z p := by
  unfold affine
  nlinarith

theorem possible {z p : ℝ} (x : Bool) (direction : 1 ≤ z) (above : p ≤ bit x) :
    affine z (bit x) ≤ affine z p := by
  unfold affine
  nlinarith

structure Test where
  q : ℝ
  z : ℝ
  α : ℝ
  zpos : 0 < z
  risk : 0 ≤ α
  denom : 0 < affine z q

structure Law (t : Test) (n : ℕ) where
  prob : Fin n → ℝ
  nonneg : ∀ i, 0 ≤ prob i
  unit : ∑ i, prob i = 1
  recorded : Fin n → Bool
  actual : Fin n → ℝ
  range : ∀ i, 0 ≤ actual i ∧ actual i ≤ 1
  conservative : ∀ i, affine t.z (bit (recorded i)) ≤ affine t.z (actual i)

def Law.mean {t : Test} {n : ℕ} (a : Law t n) := ∑ i, a.prob i * a.actual i

theorem bounded {t : Test} {n : ℕ} (a : Law t n) :
    ∑ i, a.prob i * affine t.z (bit (a.recorded i)) ≤ affine t.z a.mean := by
  calc
    _ ≤ ∑ i, a.prob i * affine t.z (a.actual i) :=
      sum_le_sum fun i _ => mul_le_mul_of_nonneg_left (a.conservative i) (a.nonneg i)
    _ = (∑ i, a.prob i * a.actual i) +
        t.z * ((∑ i, a.prob i) - ∑ i, a.prob i * a.actual i) := by
      rw [← sum_sub_distrib, mul_sum, ← sum_add_distrib]
      apply sum_congr rfl
      intro i _
      unfold affine
      ring
    _ = _ := by rw [a.unit]; rfl

structure State where
  count : ℕ
  misses : ℕ
  total : ℝ

def empty : State := ⟨0,0,0⟩

def State.next {t : Test} {n : ℕ} (s : State) (a : Law t n) (i : Fin n) : State :=
  ⟨s.count + 1, s.misses + (if a.recorded i then 0 else 1), s.total + a.mean⟩

def tilt (t : Test) (y : ℝ) := (t.z - 1) * y / affine t.z t.q

def score (t : Test) (s : State) :=
  t.z ^ s.misses / (affine t.z t.q) ^ s.count * exp (tilt t (s.total - s.count*t.q))

theorem pos (t : Test) (s : State) : 0 < score t s :=
  mul_pos (div_pos (pow_pos t.zpos _) (pow_pos t.denom _)) (exp_pos _)

theorem comparison (t : Test) (p : ℝ) :
    affine t.z p ≤ affine t.z t.q * exp (-tilt t (p - t.q)) := by
  have h := t.denom
  calc
    _ = affine t.z t.q * (-tilt t (p-t.q) + 1) := by
      unfold tilt
      field_simp
      unfold affine
      ring
    _ ≤ _ := mul_le_mul_of_nonneg_left (Real.add_one_le_exp _) h.le

theorem update {t : Test} {n : ℕ} (s : State) (a : Law t n) (i : Fin n) :
    score t (s.next a i) =
      (score t s / affine t.z t.q * exp (tilt t (a.mean-t.q))) *
      affine t.z (bit (a.recorded i)) := by
  have e : tilt t ((s.next a i).total - (s.next a i).count*t.q) =
      tilt t (s.total - s.count*t.q) + tilt t (a.mean-t.q) := by
    simp only [State.next, tilt, Nat.cast_add, Nat.cast_one]
    ring
  unfold score
  rw [e, Real.exp_add]
  simp only [State.next, pow_add, pow_one, div_eq_mul_inv, mul_inv_rev]
  cases he : a.recorded i <;> simp [bit, affine] <;> ring

theorem one_step {t : Test} {n : ℕ} (s : State) (a : Law t n) :
    ∑ i, a.prob i * score t (s.next a i) ≤ score t s := by
  let c := score t s / affine t.z t.q * exp (tilt t (a.mean-t.q))
  have hc : 0 < c := mul_pos (div_pos (pos t s) t.denom) (exp_pos _)
  calc
    _ = c * (∑ i, a.prob i * affine t.z (bit (a.recorded i))) := by
      rw [mul_sum]
      apply sum_congr rfl
      intro i _
      rw [update]
      unfold c
      ring
    _ ≤ c * (affine t.z t.q * exp (-tilt t (a.mean-t.q))) :=
      mul_le_mul_of_nonneg_left ((bounded a).trans (comparison t a.mean)) hc.le
    _ = score t s := by
      unfold c
      rw [Real.exp_neg]
      have he := (exp_pos (tilt t (a.mean-t.q))).ne'
      have hd := t.denom.ne'
      field_simp

/-- A false qualification has both the registered test inequality and the
wrong sign of the sum of conditional true probabilities. -/
structure Wrong (t : Test) (s : State) : Prop where
  gate : (affine t.z t.q)^s.count ≤ t.α * t.z^s.misses
  side : 0 ≤ (t.z-1) * (s.total - s.count*t.q)

theorem witness {t : Test} {s : State} (h : Wrong t s) :
    1 ≤ t.α * score t s := by
  have he : 1 ≤ exp (tilt t (s.total - s.count*t.q)) :=
    Real.one_le_exp_iff.mpr (div_nonneg h.side t.denom.le)
  have hp : 1 ≤ (t.α*t.z^s.misses) / (affine t.z t.q)^s.count := by
    apply (le_div_iff₀ (pow_pos t.denom _)).mpr
    simpa only [one_mul] using h.gate
  unfold score
  rw [← mul_assoc, ← mul_div_assoc]
  simpa only [one_mul] using mul_le_mul hp he zero_le_one (zero_le_one.trans hp)

inductive Tree (t : Test) : State → ℝ → Prop where
  | ignore (s) : Tree t s 0
  | mistake (s) (bad : Wrong t s) : Tree t s 1
  | step {s : State} {n : ℕ} (a : Law t n) (v : Fin n → ℝ)
      (children : ∀ i, Tree t (s.next a i) (v i)) :
      Tree t s (∑ i, a.prob i * v i)

theorem bound {t : Test} {s : State} {u : ℝ} (h : Tree t s u) :
    u ≤ t.α * score t s := by
  induction h with
  | ignore s => exact mul_nonneg t.risk (pos t s).le
  | mistake s bad => exact witness bad
  | @step s n a v children ih =>
    calc
      _ ≤ ∑ i, a.prob i * (t.α * score t (s.next a i)) :=
        sum_le_sum fun i _ => mul_le_mul_of_nonneg_left (ih i) (a.nonneg i)
      _ = t.α * (∑ i, a.prob i * score t (s.next a i)) := by
        rw [mul_sum]
        exact sum_congr rfl fun i _ => mul_left_comm _ _ _
      _ ≤ _ := mul_le_mul_of_nonneg_left (one_step s a) t.risk

theorem adaptive {t : Test} {u : ℝ} (h : Tree t empty u) : u ≤ t.α := by
  simpa [empty, score, tilt] using bound h

theorem family {m : ℕ} (t : Fin m → Test) (u : Fin m → ℝ)
    (trees : ∀ i, Tree (t i) empty (u i)) :
    ∑ i, u i ≤ ∑ i, (t i).α :=
  sum_le_sum fun i _ => adaptive (trees i)

theorem grouped (t : Fin 696 → Test) (u : Fin 696 → ℝ)
    (rates : ∀ i, (t i).α = 1 / 13920) (trees : ∀ i, Tree (t i) empty (u i)) :
    ∑ i, u i ≤ 1/20 := by
  apply (family t u trees).trans
  simp only [rates, sum_const, card_univ, Fintype.card_fin, nsmul_eq_mul]
  norm_num

end Monitor
