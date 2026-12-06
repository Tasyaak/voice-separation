/-!
# Scalar operators

These definitions intentionally use integers. They form a small trusted model
for sign, threshold, residual, and complementary-mask invariants without adding
floating-point semantics to the theorem statement.
-/

namespace VoiceSeparation

/-- A branch-free-friendly integer model of soft thresholding for `tau ≥ 0`. -/
def softThreshold (tau x : Int) : Int :=
  if 0 ≤ x then max (x - tau) 0 else -max (-x - tau) 0

/-- A scalar residual of the decomposition `M = L + S`. -/
def residual (m l s : Int) : Int := m - l - s

/-- Complementary scalar masks represented by an integer vocal weight. -/
def accompanimentWeight (vocalWeight : Int) : Int := 1 - vocalWeight

/-- The scalar vocal and accompaniment estimates use complementary masks. -/
def vocalEstimate (vocalWeight mixture : Int) : Int := vocalWeight * mixture
def accompanimentEstimate (vocalWeight mixture : Int) : Int :=
  accompanimentWeight vocalWeight * mixture

/-- With zero threshold, scalar soft thresholding is the identity. -/
theorem softThreshold_zero (x : Int) : softThreshold 0 x = x := by
  unfold softThreshold
  split
  · rename_i h
    omega
  · rename_i h
    omega

/-- A scalar decomposition residual vanishes exactly when decomposition holds. -/
theorem residual_eq_zero_iff (m l s : Int) :
    residual m l s = 0 ↔ m = l + s := by
  unfold residual
  omega

/-- Complementary weights sum to one in the exact scalar model. -/
theorem weights_sum_to_one (vocalWeight : Int) :
    vocalWeight + accompanimentWeight vocalWeight = 1 := by
  unfold accompanimentWeight
  omega

/-- Complementary masks preserve the scalar mixture exactly. -/
theorem estimates_sum_to_mixture (vocalWeight mixture : Int) :
    vocalEstimate vocalWeight mixture + accompanimentEstimate vocalWeight mixture = mixture := by
  unfold vocalEstimate accompanimentEstimate accompanimentWeight
  have h : (1 - vocalWeight) * mixture = mixture - vocalWeight * mixture := by
    rw [Int.sub_mul, Int.one_mul]
  rw [h]
  omega

end VoiceSeparation
