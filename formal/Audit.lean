module

public import BellStop
public import PrefixCost
public import PairedHit
public import BellSwitch
public import DeliveryRisk
public import PeakPayment
public import Monitor
public import TaskPower
public import Setting
public import LogTicks
public import TickLedger
public import Design
public import FixedTicks
public import FixedRegion
public import Deployed

/-! Downstream use at the required types, with a nonzero hit and a charge example. -/

@[expose] public section

noncomputable section

namespace Audit
open BellStop Finset Real

theorem joint {B t q : ℝ} (experiment : Tree B t initial q) :
    q * exp t ≤ 1 := one_attempt experiment

theorem family (B : ℝ) (j : ℕ)
    (a : Fin (2^j) → Starts B (((64 + j : ℕ) : ℝ) * (693147180559946 / 10^15))) :
    ∑ i, (a i).risk ≤ 1 / (2 : ℝ)^64 := registered B j a

example (a : Fin 1 → Starts 0 (threshold 0)) :
    ∑ i, (a i).risk ≤ 1 / (2 : ℝ)^64 := registered 0 0 a

example (a : Fin 64 → Starts 480 (threshold 6)) :
    ∑ i, (a i).risk ≤ 1 / (2 : ℝ)^64 := registered 480 6 a

theorem arithmetic {q : ℝ} (hq : 0 < q) (n : ℕ) :
    Real.exp ((⌊(partialLog q n - remainder q n) * 10^15⌋ : ℤ) / (10^15 : ℝ)) ≤ q ∧
    Real.log q ≤ (⌈(partialLog q n + remainder q n) * 10^15⌉ : ℤ) / (10^15 : ℝ) :=
  ⟨rounded_factor hq n, (tick_bounds hq n).2⟩

def neutral (r c : ℝ) (hr : 0 ≤ r) (hc : 0 ≤ c) : Slot 1 where
  prob := fun _ => 1
  pos := fun _ => 1
  neg := fun _ => 1
  factor := fun _ => 1
  increment := fun _ => 0
  slope := c
  resource := r
  prob_nonneg := by simp
  total := by simp
  pos_nonneg := by simp
  pos_total := by simp
  neg_nonneg := by simp
  neg_total := by simp
  slope_nonneg := hc
  resource_nonneg := hr
  signed := by intro i; ring
  upper := by simp
  lower := by simpa using hc
  rounded := by simp

/-- Embed a grouped step with arbitrary nonnegative realized costs.
The uncharged draw first distinguishes the full three-slot histories.
Its unique neutral successor records that history's total cost. No
intervening hit, reveal, restart or score update is available. -/
theorem grouped {n : ℕ} {s : State} (hs : s.ok) {B t : ℝ}
    (a : Setting.Bet n) (z cost q : Fin n → ℝ) (hc : ∀ i, 0 ≤ cost i)
    (hz : ∀ i, exp (z i) ≤ Setting.pay a.win a.r a.b i)
    (rest : ∀ i, Tree B t ⟨s.score + z i, s.spent + cost i, s.peak, s.charge⟩ (q i)) :
    Tree B t s (∑ i, a.prob i * q i) := by
  apply Tree.step (Setting.slot a z 0 le_rfl hz) q
  intro i
  let r := neutral (cost i) 0 (hc i) le_rfl
  let u := s.advance (Setting.slot a z 0 le_rfl hz) i
  have h : ∀ k : Fin 1, Tree B t (u.advance r k) (q i) := by
    intro k
    have h' : u.advance r k = ⟨s.score + z i, s.spent + cost i, s.peak, s.charge⟩ := by
      unfold u
      rw [Setting.carry a z 0 le_rfl hz s hs i]
      simp [r, neutral, State.advance, max_eq_left hs.2.1]
    rw [h']
    exact rest i
  simpa [u, r, neutral] using Tree.step r (fun _ => q i) h

/-- Apply the exact rank cutoff with signed rounding and pathwise spending
to any valid incoming state and any adaptive continuation. -/
theorem final_settings {n : ℕ} {s : State} (hs : s.ok) {B t : ℝ}
    (a : Setting.DigitLaw n) (j k b d : ℕ) (hj : j ≤ 64) {u : ℝ} (hu : 0 < u)
    (price : 0 < j → (2:ℝ)^k * u = 1/8 + 56/(j:ℝ))
    (cost q : Fin n → ℝ) (hc : ∀ i, 0 ≤ cost i)
    (rest : ∀ i, Tree B t
      ⟨s.score + Setting.increment a j k b d u i, s.spent + cost i, s.peak, s.charge⟩ (q i)) :
    Tree B t s (∑ i, a.p i * q i) :=
  grouped hs (Setting.stake a j hj) (Setting.increment a j k b d u) cost q hc
    (Setting.rounded_rank a j k b d hj hu price) rest

/-- This is a counterexample only to an alternative *accounting inequality*.
    The test factors here are all one. Neither branch earns any evidence. -/
theorem largest_needed :
    let a := neutral 480 1 (by norm_num) (by norm_num)
    let b := neutral 0 0 le_rfl le_rfl
    let s := (initial.advance a 0).advance b 0
    s.spent = 480 ∧ b.slope * 480 < s.charge ∧ s.charge ≤ s.peak * 480 := by
  norm_num [initial, State.advance, neutral, max_def]

/-- A positive-probability hit at the actual one-start gate. The law and
    factor table illustrate the abstract hypotheses only. -/
def rare := exp (-(threshold 0)) / 2

theorem small : 0 < rare ∧ rare < 1 := by
  have h : -threshold 0 ≤ 0 := by norm_num [threshold, tickLogTwo]
  have hh := (Real.exp_le_exp.mpr h).trans_eq Real.exp_zero
  unfold rare
  constructor
  · positivity
  · linarith

def coin : Fin 2 → ℝ := fun i => if i = 0 then rare else 1 - rare

def surprise : Slot 2 where
  prob := coin
  pos := coin
  neg := coin
  factor := fun i => if i = 0 then exp (threshold 0) else 1 / 2
  increment := fun i => if i = 0 then threshold 0 else log (1 / 2)
  slope := 1
  resource := 0
  prob_nonneg := by intro i; unfold coin; split <;> linarith [small.1, small.2]
  total := by simp [Fin.sum_univ_two, coin]
  pos_nonneg := by intro i; unfold coin; split <;> linarith [small.1, small.2]
  pos_total := by simp [Fin.sum_univ_two, coin]
  neg_nonneg := by intro i; unfold coin; split <;> linarith [small.1, small.2]
  neg_total := by simp [Fin.sum_univ_two, coin]
  slope_nonneg := zero_le_one
  resource_nonneg := le_rfl
  signed := by simp
  upper := by
    have h : rare * exp (threshold 0) = 1/2 := by
      unfold rare
      rw [div_mul_eq_mul_div, ← Real.exp_add, neg_add_cancel, Real.exp_zero]
    simp only [Fin.sum_univ_two, coin, ↓reduceIte, one_ne_zero, h]
    linarith [small.1]
  lower := by
    have h := small
    simp [Fin.sum_univ_two, coin]
    nlinarith [mul_pos h.1 (exp_pos (threshold 0)), h.2]
  rounded := by
    intro i
    split
    · exact le_rfl
    · exact le_of_eq (Real.exp_log (by norm_num))

theorem attainable : 0 < rare ∧ Tree 0 (threshold 0) initial rare := by
  refine ⟨small.1, ?_⟩
  let q : Fin 2 → ℝ := fun i => if i = 0 then 1 else 0
  have h : ∀ i, Tree 0 (threshold 0) (initial.advance surprise i) (q i) := by
    intro i
    dsimp [q]
    split
    · rename_i hi
      apply Tree.hit
      · simp [State.advance, initial, surprise]
      · simp [State.advance, initial, surprise, hi]
    · exact Tree.miss _
  simpa [Fin.sum_univ_two, surprise, coin, q] using Tree.step surprise q h

/-- End-to-end type for the 64-attempt ceiling, from raw calibration and
the exact score ticks through all registered histories. -/
theorem bounded_job (n : Fin 64 → ℕ) (m q : ∀ t, Fin (n t) → ℝ)
    (h : ∀ t i, 0 ≤ m t i) (one : ∀ t, ∑ i, m t i ≤ 1)
    (checked : ∀ t i, Ledger 480 6 0 0 0 (q t i)) :
    ∑ t, ∑ i, m t i * q t i ≤ 1 / (2 : ℝ)^64 :=
  integer_job 480 6 n m q h one checked

theorem boundary :
    let g := gateTicks 0 + (480 : ℤ) * 53037797200000
    g = 69819562211836544 ∧ ¬ g ≤ 69819562211836543 := by
  norm_num [gateTicks]

theorem calibratedCorners (P Q : BellBox.Box) :
    P.value (BellBox.average Design.table) ≤ 10000000000 ∧
      9469622028 ≤ Q.value (BellBox.average Design.table) :=
  Design.fixed_bounds P Q

/-- Membership here always refers to the full four-cone intersection.
The coordinates are bounds on points of that set, not a converse. -/
theorem cylinder (p : ExampleRegion.Point) (τ o s : ℝ)
    (gate : ExampleRegion.gates.allows p.u p.w τ) (clock : ExampleRegion.grid.covers s o) :
    76951 ≤ p.x ∧ p.x ≤ 157736 ∧ p.h ≤ 94721^2 ∧
    1681290 ≤ o + τ ∧ o + τ ≤ 239999998192760 :=
  ⟨(ExampleRegion.axis p).1, (ExampleRegion.axis p).2, ExampleRegion.sharp_integer.1 p τ gate,
    ExampleRegion.outer p gate clock⟩

/-- The one-plan experiment instantiated at the integer increments. -/
theorem deployed (q : ℝ) (tree : Design.Run 0 0 0 q) : q ≤ 1 / (2 : ℝ)^64 := by
  have h := Design.released 0 (fun _ => 1) (fun _ _ => 1) (fun _ _ => q)
    (by intros; norm_num) (by intro; simp) (fun _ _ => tree)
  simpa using h

/-- A valid certificate of optimality for a charged prefix. -/
theorem capped_optimum {p B X U : ℝ} {qs : List PrefixCost.Rate}
    (hp : 0 ≤ p) (hx : X ≤ B) (hs : p * (B-X) = 0)
    (candidate : PrefixCost.Candidate p qs X U) :
    PrefixCost.Covers B qs U ∧ ∀ D, PrefixCost.Covers B qs D → U ≤ D :=
  PrefixCost.optimum hp candidate hx hs

/-- Each ordinal includes a zero-contribution path when never launched.
No independence between these events is required. -/
theorem capped_job {j : ℕ} (hj : 0 < j) (prob : Fin j → ℝ)
    (h : ∀ i, PrefixCost.Trial 480 ((2:ℝ)^64 * j) [] 0 1 (prob i)) :
    (∑ i, prob i) ≤ 1 / (2:ℝ)^64 := by
  have hj' : (0:ℝ) < j := by exact_mod_cast hj
  apply (le_div_iff₀ (by positivity : (0:ℝ) < 2^64)).mpr
  apply le_of_mul_le_mul_right _ hj'
  rw [mul_assoc, sum_mul]
  calc
    _ ≤ ∑ _ : Fin j, (1:ℝ) := by
      exact sum_le_sum (fun i _ => PrefixCost.one_attempt (h i) (by positivity))
    _ = _ := by simp


/-- A noise contribution of at most 10⁻⁸ nats per packet is 10⁷ ticks. -/
theorem paired (s z : ℕ → ℝ) (d : ℕ) (init : z 0 = s 0)
    (step : ∀ j, |(z (j+1) - z j) - (s (j+1) - s j)| ≤ 10000000) :
    (PairedHit.Short 240 d (PairedHit.first z (PairedHit.lowTicks-2400000000) 240)
      (PairedHit.first z (PairedHit.highTicks+2400000000) 240) →
      PairedHit.Short 240 d (PairedHit.first s PairedHit.lowTicks 240)
        (PairedHit.first s PairedHit.highTicks 240)) ∧
    (PairedHit.Short 240 d (PairedHit.first s PairedHit.lowTicks 240)
      (PairedHit.first s PairedHit.highTicks 240) →
      PairedHit.Short 240 d (PairedHit.first z (PairedHit.lowTicks+2400000000) 240)
        (PairedHit.first z (PairedHit.highTicks-2400000000) 240)) := by
  apply PairedHit.sandwich
  intro j _ last
  have h : (j : ℝ) ≤ 240 := by exact_mod_cast last
  have r := PairedHit.spread init step j
  linarith

/-- With d=25 the cut is after look 215. -/
theorem final_cut (i j : ℕ) :
    (¬ PairedHit.Short 240 25 i j) ↔
    (i ≤ 215 ∧ i+25 < j) ∨ (215 < i ∧ 240 < j) :=
  PairedHit.split 240 25 i j (by decide)

def forQueue (above : Bool) : Monitor.Test where
  q := 3909/4000
  z := if above then 9/5 else 2/5
  α := 1/13920
  zpos := by cases above <;> norm_num
  risk := by norm_num
  denom := by cases above <;> norm_num [Monitor.affine]

theorem queue_budget (upper : Fin 696 → Bool) (v : Fin 696 → ℝ)
    (evidence : ∀ i, Monitor.Tree (forQueue (upper i)) Monitor.empty (v i)) :
    ∑ i, v i ≤ 1/20 :=
  Monitor.grouped _ _ (fun _ => rfl) evidence

/-- Integer form of α z^m ≥ (q+z(1-q))^2048 for m misses.
    Lower: at most 20 misses. Upper: at least 80 misses. -/
theorem grouped_counts :
    13920 * (5:ℕ)^20 * 19727^2048 ≤ 2^20 * 20000^2048 ∧
    (2:ℕ)^21 * 20000^2048 < 13920 * 5^21 * 19727^2048 ∧
    13920 * (5:ℕ)^80 * 20364^2048 ≤ 9^80 * 20000^2048 ∧
    (9:ℕ)^79 * 20000^2048 < 13920 * 5^79 * 20364^2048 := by
  decide +kernel

#print axioms TaskPower.clip_low
#print axioms TaskPower.clip_high
#print axioms TaskPower.clip_le
#print axioms TaskPower.clip_eq
#print axioms TaskPower.local_clip
#print axioms TaskPower.affine
#print axioms TaskPower.two_bounds
#print axioms TaskPower.feasible
#print axioms TaskPower.exact_gate
#print axioms TaskPower.peak
#print axioms TaskPower.peak_gate
#print axioms TaskPower.price
#print axioms TaskPower.tangent
#print axioms TaskPower.power
#print axioms TaskPower.exact_root
#print axioms TaskPower.peak_root
#print axioms TaskPower.dual_ratio
#print axioms TaskPower.dual_zero
#print axioms TaskPower.before_sharp
#print axioms TaskPower.ratio_target
#print axioms TaskPower.below_at_1614
#print axioms TaskPower.branch_mass
#print axioms TaskPower.residual_price
#print axioms TaskPower.local_fraction
#print axioms TaskPower.signed_witness
#print axioms TaskPower.parity_split
#print axioms TaskPower.parity_room
#print axioms TaskPower.tail_room
#print axioms TaskPower.slope236
#print axioms TaskPower.obstruction236
#print axioms TaskPower.below_at_1615
#print axioms TaskPower.all_good
#print axioms TaskPower.recovery_chance
#print axioms TaskPower.recovered_mass
#print axioms TaskPower.compact_mass
#print axioms TaskPower.local_weight
#print axioms Setting.total
#print axioms Setting.budget
#print axioms Setting.upper
#print axioms Setting.equal_price
#print axioms Setting.price64
#print axioms Setting.mean
#print axioms Setting.compensated
#print axioms Setting.carry
#print axioms Setting.uniform64
#print axioms Setting.dyadic_win
#print axioms Setting.dyadic_loss
#print axioms Setting.winning_mass
#print axioms Setting.rounded_rank
#print axioms Audit.grouped
#print axioms Audit.final_settings
#print axioms Monitor.certain
#print axioms Monitor.possible
#print axioms Monitor.bounded
#print axioms Monitor.pos
#print axioms Monitor.comparison
#print axioms Monitor.update
#print axioms Monitor.one_step
#print axioms Monitor.witness
#print axioms Monitor.bound
#print axioms Monitor.adaptive
#print axioms Monitor.family
#print axioms Monitor.grouped
#print axioms Audit.queue_budget
#print axioms Audit.grouped_counts

#print axioms PairedHit.order
#print axioms PairedHit.spread
#print axioms PairedHit.shifted
#print axioms PairedHit.sandwich
#print axioms PairedHit.split
#print axioms PairedHit.both
#print axioms PairedHit.credit
#print axioms PairedHit.gates
#print axioms PairedHit.same_path
#print axioms PairedHit.excluded
#print axioms PairedHit.transported
#print axioms Audit.paired
#print axioms Audit.final_cut

#print axioms PrefixCost.tangent
#print axioms PrefixCost.optimum
#print axioms PrefixCost.uniform
#print axioms PrefixCost.calibrated
#print axioms PrefixCost.one_attempt
#print axioms PrefixCost.original_covers
#print axioms PrefixCost.first_slot
#print axioms Audit.capped_optimum
#print axioms Audit.capped_job

#print axioms Design.released
#print axioms Design.Example.first_look
#print axioms Audit.deployed
#print axioms Cone.Gates.project
#print axioms Cone.Ray.axial
#print axioms Cone.sharp
#print axioms Cone.window
#print axioms ExampleRegion.exact_height
#print axioms ExampleRegion.sharp_integer
#print axioms ExampleRegion.isolation
#print axioms ExampleRegion.spacing
#print axioms Audit.cylinder
#print axioms Design.logTwo
#print axioms Design.lookup
#print axioms Design.take_deployed
#print axioms BellBox.raw_bounds
#print axioms Design.attained
#print axioms Design.take
#print axioms Audit.calibratedCorners
#print axioms BellStop.integer_job
#print axioms Audit.bounded_job
#print axioms Audit.boundary
#print axioms Audit.joint
#print axioms Audit.family
#print axioms Audit.arithmetic
#print axioms BellStop.conservative_slope
#print axioms Audit.largest_needed
#print axioms Audit.attainable

end Audit
#print axioms BellSwitch.advance
#print axioms BellSwitch.peak
#print axioms BellSwitch.by_deadline
#print axioms BellSwitch.translate
#print axioms BellSwitch.perturb
#print axioms BellSwitch.upper
#print axioms BellSwitch.lower
#print axioms BellSwitch.gaps
#print axioms DeliveryRisk.cap_bound
#print axioms DeliveryRisk.nonneg
#print axioms DeliveryRisk.ordered
#print axioms DeliveryRisk.polynomial
#print axioms DeliveryRisk.local_step
#print axioms DeliveryRisk.comparison
#print axioms DeliveryRisk.interval
#print axioms DeliveryRisk.envelope
#print axioms DeliveryRisk.risk
#print axioms DeliveryRisk.cover
#print axioms DeliveryRisk.substep
#print axioms DeliveryRisk.pair_180
#print axioms DeliveryRisk.pair_280
#print axioms DeliveryRisk.pair_348
#print axioms DeliveryRisk.triple_396
#print axioms DeliveryRisk.three_looks
#print axioms DeliveryRisk.native_wrong
#print axioms DeliveryRisk.native_upper
#print axioms DeliveryRisk.all_comparisons
#print axioms PeakPayment.on_win
#print axioms PeakPayment.interpolated
#print axioms PeakPayment.rate_one
#print axioms PeakPayment.price_one
#print axioms PeakPayment.step_price
#print axioms PeakPayment.mixture
#print axioms PeakPayment.bound
#print axioms PeakPayment.suffix
#print axioms PeakPayment.power_move
#print axioms PeakPayment.move
#print axioms PeakPayment.interval
#print axioms PeakPayment.payment
#print axioms PeakPayment.constants
#print axioms PeakPayment.instance_payment
#print axioms PeakPayment.overlap
#print axioms PeakPayment.exclusion
