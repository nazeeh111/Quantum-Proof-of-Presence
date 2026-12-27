module

public import BellStop

/-!
Bell prefix comparisons and an optional switch to a final settings tree.

The prefix lemma is deterministic. The decision recursion below is for
honest power only. Its terminals bound an option including any debit and
rounding. An additive loss on a selected terminal is paid only once.
-/

@[expose] public section
noncomputable section
namespace BellSwitch

/-- One advance with the original predictor and a common pathwise allowance.
The reference has read the head and the as yet unobserved tail. -/
theorem advance {b gate baseline improved head next tail c c' r d : ℤ}
    (gain : head ≤ next)
    (limit : tail ≤ d * r)
    (credit : d * r ≤ improved - baseline + b * (c - c'))
    (cross : gate ≤ baseline + head + tail - b * c) :
    gate ≤ improved + next - b * c' := by
  linarith

theorem peak {a b c d gap : ℤ}
    (first : c + gap ≤ a) (second : d + gap ≤ b) :
    max c d + gap ≤ max a b := by
  rcases le_total c d with h | h
  · rw [max_eq_right h]
    exact le_trans second (le_max_right _ _)
  · rw [max_eq_left h]
    exact le_trans first (le_max_left _ _)

/-- Only the completed score may accept. This is an inclusion on one
shared acquisition, even if the two issuing times are different. -/
theorem by_deadline {old new : ℕ → Prop} {n : ℕ}
    (h : ∀ i, i ≤ n → old i → ∃ j, j ≤ i ∧ new j)
    (hit : ∃ i, i ≤ n ∧ old i) : ∃ j, j ≤ n ∧ new j := by
  obtain ⟨i, hi, x⟩ := hit
  obtain ⟨j, hj, y⟩ := h i hi x
  exact ⟨j, le_trans hj hi, y⟩

abbrev Values := ℕ → ℕ → ℝ

def step (p w l : ℝ) : ℝ := p*w + (1-p)*l

/-- A history may stop, branch on a Bell win or loss, or reveal extra
classical information. All histories have the same next win law. -/
inductive Decision (p : ℝ) (reward : Values) : ℕ → ℕ → ℝ → Prop where
  | take {n j : ℕ} {v : ℝ} (h : v ≤ reward n j) : Decision p reward n j v
  | play {n j : ℕ} {v w : ℝ}
      (win : Decision p reward n j v) (lose : Decision p reward n (j+1) w) :
      Decision p reward (n+1) j (step p v w)
  | reveal {n j : ℕ} {q v w : ℝ}
      (lo : 0 ≤ q) (hi : q ≤ 1)
      (left : Decision p reward n j v) (right : Decision p reward n j w) :
      Decision p reward n j (step q v w)

/-- Weights sum to one, so two child bounds of the same precision do
not double the error. -/
theorem translate {p a b c d e : ℝ} (lo : 0 ≤ p) (hi : p ≤ 1)
    (left : a ≤ c + e) (right : b ≤ d + e) :
    step p a b ≤ step p c d + e := by
  have h₁ := mul_le_mul_of_nonneg_left left lo
  have h₂ := mul_le_mul_of_nonneg_left right (sub_nonneg.mpr hi)
  unfold step
  linarith

theorem perturb {p q a b e : ℝ}
    (ha : 0 ≤ a) (hA : a ≤ 1) (hb : 0 ≤ b) (hB : b ≤ 1)
    (err : |p-q| ≤ e) : |step p a b - step q a b| ≤ e := by
  have diff : |a-b| ≤ (1:ℝ) := by
    rw [abs_le]
    constructor <;> linarith
  rw [show step p a b - step q a b = (p-q)*(a-b) by unfold step; ring, abs_mul]
  exact (mul_le_mul_of_nonneg_left diff (abs_nonneg _)).trans (by simpa using err)

/-- A terminal relaxation of size epsilon can be used at many nodes but
enters the root bound just once. Per-step errors can accumulate. -/
theorem upper {p e δ : ℝ} {reward u : Values}
    (lo : 0 ≤ p) (hi : p ≤ 1) (error : 0 ≤ δ)
    (atLeaf : ∀ n j, reward n j ≤ u n j + e)
    (atStep : ∀ n j, step p (u n j) (u n (j+1)) ≤ u (n+1) j + δ)
    {n j : ℕ} {v : ℝ} (tree : Decision p reward n j v) :
    v ≤ u n j + (e + n * δ) := by
  induction tree with
  | @take n j v h =>
    have h₁ := mul_nonneg (Nat.cast_nonneg (α := ℝ) n) error
    linarith [atLeaf n j]
  | @play n j v w win lose ih₁ ih₂ =>
    have h := translate lo hi ih₁ ih₂
    rw [Nat.cast_succ]
    linarith [atStep n j]
  | @reveal n j q v w a b left right ih₁ ih₂ =>
    have h := translate a b ih₁ ih₂
    rw [show step q (u n j) (u n j) = u n j by unfold step; ring] at h
    exact h

/-- Any subsolution with attained terminal rewards can be implemented by
choosing a stopping or a continuation action at each node. -/
theorem lower {p : ℝ} {reward u : Values}
    (lo : 0 ≤ p) (hi : p ≤ 1)
    (last : ∀ j, u 0 j ≤ reward 0 j)
    (action : ∀ n j, u (n+1) j ≤ reward (n+1) j ∨
                     u (n+1) j ≤ step p (u n j) (u n (j+1)))
    (n j : ℕ) : ∃ v, Decision p reward n j v ∧ u n j ≤ v := by
  induction n generalizing j with
  | zero => exact ⟨reward 0 j, Decision.take le_rfl, last j⟩
  | succ n ih =>
    rcases action n j with hit | cont
    · exact ⟨reward (n+1) j, Decision.take le_rfl, hit⟩
    · obtain ⟨v, t, hv⟩ := ih j
      obtain ⟨w, s, hw⟩ := ih (j+1)
      refine ⟨step p v w, Decision.play t s, le_trans cont ?_⟩
      exact add_le_add (mul_le_mul_of_nonneg_left hv lo)
        (mul_le_mul_of_nonneg_left hw (sub_nonneg.mpr hi))

/-- Only arithmetic for the two reported deadline separations. The outer
enclosures are produced by the standalone numerical computation. -/
theorem gaps {a b c d e f g : ℤ}
    (ha : a ≤ 977130535935) (hb : 977262992171 ≤ b)
    (hc : c ≤ 977224464524) (hd : d ≤ 976643483420)
    (he : e ≤ 977224186925) (hf : f ≤ 973214478046)
    (hg : 977279012966 ≤ g) :
    a < 977250000000 ∧ 977250000000 ≤ b ∧
    max (max c d) (max e f) < 977250000000 ∧ 977250000000 ≤ g := by
  simp only [max_lt_iff]
  omega

end BellSwitch
