module

public import Mathlib.Analysis.Real.Sqrt
public import Mathlib.Order.Bounds.Defs
public import Mathlib.Tactic.Convert
public import Mathlib.Tactic.NormNum
public import Mathlib.Tactic.Linarith
public import Mathlib.Tactic.Positivity
public import Mathlib.Tactic.Ring

/-! A sharp bound on the squared transverse distance inside the two
spheres and the shorter prolate ellipsoid. All lengths are in mm.
The certificate uses only rational polynomial inequalities. -/

@[expose] public section

noncomputable section
namespace Cone

/-- A ray is a point in the projected intersection. D can vary over the
survey interval. h denotes the square of the transverse distance.
u and w are the two nonnegative distances. -/
structure Ray (d e A B L : ℝ) where
  D : ℝ
  x : ℝ
  h : ℝ
  u : ℝ
  w : ℝ
  dPos : 0 < d
  survey : d ≤ D ∧ D ≤ e
  hPos : 0 ≤ h
  uPos : 0 ≤ u
  wPos : 0 ≤ w
  first : u^2 = x^2 + h
  second : w^2 = (D - x)^2 + h
  capA : u ≤ A
  capB : w ≤ B
  length : u + w ≤ L

variable {d e A B L : ℝ}

namespace Ray

def swap (p : Ray d e A B L) : Ray d e B A L where
  D := p.D
  x := p.D - p.x
  h := p.h
  u := p.w
  w := p.u
  dPos := p.dPos
  survey := p.survey
  hPos := p.hPos
  uPos := p.wPos
  wPos := p.uPos
  first := p.second
  second := by rw [sub_sub_cancel]; exact p.first
  capA := p.capB
  capB := p.capA
  length := by rw [add_comm]; exact p.length

theorem legs (p : Ray d e A B L) :
    -p.u ≤ p.x ∧ p.x ≤ p.u ∧ -p.w ≤ p.D - p.x ∧ p.D - p.x ≤ p.w := by
  have ha : |p.x| ≤ p.u := by
    apply le_of_sq_le_sq _ p.uPos
    rw [sq_abs, p.first]
    exact le_add_of_nonneg_right p.hPos
  have hb : |p.D - p.x| ≤ p.w := by
    apply le_of_sq_le_sq _ p.wPos
    rw [sq_abs, p.second]
    exact le_add_of_nonneg_right p.hPos
  exact ⟨(abs_le.mp ha).1, (abs_le.mp ha).2, abs_le.mp hb⟩

theorem axial (p : Ray d e A B L) :
    max (max (-A) (d - B)) ((d - L) / 2) ≤ p.x ∧
    p.x ≤ min (min A (e + B)) ((e + L) / 2) := by
  obtain ⟨a, b, c, f⟩ := p.legs
  refine ⟨max_le (max_le ?_ ?_) ?_, le_min (le_min ?_ ?_) ?_⟩ <;>
    linarith [p.capA, p.capB, p.survey.1, p.survey.2, p.length]

theorem path (p : Ray d e A B L) : p.D ≤ p.u + p.w := by
  linarith [p.legs.2.1, p.legs.2.2.2]

theorem first_cap (p : Ray d e A B L) : p.x^2 + p.h ≤ A^2 := by
  rw [← p.first]
  exact pow_le_pow_left₀ p.uPos p.capA _

/-- This factored identity also covers the degenerate ellipse L = D. -/
theorem ellipse (p : Ray d e A B L) :
    4 * L^2 * p.h ≤ (L^2 - p.D^2) * (L^2 - (p.D - 2*p.x)^2) := by
  have h₁ : (p.u + p.w)^2 ≤ L^2 :=
    pow_le_pow_left₀ (add_nonneg p.uPos p.wPos) p.length _
  have h₂ : (p.u - p.w)^2 ≤ L^2 := by
    nlinarith only [h₁, mul_nonneg p.uPos p.wPos]
  have h : 0 ≤ (L^2 - (p.u + p.w)^2) * (L^2 - (p.u - p.w)^2) :=
    mul_nonneg (sub_nonneg.mpr h₁) (sub_nonneg.mpr h₂)
  have expand : (L^2 - (p.u + p.w)^2) * (L^2 - (p.u - p.w)^2) =
      (L^2 - p.u^2 - p.w^2)^2 - 4 * p.u^2 * p.w^2 := by ring
  apply sub_nonneg.mp
  convert h using 1
  rw [expand, p.first, p.second]
  ring

theorem ellipsoid_cap (p : Ray d e A B L) {z : ℝ}
    (hz : 0 ≤ z) (hz' : z ≤ p.D - 2*p.x) :
    4 * L^2 * p.h ≤ (L^2 - d^2) * (L^2 - z^2) := by
  have hp := p.dPos.le.trans p.survey.1
  have hL := p.path.trans p.length
  have h₁ := pow_le_pow_left₀ hp hL 2
  have h₂ := pow_le_pow_left₀ p.dPos.le p.survey.1 2
  refine p.ellipse.trans ?_
  calc
    _ ≤ (L^2 - p.D^2) * (L^2 - z^2) :=
      mul_le_mul_of_nonneg_left (sub_le_sub_left (pow_le_pow_left₀ hz hz' _) _)
        (sub_nonneg.mpr h₁)
    _ ≤ _ := by
      have h : z ≤ L := by linarith [p.legs.1, p.legs.2.2.2, p.length]
      exact mul_le_mul_of_nonneg_right (sub_le_sub_left h₂ _)
        (sub_nonneg.mpr (pow_le_pow_left₀ hz h _))

theorem minor (p : Ray d e A B L) : 4 * p.h ≤ L^2 - d^2 := by
  have hp := p.dPos.trans_le (p.survey.1.trans (p.path.trans p.length))
  have h₁ := sub_nonneg.mpr (pow_le_pow_left₀ (p.dPos.le.trans p.survey.1)
    (p.path.trans p.length) 2)
  have h₂ := pow_le_pow_left₀ p.dPos.le p.survey.1 2
  apply le_of_mul_le_mul_left _ (pow_pos hp 2)
  calc
    _ = 4 * L^2 * p.h := by ring
    _ ≤ _ := p.ellipse
    _ ≤ (L^2 - p.D^2) * L^2 :=
      mul_le_mul_of_nonneg_left (sub_le_self _ (sq_nonneg _)) h₁
    _ ≤ _ := by nlinarith only [mul_le_mul_of_nonneg_left h₂ (sq_nonneg L)]

end Ray

/-- t is measured from the station with the smaller sphere, toward the other.
One of three support inequalities bounds the height of every point. -/
def Upper (d k L t g : ℝ) : Prop :=
  k^2 ≤ g ∨ L^2 - d^2 ≤ 4*g ∨
    (0 ≤ 2*t ∧ 2*t ≤ d ∧ k^2 - t^2 ≤ g ∧
     (L^2 - d^2) * (L^2 - (d - 2*t)^2) ≤ 4 * L^2 * g)

theorem half {t g : ℝ} (p : Ray d e A B L) (cert : Upper d A L t g) : p.h ≤ g := by
  rcases cert with h | h | ⟨ht, hd, hs, he⟩
  · linarith [p.first_cap, sq_nonneg p.x]
  · linarith [p.minor]
  rcases le_total t p.x with h | h
  · linarith [p.first_cap, pow_le_pow_left₀ (by linarith : 0 ≤ t) h 2]
  · have hp := p.dPos.trans_le (p.survey.1.trans (p.path.trans p.length))
    have h₁ := p.ellipsoid_cap (sub_nonneg.mpr hd) (by linarith [p.survey.1])
    exact le_of_mul_le_mul_left (h₁.trans he) (by positivity)

theorem height {t g : ℝ} (p : Ray d e A B L) (cert : Upper d (min A B) L t g) :
    p.h ≤ g := by
  rcases le_total A B with h | h
  · rw [min_eq_left h] at cert
    exact half p cert
  · rw [min_eq_right h] at cert
    exact half p.swap cert

/-- Polynomial feasibility of a witness at separation d. -/
def Lower (d A B L x g : ℝ) : Prop :=
  let u := x^2 + g
  let w := (d - x)^2 + g
  0 ≤ g ∧ u ≤ A^2 ∧ w ≤ B^2 ∧ 0 ≤ L^2 - u - w ∧ 4*u*w ≤ (L^2 - u - w)^2

theorem witness {x g : ℝ} (hd : 0 < d) (hs : d ≤ e) (ha : 0 ≤ A) (hb : 0 ≤ B)
    (hl : 0 ≤ L) (cert : Lower d A B L x g) : ∃ p : Ray d e A B L, p.h = g := by
  rcases cert with ⟨hg, hu, hw, hn, h⟩
  let u := Real.sqrt (x^2 + g)
  let w := Real.sqrt ((d-x)^2 + g)
  have u2 : u^2 = x^2 + g := Real.sq_sqrt (by positivity)
  have w2 : w^2 = (d-x)^2 + g := Real.sq_sqrt (by positivity)
  have us : u ≤ A := le_of_sq_le_sq (u2.le.trans hu) ha
  have ws : w ≤ B := le_of_sq_le_sq (w2.le.trans hw) hb
  have gap : 2*u*w ≤ L^2 - (x^2 + g) - ((d-x)^2 + g) := by
    apply le_of_sq_le_sq _ hn
    rw [mul_pow, mul_pow, u2, w2]
    norm_num
    exact h
  have total : u + w ≤ L := by
    apply le_of_sq_le_sq _ hl
    nlinarith only [u2, w2, gap]
  exact ⟨⟨d, x, g, u, w, hd, ⟨le_rfl, hs⟩, hg, Real.sqrt_nonneg _,
    Real.sqrt_nonneg _, u2, w2, us, ws, total⟩, rfl⟩

/-- An attainable bound on the complete family of projected intersections. -/
theorem sharp {t x g : ℝ} (hd : 0 < d) (hs : d ≤ e) (ha : 0 ≤ A) (hb : 0 ≤ B)
    (hl : 0 ≤ L) (above : Upper d (min A B) L t g) (below : Lower d A B L x g) :
    IsGreatest {q : ℝ | ∃ p : Ray d e A B L, p.h = q} g := by
  refine ⟨witness hd hs ha hb hl below, ?_⟩
  rintro q ⟨p, rfl⟩
  exact height p above

end Cone
