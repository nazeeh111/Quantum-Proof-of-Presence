module

public import BellStop

/-!
A finite experiment with a predictable linear bound and a pointwise cap.
A price and a feasible allocation certify the maximum over a prefix.
All products below are multipliers, rather than their logarithms.
-/

@[expose] public section
noncomputable section
namespace PrefixCost
open Real Finset

structure Rate where
  c : ℝ
  m : ℝ
  slope : 0 ≤ c
  cap : 1 ≤ m

def Rate.upper (q : Rate) (x : ℝ) := min q.m (1 + q.c * x)

theorem Rate.one {q : Rate} {x : ℝ} (hx : 0 ≤ x) : 1 ≤ q.upper x := by
  exact le_min q.cap (le_add_of_nonneg_right (mul_nonneg q.slope hx))

/-- Conditions at a proposed allocation. No resource beyond the saturation point. -/
structure Support (p : ℝ) (q : Rate) (x : ℝ) : Prop where
  nonneg : 0 ≤ x
  inside : 1 + q.c * x ≤ q.m
  left : p * (1 + q.c * x) ≤ q.c ∨ x = 0
  right : q.c ≤ p * (1 + q.c * x) ∨ 1 + q.c * x = q.m

theorem tangent {q : Rate} {p x : ℝ} (hp : 0 ≤ p) (s : Support p q x)
    (y : ℝ) (hy : 0 ≤ y) :
    q.upper y ≤ q.upper x * exp (p * (y - x)) := by
  have h : q.upper x = 1 + q.c * x := min_eq_right s.inside
  have a : 0 ≤ q.upper x := le_trans zero_le_one (Rate.one s.nonneg)
  have b : q.upper y ≤ q.upper x + p * q.upper x * (y - x) := by
    rcases le_total x y with hxy|hyx
    · rcases s.right with h1|h2
      · have k := mul_le_mul_of_nonneg_right h1 (sub_nonneg.mpr hxy)
        apply le_trans (min_le_right q.m (1 + q.c * y))
        rw [h]
        linarith
      · have k := mul_nonneg (mul_nonneg hp a) (sub_nonneg.mpr hxy)
        exact (min_le_left _ _).trans (by rw [← h2, ← h]; exact le_add_of_nonneg_right k)
    · rcases s.left with h1|h2
      · have k := mul_le_mul_of_nonpos_right h1 (sub_nonpos.mpr hyx)
        apply le_trans (min_le_right q.m (1 + q.c * y))
        rw [h]
        linarith
      · have k : y = x := by linarith
        simp [k]
  apply b.trans
  calc
    _ = q.upper x * (p * (y-x) + 1) := by ring
    _ ≤ _ := mul_le_mul_of_nonneg_left (Real.add_one_le_exp _) a

/-- Arbitrary nonnegative expenditure, newest trial first. -/
inductive Allocation : List Rate → ℝ → ℝ → Prop where
  | empty : Allocation [] 0 1
  | add {qs b d} (q : Rate) (r : ℝ) (hr : 0 ≤ r) (past : Allocation qs b d) :
      Allocation (q :: qs) (b + r) (d * q.upper r)

def Covers (B : ℝ) (qs : List Rate) (D : ℝ) : Prop :=
  ∀ ⦃b d⦄, Allocation qs b d → b ≤ B → d ≤ D

/-- Certificate using the same marginal price p throughout this prefix. -/
inductive Candidate (p : ℝ) : List Rate → ℝ → ℝ → Prop where
  | empty : Candidate p [] 0 1
  | add {qs b d q x} (s : Support p q x) (past : Candidate p qs b d) :
      Candidate p (q :: qs) (b + x) (d * q.upper x)

theorem feasible {qs x u p} (c : Candidate p qs x u) : Allocation qs x u := by
  induction c with
  | empty => exact .empty
  | add s _ ih => exact .add _ _ s.nonneg ih

theorem nonneg {qs x u} (a : Allocation qs x u) : 0 ≤ u := by
  induction a with
  | empty => exact zero_le_one
  | add _ _ h _ ih => exact mul_nonneg ih (le_trans zero_le_one (Rate.one h))

theorem bound {qs x u p} (h : 0 ≤ p) (c : Candidate p qs x u)
    {b v} (a : Allocation qs b v) : v ≤ u * exp (p * (b - x)) := by
  induction c generalizing b v with
  | empty =>
    cases a
    simp
  | @add qs z d q r s prev ih =>
    cases a with
    | @add _ w D _ y hy past =>
      calc
        D * q.upper y ≤ (d * exp (p * (w - z))) * (q.upper r * exp (p * (y - r))) :=
          mul_le_mul (ih past) (tangent h s y hy)
            (le_trans zero_le_one (Rate.one hy))
            (mul_nonneg (nonneg (feasible prev)) (exp_pos _).le)
        _ = d * q.upper r * exp (p * ((w + y) - (z + r))) := by
          rw [show p * ((w + y) - (z + r)) = p * (w - z) + p * (y - r) by ring,
            Real.exp_add]
          ring

theorem optimum {qs x u p B} (h : 0 ≤ p) (c : Candidate p qs x u)
    (budget : x ≤ B) (slack : p * (B - x) = 0) :
    Covers B qs u ∧ ∀ D, Covers B qs D → u ≤ D := by
  refine ⟨?_,fun _ g => g (feasible c) budget⟩
  intro b v a hb
  apply (bound h c a).trans
  have k : p * (b - x) ≤ 0 := (mul_le_mul_of_nonneg_left
      (sub_le_sub hb (le_refl x)) h).trans_eq slack
  exact (mul_le_of_le_one_right (nonneg (feasible c)) (Real.exp_le_one_iff.mpr k))

/-- Every charged prefix includes the uniform comparison allocation B/n as
    soon as the used length times that rate is within B. -/
theorem uniform (qs : List Rate) {B r D : ℝ} (hr : 0 ≤ r)
    (length : qs.length * r ≤ B) (covers : Covers B qs D) :
    (qs.map fun q => q.upper r).prod ≤ D := by
  have a : Allocation qs (qs.length * r) (qs.map fun q => q.upper r).prod := by
    clear covers length
    induction qs with
    | nil => simpa using Allocation.empty
    | cons q qs ih =>
      simpa [Nat.cast_add, add_mul, mul_add, mul_comm] using Allocation.add q r hr ih
  exact covers a length

/-- Signed calibration and a genuine pointwise cap imply the capped mean. -/
theorem calibrated {n : ℕ} (a : BellStop.Slot n) {q : Rate}
    (hc : q.c = a.slope) (hm : ∀ i, a.factor i ≤ q.m) :
    ∑ i, a.prob i * exp (a.increment i) ≤ q.upper a.resource := by
  have h : 0 ≤ 1 + a.resource := by linarith [a.resource_nonneg]
  apply le_trans (b := ∑ i, a.prob i * a.factor i)
  · exact sum_le_sum fun i _ => mul_le_mul_of_nonneg_left (a.rounded i) (a.prob_nonneg i)
  refine le_min ?_ ?_
  · calc
      _ ≤ ∑ i, a.prob i * q.m :=
        sum_le_sum fun i _ => mul_le_mul_of_nonneg_left (hm i) (a.prob_nonneg i)
      _ = q.m := by rw [← sum_mul,a.total,one_mul]
  · calc
      _ = (1+a.resource) * (∑ i, a.pos i * a.factor i) -
          a.resource * (∑ i, a.neg i * a.factor i) := by
        rw [mul_sum,mul_sum,← sum_sub_distrib]
        apply sum_congr rfl
        intro i _
        rw [a.signed]
        ring
      _ ≤ (1+a.resource) * 1 - a.resource * (1-a.slope) :=
        sub_le_sub (mul_le_mul_of_nonneg_left a.upper h)
          (mul_le_mul_of_nonneg_left a.lower a.resource_nonneg)
      _ = 1 + q.c * a.resource := by rw [hc]; ring

/-- Conditional branch laws may change at every node. The next price is
    unrestricted: only the reported multiplier cover matters at a hit. -/
inductive Trial (B K : ℝ) : List Rate → ℝ → ℝ → ℝ → Prop where
  | miss (qs b V) : Trial B K qs b V 0
  | hit {qs b V D} (funded : b ≤ B) (upper : Covers B qs D) (gate : K * D ≤ V) :
      Trial B K qs b V 1
  | reveal {qs b V} {n : ℕ} (p q : Fin n → ℝ) (hp : ∀ i, 0 ≤ p i)
      (total : ∑ i, p i = 1) (rest : ∀ i, Trial B K qs b V (q i)) :
      Trial B K qs b V (∑ i, p i * q i)
  | next {qs b V} {n : ℕ} (s : Rate) (r : ℝ) (p f q : Fin n → ℝ)
      (hr : 0 ≤ r) (hp : ∀ i, 0 ≤ p i) (total : ∑ i, p i = 1)
      (hf : ∀ i, 0 ≤ f i) (mean : ∑ i, p i * f i ≤ s.upper r)
      (rest : ∀ i, Trial B K (s :: qs) (b+r) (V * f i) (q i)) :
      Trial B K qs b V (∑ i, p i * q i)

theorem joint {B K : ℝ} {qs : List Rate} {b V q d : ℝ}
    (tree : Trial B K qs b V q) (hK : 0 ≤ K) (hV : 0 ≤ V)
    (a : Allocation qs b d) : q * K * d ≤ V := by
  induction tree generalizing d with
  | miss => simpa using hV
  | hit funded upper gate =>
    rw [one_mul]
    exact (mul_le_mul_of_nonneg_left (upper a funded) hK).trans gate
  | @reveal qs b V n p q hp total _ ih =>
    rw [sum_mul,sum_mul]
    calc
      _ ≤ ∑ i, p i * V := by
        apply sum_le_sum
        intro i _
        simpa only [mul_assoc] using (mul_le_mul_of_nonneg_left (ih i hV a) (hp i))
      _ = V := by rw [← sum_mul,total,one_mul]
  | @next qs b V n s r p f q hr hp _ hf mean _ ih =>
    have hpos : 0 < s.upper r := lt_of_lt_of_le zero_lt_one (Rate.one hr)
    apply le_of_mul_le_mul_right _ hpos
    rw [sum_mul,sum_mul,sum_mul]
    calc
      _ ≤ ∑ i, p i * (V * f i) := by
        apply sum_le_sum
        intro i _
        have t := ih i (mul_nonneg hV (hf i)) (Allocation.add s r hr a)
        simpa only [mul_assoc] using (mul_le_mul_of_nonneg_left t (hp i))
      _ = V * (∑ i, p i * f i) := by
        rw [mul_sum]
        exact sum_congr rfl (fun i _ => by ring)
      _ ≤ _ := mul_le_mul_of_nonneg_left mean hV

theorem one_attempt {B K q : ℝ} (trial : Trial B K [] 0 1 q) (hK : 0 ≤ K) :
    q * K ≤ 1 := by
  simpa using joint trial hK zero_le_one Allocation.empty


theorem peak_bound {qs b d C} (a : Allocation qs b d)
    (peak : ∀ q ∈ qs, q.c ≤ C) : d ≤ exp (C * b) := by
  induction a with
  | empty => simp
  | @add qs b d q r hr past ih =>
    have h : q.upper r ≤ exp (C * r) := by
      apply le_trans (min_le_right q.m (1+q.c*r))
      rw [add_comm]
      exact (add_le_add_left (mul_le_mul_of_nonneg_right (peak q (by simp)) hr) 1).trans
        (Real.add_one_le_exp _)
    rw [mul_add, Real.exp_add]
    exact mul_le_mul (ih (fun z hz => peak z (List.mem_cons_of_mem _ hz))) h
      (le_trans zero_le_one (Rate.one hr)) (exp_pos _).le

theorem original_covers {B C : ℝ} {qs : List Rate}
    (hc : 0 ≤ C) (peak : ∀ q ∈ qs, q.c ≤ C) :
    Covers B qs (exp (C * B)) := by
  intro b d a hb
  exact (peak_bound a peak).trans (Real.exp_le_exp.mpr (mul_le_mul_of_nonneg_left hb hc))

/-- The cap cannot justify replacing a whole-path constraint by its prorated part. -/
theorem first_slot : ∃ q : Rate, ¬ Covers 1 [q] (3/2) := by
  let q : Rate := ⟨1,2,by norm_num,by norm_num⟩
  refine ⟨q, ?_⟩
  intro h
  have ha := Allocation.add q 1 zero_le_one Allocation.empty
  have hbad := h ha (by norm_num)
  norm_num [q, Rate.upper, min_def] at hbad

end PrefixCost
