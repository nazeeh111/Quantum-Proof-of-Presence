module

public import FixedTicks

/-! The particular 32-entry score with its complete integer gate.
A positive-probability example also exercises the signed-law assumptions
and both off-diagonal box inputs. -/

@[expose] public section

noncomputable section
namespace Design
open BellStop BellBox Finset

def fixedGate (j : ℕ) : ℤ := ((64 + j : ℕ) : ℤ) * 693147180559946 + 25458142656000000

/-- Score starts at zero. The resource coordinate is latent. Success at
any eligible subset of funded crossings may be counted. -/
inductive Run (j : ℕ) : ℤ → ℝ → ℝ → Prop where
  | miss (v : ℤ) (r : ℝ) : Run j v r 0
  | hit (v : ℤ) (r : ℝ) (budget : r ≤ 480) (passed : fixedGate j ≤ v) : Run j v r 1
  | reveal {v : ℤ} {r : ℝ} {n : ℕ} (p q : Fin n → ℝ)
      (nonneg : ∀ i, 0 ≤ p i) (total : ∑ i, p i = 1)
      (later : ∀ i, Run j v r (q i)) : Run j v r (∑ i, p i * q i)
  | step {v : ℤ} {r : ℝ} {n : ℕ} (a : Trial n) (q : Fin n → ℝ)
      (later : ∀ i, Run j (v + points (a.symbol i)) (r + a.resource) (q i)) :
      Run j v r (∑ i, a.prob i * q i)

theorem ledger {j : ℕ} {v : ℤ} {r q : ℝ} (h : Run j v r q) (c : ℤ)
    (hc : c ≤ 53037797200000) : Ledger 480 j v c r q := by
  induction h generalizing c with
  | miss => exact Ledger.miss _ _ _
  | hit v r budget passed =>
    refine Ledger.hit v c r (by norm_num; exact budget) ?_
    unfold fixedGate at passed
    unfold gateTicks
    push_cast at passed ⊢
    linarith only [passed, hc]
  | reveal p q nonneg total later ih =>
    exact Ledger.reveal p q nonneg total fun i => ih i c hc
  | step a q later ih =>
    exact take_deployed a q fun i => ih i _ (max_le hc le_rfl)

/-- No unspecified numerical constants in the slot update or stopping gate. -/
theorem released (j : ℕ) (n : Fin (2^j) → ℕ)
    (mass chance : ∀ t, Fin (n t) → ℝ)
    (nonneg : ∀ t i, 0 ≤ mass t i) (total : ∀ t, ∑ i, mass t i ≤ 1)
    (procedure : ∀ t i, Run j 0 0 (chance t i)) :
    ∑ t, ∑ i, mass t i * chance t i ≤ 1 / (2 : ℝ)^64 :=
  integer_job 480 j n mass chance nonneg total (fun t i => ledger (procedure t i) 0 (by norm_num))

namespace Example

/-- Always answer one at every station and setting. -/
def deterministic : Box where
  p := fun _ _ _ u a => if u = (true, true) ∧ a = true then 1 else 0
  positive := by intros; split <;> norm_num
  total := by intros; simp [mass]
  shared := by intros; rfl
  first := by intros; rfl
  second := by intros; rfl

def result (i : Fin 4) : Symbol :=
  ⟨decide (i.val % 2 = 0), decide (2 ≤ i.val), true, (true, true)⟩

theorem exact_mean :
    (∑ i, (1/4 : ℝ) * weight (result i)) = deterministic.value (average table) := by
  simp [Box.value, mean, moment, deterministic, ite_mul, result, Fin.sum_univ_succ, weight,
    average, table]
  ring

def ordinary : Trial 4 where
  symbol := result
  prob := fun _ => 1 / 4
  pos := fun _ => 1 / 4
  neg := fun _ => 1 / 4
  resource := 0
  prob_nonneg := by intro; norm_num
  total := by norm_num
  pos_nonneg := by intro; norm_num
  pos_total := by norm_num
  neg_nonneg := by intro; norm_num
  neg_total := by norm_num
  resource_nonneg := le_rfl
  signed := by intro; ring
  P := deterministic
  Q := deterministic
  compare_pos := exact_mean.le
  compare_neg := exact_mean.ge

/-- A cylinder event in the probability space. The experiment still
draws independent uniform settings. Count only the all-(true,false)
path, ignoring any other eligible hit. -/
theorem path (n : ℕ) (v : ℤ) (passes : fixedGate 0 ≤ v + (n : ℤ) * 59750235134147) :
    Run 0 v 0 ((1 / 4 : ℝ)^n) := by
  induction n generalizing v with
  | zero =>
    rw [pow_zero]
    exact Run.hit _ _ (by norm_num) (by simpa using passes)
  | succ n ih =>
    let q : Fin 4 → ℝ := fun i => if i = 0 then (1/4 : ℝ)^n else 0
    have h : ∀ i, Run 0 (v + points (ordinary.symbol i)) (0 + ordinary.resource) (q i) := by
      intro i
      dsimp [q]
      split
      · rename_i hi
        subst i
        have he : points (ordinary.symbol 0) = 59750235134147 := by rfl
        rw [he, show (0 : ℝ) + ordinary.resource = 0 by simp [ordinary]]
        apply ih
        push_cast at passes
        linarith
      · exact Run.miss _ _
    simpa [ordinary, q, Fin.sum_univ_succ, pow_succ, mul_comm] using
      (Run.step (v := v) (r := 0) ordinary q h)

theorem first_look :
    0 < (1/4 : ℝ)^5000 ∧ Run 0 0 0 ((1/4 : ℝ)^5000) :=
  ⟨by positivity, path _ _ (by norm_num [fixedGate])⟩

end Example
end Design
