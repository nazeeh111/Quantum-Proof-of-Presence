module

public import Design

/-! Concrete increments for the averaged score, including unequal replies.
The checker reads its symbols in x + 2*y + 4*a + 8*b + 16*c order. -/

@[expose] public section

noncomputable section
namespace Design

open BellStop Finset

def deployed : Bool → Bool → Bool → Bool → Bool → ℤ
  | false, false, false, false, false => 8505963824
  | true, false, false, false, false => 6506978829
  | false, true, false, false, false => 5240986266
  | true, true, false, false, false => -20254305118
  | false, false, true, false, false => -79585004410658
  | true, false, true, false, false => -16746902637857
  | false, true, true, false, false => -145762409543823
  | true, true, true, false, false => 16457534490742
  | false, false, false, true, false => -39865062369658
  | true, false, false, true, false => -69328294770767
  | false, true, false, true, false => -10048513733950
  | true, true, false, true, false => 9933680219497
  | false, false, true, true, false => -9559852119913
  | true, false, true, true, false => 22232964475978
  | false, true, true, true, false => -40368763442896
  | true, true, true, true, false => -82814869077300
  | false, false, false, false, true => -39865062369658
  | true, false, false, false, true => -69328294770767
  | false, true, false, false, true => -10048513733950
  | true, true, false, false, true => 9933680219497
  | false, false, true, false, true => -9559852119913
  | true, false, true, false, true => 22232964475978
  | false, true, true, false, true => -40368763442896
  | true, true, true, false, true => -82814869077300
  | false, false, false, true, true => -81394797977468
  | true, false, false, true, true => -143830947178333
  | false, true, false, true, true => -20204373849521
  | true, true, false, true, true => 19789509661124
  | false, false, true, true, true => 55881041419286
  | true, false, true, true, true => 59750235134147
  | false, true, true, true, true => 54968522271210
  | true, true, true, true, true => -193039520067115

def points (s : Symbol) := deployed s.x s.y s.a s.ends.1 s.ends.2

-- The integers below can be large. The arithmetic remains kernel-checked.
set_option maxHeartbeats 24000000 in
set_option maxRecDepth 8192 in
theorem lookup (s : Symbol) : lowerTick (weight s / U) 10 = points s := by
  rcases s with ⟨x, y, a, ⟨b, c⟩⟩
  cases x <;> cases y <;> cases a <;> cases b <;> cases c <;>
    rw [lowerTick, Int.floor_eq_iff] <;>
    norm_num [points, deployed, weight, BellBox.average, table, U,
      partialLog, term, argument, remainder, scale, Finset.sum_range_succ]

set_option maxHeartbeats 4000000 in
set_option maxRecDepth 8192 in
theorem logTwo : upperTick 2 15 = 693147180559946 := by
  rw [upperTick, Int.ceil_eq_iff]
  norm_num [partialLog, term, argument, remainder, scale, Finset.sum_range_succ]

/-- The actual integer increments can be used directly, with both
    unequal-reply orientations. There is no score-rounding hypothesis. -/
theorem take_deployed {j n : ℕ} {v c : ℤ} {r : ℝ} (a : Trial n) (q : Fin n → ℝ)
    (rest : ∀ i, Ledger 480 j (v + points (a.symbol i))
      (max c 53037797200000) (r + a.resource) (q i)) :
    Ledger 480 j v c r (∑ i, a.prob i * q i) := by
  refine Design.take a (fun _ => 10) q ?_
  intro i
  rw [lookup]
  exact rest i

end Design
