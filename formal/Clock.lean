module

public import Cone
public import Mathlib.Algebra.Order.Floor.Ring
public import Mathlib.Algebra.Order.Archimedean.Real.Basic

/-! From the pair of send and reply gates to the spatial intersection,
with an outward clock enclosure at every stopped prefix. The assumptions
on the survey, local reference frame and clocks are external. -/

@[expose] public section

noncomputable section
namespace Cone

def v : ℝ := 299792458 / 10^9

theorem vpos : 0 < v := by norm_num [v]

structure Gates where
  sa : ℝ
  sb : ℝ
  ra : ℝ
  rb : ℝ

namespace Gates

variable (g : Gates)

def A := (g.ra - g.sa) * v / 2
def B := (g.rb - g.sb) * v / 2
def L := min ((g.rb - g.sa) * v) ((g.ra - g.sb) * v)

def allows (u w τ : ℝ) : Prop :=
  u ≤ (τ - g.sa) * v ∧ w ≤ (τ - g.sb) * v ∧
  u ≤ (g.ra - τ) * v ∧ w ≤ (g.rb - τ) * v

/-- A common event time exists precisely when both spheres and both
cross-cone constraints hold. No independent choice of four times. -/
theorem project (u w : ℝ) :
    (∃ τ, g.allows u w τ) ↔ (u ≤ g.A ∧ w ≤ g.B ∧ u + w ≤ g.L) := by
  unfold A B L
  constructor
  · rintro ⟨τ, a, b, c, d⟩
    refine ⟨?_, ?_, le_min ?_ ?_⟩ <;> linarith
  · rintro ⟨a, b, h⟩
    have c := h.trans (min_le_left _ _)
    have d := h.trans (min_le_right _ _)
    let T := max (g.sa * v + u) (g.sb * v + w)
    have lo : g.sa * v + u ≤ T := le_max_left _ _
    have hi : g.sb * v + w ≤ T := le_max_right _ _
    have ea : T ≤ g.ra * v - u := max_le (by linarith) (by linarith)
    have eb : T ≤ g.rb * v - w := max_le (by linarith) (by linarith)
    have ht : T / v * v = T := div_mul_cancel₀ _ vpos.ne'
    refine ⟨T / v, ?_, ?_, ?_, ?_⟩ <;> linarith only [lo, hi, ea, eb, ht]

def first (d : ℝ) := max (max g.sa g.sb) ((g.sa + g.sb + d / v) / 2)
def last (d : ℝ) := min (min g.ra g.rb) ((g.ra + g.rb - d / v) / 2)

theorem times {d e τ : ℝ} (p : Ray d e g.A g.B g.L) (ht : g.allows p.u p.w τ) :
    g.first d ≤ τ ∧ τ ≤ g.last d := by
  obtain ⟨a, b, c, f⟩ := ht
  have h := p.survey.1.trans p.path
  have s : d / v ≤ 2 * τ - g.sa - g.sb := (div_le_iff₀ vpos).mpr (by linarith)
  have t : d / v ≤ g.ra + g.rb - 2 * τ := (div_le_iff₀ vpos).mpr (by linarith)
  refine ⟨max_le (max_le ?_ ?_) (by linarith), le_min (le_min ?_ ?_) (by linarith)⟩ <;>
    apply le_of_mul_le_mul_right _ vpos <;> linarith [p.uPos, p.wPos]

/-- The measurement interval stays outside both forbidden cones. -/
theorem separate {beginning ending sep distance time : ℝ}
    (lo : beginning ≤ time) (hi : time ≤ ending) (survey : sep ≤ distance)
    (guard : max (max 0 (ending - g.sb)) (g.rb - beginning) * v < sep) :
    (time - g.sb) * v < distance ∧ (g.rb - time) * v < distance := by
  have h := guard.trans_le survey
  have a := (le_max_right (0 : ℝ) (ending - g.sb)).trans (le_max_left _ (g.rb - beginning))
  have b := le_max_right (max 0 (ending - g.sb)) (g.rb - beginning)
  exact ⟨lt_of_le_of_lt (mul_le_mul_of_nonneg_right ((sub_le_sub_right hi _).trans a)
      vpos.le) h,
    lt_of_le_of_lt (mul_le_mul_of_nonneg_right ((sub_le_sub_left lo _).trans b) vpos.le) h⟩

end Gates

structure Clock where
  epoch : ℝ
  offset : ℝ
  drift : ℝ
  span : ℝ
  slow : 0 ≤ drift
  fast : drift ≤ 1

def Clock.covers (c : Clock) (elapsed origin : ℝ) : Prop :=
  0 ≤ elapsed ∧ elapsed ≤ c.span ∧
  c.epoch - c.offset + elapsed * (1 - c.drift) ≤ origin ∧
  origin ≤ c.epoch + c.offset + elapsed * (1 + c.drift)

/-- The nominal time of any scored slot can range over the entire prefix.
Do not charge the last slot's drift to the first one. -/
theorem window {d e τ elapsed origin : ℝ} {g : Gates} {c : Clock}
    (p : Ray d e g.A g.B g.L) (localTime : g.allows p.u p.w τ)
    (grid : c.covers elapsed origin) :
    (⌊c.epoch - c.offset + g.first d⌋ : ℤ) ≤ (origin + τ : ℝ) ∧
    origin + τ ≤ (⌈c.epoch + c.offset + c.span * (1 + c.drift) + g.last d⌉ : ℤ) := by
  obtain ⟨h₁, h₂⟩ := g.times p localTime
  obtain ⟨a, b, f, l⟩ := grid
  have u := mul_nonneg a (sub_nonneg.mpr c.fast)
  have w := mul_le_mul_of_nonneg_right b (add_nonneg zero_le_one c.slow)
  exact ⟨(Int.floor_le _).trans (by linarith), le_trans (by linarith) (Int.le_ceil _)⟩

/-- The stronger station rule spans sync through the last gate. -/
theorem disjoint {period drift stop start next : ℝ}
    (margin : stop < period * (1 - drift))
    (spacing : period * (1 - drift) ≤ next - start) : start + stop < next := by
  linarith

end Cone
