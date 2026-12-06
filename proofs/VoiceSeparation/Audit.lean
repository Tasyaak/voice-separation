import VoiceSeparation.Scalar

/-!
This file is executed by `scripts/check_lean.sh`. Review every reported axiom:
unexpected axioms are a release blocker for the corresponding theorem.
-/

#print axioms VoiceSeparation.softThreshold_zero
#print axioms VoiceSeparation.residual_eq_zero_iff
#print axioms VoiceSeparation.weights_sum_to_one
#print axioms VoiceSeparation.estimates_sum_to_mixture
