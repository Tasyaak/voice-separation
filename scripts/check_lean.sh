#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
proof_dir="$repo_root/proofs"
lean_sources=("$proof_dir/VoiceSeparation.lean" "$proof_dir/VoiceSeparation")

if ! command -v lake >/dev/null 2>&1; then
  echo "error: lake is not installed; see proofs/README.md" >&2
  exit 2
fi

reject_source_pattern() {
  local label="$1"
  local pattern="$2"
  if grep -RInE --include='*.lean' "$pattern" "${lean_sources[@]}"; then
    echo "error: forbidden $label found in Lean sources" >&2
    exit 1
  fi
}

# These checks are intentionally conservative. Every hit is a release blocker
# until the audit policy and docs/lean-verification.md are explicitly updated.
reject_source_pattern "sorry declaration" '(^|[[:space:]])sorry([[:space:]]|$)'
reject_source_pattern "admit declaration" '(^|[[:space:]])admit([[:space:]]|$)'
reject_source_pattern "project axiom declaration" '^[[:space:]]*axiom[[:space:]]'
reject_source_pattern "unsafe declaration" '(^|[[:space:]])unsafe([[:space:]]|$)'
reject_source_pattern "extern implementation" '@\[extern\]'
reject_source_pattern "implemented_by override" '(^|[[:space:]])implemented_by([[:space:]]|$)'
reject_source_pattern "native_decide trust extension" '(^|[[:space:]])native_decide([[:space:]]|$)'

cd "$proof_dir"
lake build

audit_output="$(lake env lean VoiceSeparation/Audit.lean 2>&1)"
printf '%s\n' "$audit_output"

if grep -q 'sorryAx' <<<"$audit_output"; then
  echo "error: a theorem depends on sorryAx" >&2
  exit 1
fi

allowed_axioms=("propext" "Quot.sound" "Classical.choice")
while IFS= read -r line; do
  [[ "$line" == *"depends on axioms:"* ]] || continue
  names="${line#*depends on axioms: [}"
  names="${names%%]*}"
  IFS=',' read -r -a reported_axioms <<<"$names"
  for raw_name in "${reported_axioms[@]}"; do
    name="${raw_name//[[:space:]]/}"
    [[ -n "$name" ]] || continue
    allowed=false
    for candidate in "${allowed_axioms[@]}"; do
      if [[ "$name" == "$candidate" ]]; then
        allowed=true
        break
      fi
    done
    if [[ "$allowed" != true ]]; then
      echo "error: unexpected axiom '$name' reported by the audit" >&2
      exit 1
    fi
  done
done <<<"$audit_output"

echo "Lean audit passed: build succeeded and all reported axioms are allowlisted."
