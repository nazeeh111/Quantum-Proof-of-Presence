module

public import BellBox
public import TickLedger

/-! A concrete instantiation of the Bell calibration and slot premises
for the fixed deadline table. The entries here are raw integer weights. -/

@[expose] public section

noncomputable section
namespace Design
open BellBox BellStop Finset

def table : Table
  | false, false, false, false => 10000085060
  | false, false, false, true => 9218296831
  | false, false, true, false => 9234995151
  | false, false, true, true => 10574718809
  | false, true, false, false => 10000052410
  | false, true, false, true => 9799983668
  | false, true, true, false => 8643630432
  | false, true, true, true => 10565073577
  | true, false, false, false => 10000065070
  | true, false, false, true => 8660341412
  | true, false, true, false => 9833925472
  | true, false, true, true => 10615713702
  | true, true, false, false => 9999797459
  | true, true, false, true => 10199866201
  | true, true, true, false => 10165937057
  | true, true, true, true => 8244493912

def L : ℝ := 9469622028
def U : ℝ := 10000000000

set_option maxHeartbeats 1500000 in
theorem vertices : lower table L ∧ upper table U := by
  constructor <;> intro a b l r <;> cases a <;> cases b <;> cases l <;> cases r <;>
    norm_num [vertex, table, L, U]

theorem attained :
    vertex table false false true false = 4 * L ∧
    vertex table false true true false = 4 * U := by
  norm_num [vertex, table, L, U]

theorem positive (x y a b : Bool) : 0 < table x y a b := by
  cases x <;> cases y <;> cases a <;> cases b <;> norm_num [table]

theorem fixed_bounds (P Q : Box) :
    P.value (average table) ≤ U ∧ L ≤ Q.value (average table) :=
  ⟨P.average_upper vertices.2, Q.average_lower vertices.1⟩

structure Symbol where
  x : Bool
  y : Bool
  a : Bool
  ends : Pair

def weight (z : Symbol) := average table z.x z.y z.ends z.a

/-- Remaining conditional hypotheses. P and Q need only witness the
    respective directions of the physical separable comparison. -/
structure Trial (n : ℕ) where
  symbol : Fin n → Symbol
  prob : Fin n → ℝ
  pos : Fin n → ℝ
  neg : Fin n → ℝ
  resource : ℝ
  prob_nonneg : ∀ i, 0 ≤ prob i
  total : ∑ i, prob i = 1
  pos_nonneg : ∀ i, 0 ≤ pos i
  pos_total : ∑ i, pos i = 1
  neg_nonneg : ∀ i, 0 ≤ neg i
  neg_total : ∑ i, neg i = 1
  resource_nonneg : 0 ≤ resource
  signed : ∀ i, prob i = (1 + resource) * pos i - resource * neg i
  P : Box
  Q : Box
  compare_pos : ∑ i, pos i * weight (symbol i) ≤ P.value (average table)
  compare_neg : Q.value (average table) ≤ ∑ i, neg i * weight (symbol i)

def calibrated {n : ℕ} (a : Trial n) (terms : Fin n → ℕ) : Calibrated n where
  prob := a.prob
  pos := a.pos
  neg := a.neg
  weight i := weight (a.symbol i)
  terms := terms
  high := U
  low := L
  resource := a.resource
  prob_nonneg := a.prob_nonneg
  total := a.total
  pos_nonneg := a.pos_nonneg
  pos_total := a.pos_total
  neg_nonneg := a.neg_nonneg
  neg_total := a.neg_total
  weight_pos i := by
    unfold weight average
    exact div_pos (add_pos (positive _ _ _ _) (positive _ _ _ _)) (by norm_num)
  high_pos := by norm_num [U]
  ordered := by norm_num [L, U]
  resource_nonneg := a.resource_nonneg
  signed := a.signed
  upper := a.compare_pos.trans (fixed_bounds a.P a.Q).1
  lower := (fixed_bounds a.P a.Q).2.trans a.compare_neg

theorem slope {n : ℕ} (a : Trial n) (terms : Fin n → ℕ) :
    (calibrated a terms).slopeTick = 53037797200000 := by
  have h : (1 - L / U) * scale = ((53037797200000 : ℤ) : ℝ) := by
    norm_num [L, U, scale]
  change ⌈(1 - L / U) * scale⌉ = (53037797200000 : ℤ)
  rw [h]
  simp

/-- A usable induction rule with no residual numerical hypotheses. -/
theorem take {j n : ℕ} {v c : ℤ} {r : ℝ} (a : Trial n) (terms : Fin n → ℕ) (q : Fin n → ℝ)
    (rest : ∀ i, Ledger 480 j (v + lowerTick (weight (a.symbol i) / U) (terms i))
      (max c 53037797200000) (r + a.resource) (q i)) :
    Ledger 480 j v c r (∑ i, a.prob i * q i) := by
  refine Ledger.step (calibrated a terms) q ?_
  intro i
  rw [slope]
  exact rest i

end Design
