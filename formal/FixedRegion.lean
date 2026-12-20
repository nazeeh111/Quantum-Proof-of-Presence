module

public import Clock

/-! A concrete survey and grid. The equality is for the envelope of all
geometries allowed by the interval data. No survey truth is inferred. -/

@[expose] public section

noncomputable section
namespace ExampleRegion
open Cone

def gates : Gates := ⟨1289500, 1427300, 2341800, 2209500⟩

abbrev Point := Ray 194200 196000 gates.A gates.B gates.L

def grid : Clock :=
  ⟨0, 1000, 1 / 10^9, (60000000 - 1) * 4000000, by norm_num, by norm_num⟩

def radius2 : ℝ :=
  33836724182474648716665114499154511189273980991 /
  3771364000000000000000000000000000000

def fromB : ℝ := 134198746935338674742753 / 1942000000000000000

set_option maxHeartbeats 2000000 in
theorem exact_height :
    IsGreatest {h : ℝ | ∃ (p : Point) (τ : ℝ), gates.allows p.u p.w τ ∧ p.h = h}
      radius2 := by
  have ceiling : Upper 194200 (min gates.A gates.B) gates.L fromB radius2 := by
    norm_num [Upper, Gates.A, Gates.B, Gates.L, gates, min_def, v, fromB, radius2]
  have attained : Lower 194200 gates.A gates.B gates.L (194200 - fromB) radius2 := by
    norm_num [Lower, Gates.A, Gates.B, Gates.L, gates, min_def, v, fromB, radius2]
  have best := sharp (e := 196000) (by norm_num) (by norm_num)
    (by norm_num [Gates.A, gates, v]) (by norm_num [Gates.B, gates, v])
    (by norm_num [Gates.L, gates, v, min_def]) ceiling attained
  obtain ⟨p, hp⟩ := best.1
  obtain ⟨τ, hτ⟩ := (gates.project p.u p.w).mpr ⟨p.capA, p.capB, p.length⟩
  refine ⟨⟨p, τ, hτ, hp⟩, ?_⟩
  rintro h ⟨q, t, _, he⟩
  exact best.2 ⟨q, he⟩

/-- A cylinder of radius 94720 mm would omit an admissible point. -/
theorem millimetre : 94720^2 < radius2 ∧ radius2 ≤ 94721^2 := by
  norm_num [radius2]

theorem sharp_integer :
    (∀ (p : Point) (τ : ℝ), gates.allows p.u p.w τ → p.h ≤ 94721^2) ∧
    (∃ (p : Point) (τ : ℝ), gates.allows p.u p.w τ ∧ 94720^2 < p.h) := by
  obtain ⟨⟨q, t, ht, he⟩, bound⟩ := exact_height
  constructor
  · intro p τ h
    exact (bound (show p.h ∈ {h : ℝ | ∃ (w : Point) (s : ℝ),
      gates.allows w.u w.w s ∧ w.h = h} from ⟨p, τ, h, rfl⟩)).trans millimetre.2
  · exact ⟨q, t, ht, he.symm ▸ millimetre.1⟩

theorem axis (p : Point) : 76951 ≤ p.x ∧ p.x ≤ 157736 := by
  refine ⟨le_trans ?_ p.axial.1, le_trans p.axial.2 ?_⟩ <;>
    norm_num [Gates.A, Gates.B, Gates.L, gates, v, max_def, min_def]

theorem outer (p : Point) {τ origin elapsed : ℝ} (allowed : gates.allows p.u p.w τ)
    (slot : grid.covers elapsed origin) :
    1681290 ≤ origin + τ ∧ origin + τ ≤ 239999998192760 := by
  have h := window p allowed slot
  have left : ⌊grid.epoch - grid.offset + gates.first 194200⌋ = (1681290 : ℤ) := by
    rw [Int.floor_eq_iff]
    norm_num [grid, Gates.first, gates, v, max_def]
  have right : ⌈grid.epoch + grid.offset + grid.span * (1 + grid.drift) +
      gates.last 194200⌉ = (239999998192760 : ℤ) := by
    rw [Int.ceil_eq_iff]
    norm_num [grid, Gates.last, gates, v, min_def]
  rw [left, right] at h
  norm_num at h
  exact h

theorem isolation (time dist : ℝ) (beginning : 1737600 ≤ time) (ending : time ≤ 1875400)
    (survey : 191300 ≤ dist) :
    (time - gates.sb) * v < dist ∧ (gates.rb - time) * v < dist :=
  gates.separate beginning ending survey (by norm_num [gates, v, max_def])

theorem spacing {start next : ℝ}
    (ticks : 4000000 * (1 - grid.drift) ≤ next - start) :
    start + 2341800 < next := disjoint (by norm_num [grid]) ticks

end ExampleRegion
